import hashlib
import json
import sys
import unittest
from itertools import pairwise
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from harns.application.snapshots import canonical_json

with patch.object(sys, "path", [str(Path(__file__).parent), *sys.path]):
    from routing_notebook import CONFIG, CONTINUATION_CONFIG
    from routing_trainer import (
        BASE,
        REVISION,
        accumulation_losses,
        decision_mask,
        encode,
        initialize_adapter,
        load_base,
        serialize_target,
        training_profile,
        weighted_loss_sum,
    )


class CharacterTokenizer:
    def apply_chat_template(self, messages, *, tokenize, add_generation_prompt=False, **kwargs):
        text = "".join(f"<{m['role']}>{m['content']}<end>" for m in messages)
        if add_generation_prompt:
            text += "<assistant>"
        return list(map(ord, text)) if tokenize else text

    def __call__(self, text, **kwargs):
        return SimpleNamespace(
            input_ids=list(map(ord, text)), offset_mapping=[(i, i + 1) for i in range(len(text))]
        )


class DecisionMaskTests(unittest.TestCase):
    def test_only_value_tokens_weighted_with_repeated_text_and_merged_punctuation(self):
        content = canonical_json(
            {"direction": "positive", "measurements": {"positive": "positive"}, "caveats": []}
        ).decode()
        start = 30
        pos = content.index('"positive"')
        bounds = [0, pos, pos + 4, pos + 8, pos + 11, len(content)]
        offsets = [(start + a, start + b) for a, b in pairwise(bounds)]
        field, mask = decision_mask(content, offsets + [(0, 0)], start)
        self.assertEqual((field, mask), ("direction", [False, True, True, True, False, False]))

    def test_null_and_multitoken_symbol_suffix(self):
        for label in (None, "ARCLK.IS"):
            target = canonical_json(
                {"largest_lag_symbol": label, "measurements": {}, "caveats": []}
            ).decode()
            _, mask = decision_mask(target, [(i, i + 1) for i in range(len(target))], 0)
            self.assertEqual(
                "".join(c for c, m in zip(target, mask, strict=True) if m), label or "null"
            )

    def test_routing_encode_marks_only_the_top_level_decision_in_the_target(self):
        call = {
            "arguments": {"z": 5, "request": {"z": 2, "name": "start_weekday"}},
            "name": "start_weekday",
        }
        self.assertEqual(
            serialize_target(call),
            '{"name":"start_weekday","arguments":{"request":{"name":"start_weekday","z":2},"z":5}}',
        )
        with self.assertRaisesRegex(ValueError, "canonical"):
            decision_mask(canonical_json(call).decode(), [], 0)
        for target, decision in (
            (call, "start_weekday"),
            ({"refuse": True}, "refuse"),
            ({"finish": True}, "finish"),
        ):
            with self.subTest(target=target):
                content = serialize_target(target)
                row = {
                    "messages": [
                        {"role": role, "content": content} for role in ("user", "assistant")
                    ]
                }
                ids, prefix, label, positions = encode(CharacterTokenizer(), row, 2048)
                self.assertEqual(label, decision)
                start = content.index(decision)
                self.assertEqual(positions, list(range(start, start + len(decision))))
                self.assertEqual("".join(chr(ids[prefix + i]) for i in positions), decision)


# Each sample has one prompt token, uneven target lengths and different decision spans.
SAMPLES = [
    ([0, 1, 4], 1, "label", [0]),
    ([0, 5, 3, 6], 1, "label", [0, 1]),
    ([0, 8], 1, "label", [0]),
    ([0, 7, 2, 1, 3], 1, "label", [2]),
    ([0, 4, 9], 1, "label", [0, 1]),
]


@pytest.mark.parametrize("label_weight", [1, 32])
def test_full_and_partial_group_gradients_against_concatenated_tokens(label_weight):
    # For the linear token loss x * theta the gradient is x at every theta.
    def weighted_tokens(sample):
        ids, offset, _, positions = sample
        return [(x, label_weight if i in positions else 1) for i, x in enumerate(ids[offset:])]

    def summed_gradient(sample):
        return sum(x * w for x, w in weighted_tokens(sample))

    gradients = []
    accumulated = 0
    for contribution, _, end in accumulation_losses(SAMPLES, 3, label_weight, summed_gradient):
        accumulated += contribution
        if end:
            gradients.append(accumulated)
            accumulated = 0
    reference = []
    for group in (SAMPLES[:3], SAMPLES[3:]):
        tokens = [token for sample in group for token in weighted_tokens(sample)]
        reference.append(sum(x * w for x, w in tokens) / sum(w for _, w in tokens))
    assert gradients == pytest.approx(reference)


@pytest.mark.parametrize("label_weight", [1, 32])
def test_accumulated_cross_entropy_gradients_match_autograd(label_weight):
    torch = pytest.importorskip("torch")
    theta = torch.tensor(0.1, dtype=torch.float64, requires_grad=True)

    def logits_targets(sample):
        ids, offset, _, _ = sample
        x = torch.tensor(ids[offset:], dtype=theta.dtype)
        return torch.stack([x * theta, -x * theta], dim=1), x.long() % 2

    def summed_loss(sample):
        logits, targets = logits_targets(sample)
        return weighted_loss_sum(logits, targets, sample[3], label_weight)

    gradients = []
    for contribution, _, end in accumulation_losses(SAMPLES, 3, label_weight, summed_loss):
        contribution.backward()
        if end:
            gradients.append(theta.grad.item())
            theta.grad = None
    reference = []
    for group in (SAMPLES[:3], SAMPLES[3:]):
        logits, targets = zip(*(logits_targets(s) for s in group), strict=True)
        weights = torch.tensor(
            [label_weight if i in s[3] else 1 for s in group for i in range(len(s[0]) - s[1])],
            dtype=theta.dtype,
        )
        losses = torch.nn.functional.cross_entropy(
            torch.cat(logits), torch.cat(targets), reduction="none"
        )
        (losses.dot(weights) / weights.sum()).backward()
        reference.append(theta.grad.item())
        theta.grad = None
    assert gradients == pytest.approx(reference)


class AdapterTests(unittest.TestCase):
    def test_pinned_weights_are_checked_before_trainable_load(self):
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            weights = directory / "adapter_model.safetensors"
            weights.write_bytes(b"fixture")
            (directory / "adapter_config.json").write_text(
                json.dumps({"base_model_name_or_path": BASE})
            )
            init = CONTINUATION_CONFIG["initial_adapter"] | {
                "sha256": hashlib.sha256(b"fixture").hexdigest()
            }
            config = {"initial_adapter": init}
            model = object()
            hub = SimpleNamespace(
                list_repo_files=Mock(return_value=["peft/adapter_model.safetensors"]),
                hf_hub_download=Mock(
                    side_effect=lambda repo, name, revision: str(directory / Path(name).name)
                ),
            )
            peft = SimpleNamespace(PeftModel=Mock(), LoraConfig=Mock(), get_peft_model=Mock())
            with patch.dict(sys.modules, peft=peft, huggingface_hub=hub):
                initialize_adapter(model, config)
                hub.list_repo_files.assert_called_once_with(init["repo"], revision=init["revision"])
                self.assertTrue(
                    all(
                        c.kwargs["revision"] == init["revision"]
                        for c in hub.hf_hub_download.call_args_list
                    )
                )
                peft.PeftModel.from_pretrained.assert_called_once_with(
                    model, str(directory), is_trainable=True
                )
                peft.get_peft_model.assert_not_called()
                weights.write_bytes(b"corrupt")
                with self.assertRaisesRegex(ValueError, "digest"):
                    initialize_adapter(model, config)
                with self.assertRaisesRegex(ValueError, "commit SHA"):
                    initialize_adapter(model, {"initial_adapter": init | {"revision": "main"}})
                self.assertEqual(peft.PeftModel.from_pretrained.call_count, 1)
                initialize_adapter(model, CONFIG)
                self.assertEqual(peft.LoraConfig.call_args.kwargs["r"], 16)
                self.assertEqual(peft.LoraConfig.call_args.kwargs["lora_alpha"], 32)
                peft.get_peft_model.assert_called_once_with(model, peft.LoraConfig.return_value)


def test_bf16_training_profile_requires_fresh_adapter_and_explicit_revision():
    assert training_profile({}) == (BASE, REVISION, "nf4")
    candidate = {"base": "Qwen/Qwen3.5-9B", "revision": "a" * 40, "precision": "bf16"}
    assert training_profile(candidate) == (candidate["base"], candidate["revision"], "bf16")
    with pytest.raises(ValueError, match="explicit pinned"):
        training_profile(candidate | {"initial_adapter": {"revision": REVISION}})
    with pytest.raises(ValueError, match="explicit pinned"):
        training_profile(candidate | {"revision": "main"})


def test_fresh_adapter_records_base_revision_in_peft_configuration():
    revision = "a" * 40
    peft = SimpleNamespace(PeftModel=Mock(), LoraConfig=Mock(), get_peft_model=Mock())
    with patch.dict(sys.modules, peft=peft):
        initialize_adapter(object(), {"rank": 16, "alpha": 32, "revision": revision})
    assert peft.LoraConfig.call_args.kwargs["revision"] == revision


def test_bf16_loader_uses_no_quantization_and_requires_native_hardware():
    dtype = object()
    supported = Mock(return_value=True)
    torch = SimpleNamespace(
        bfloat16=dtype,
        cuda=SimpleNamespace(is_available=lambda: True, is_bf16_supported=supported),
    )
    model = SimpleNamespace(from_pretrained=Mock())
    with patch.dict(
        sys.modules,
        {
            "torch": torch,
            "transformers": SimpleNamespace(
                AutoModelForCausalLM=model,
            ),
        },
    ):
        load_base("sdpa", "Qwen/Qwen3.5-9B", "a" * 40, "bf16")
        assert model.from_pretrained.call_args.kwargs["dtype"] is dtype
        assert "quantization_config" not in model.from_pretrained.call_args.kwargs
        supported.assert_called_once_with(including_emulation=False)
        supported.return_value = False
        with pytest.raises(ValueError, match="native BF16"):
            load_base("sdpa", "Qwen/Qwen3.5-9B", "a" * 40, "bf16")
