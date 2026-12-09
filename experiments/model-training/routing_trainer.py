"""QLoRA trainer for recorded production routing and interpretation turns (runs on Kaggle).

`mode="feasibility"` runs a few optimizer steps on the longest examples and reports
memory and time without saving an adapter. `mode="train"` writes `adapter/` and
`training.json` in the layout `mlx_adapter.py` converts.
"""

import hashlib
import importlib.metadata as metadata
import json
import math
import os
import random
import re
import time
from pathlib import Path

BASE = "Qwen/Qwen3.5-4B"
REVISION = "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"
OUT = Path("/kaggle/working")


def training_profile(config):
    """Preserve the archived NF4 recipe and require explicit fresh BF16 identity."""
    precision = config.get("precision", "nf4")
    base, revision = config.get("base", BASE), config.get("revision", REVISION)
    if precision == "nf4" and (base, revision) == (BASE, REVISION):
        return base, revision, precision
    if (
        precision == "bf16"
        and config.get("base") == base
        and config.get("revision") == revision
        and re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", base)
        and re.fullmatch(r"[a-f0-9]{40}", revision)
        and (base == BASE or revision != REVISION)
        and config.get("initial_adapter") is None
    ):
        return base, revision, precision
    raise ValueError("Use the archived NF4 pin or an explicit pinned, fresh BF16 LoRA profile")


def load_base(attention, base=BASE, revision=REVISION, precision="nf4"):
    import torch
    from transformers import AutoModelForCausalLM

    options = {}
    if precision == "nf4":
        from transformers import BitsAndBytesConfig

        options["quantization_config"] = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_use_double_quant=True,
            bnb_4bit_compute_dtype=torch.float16,
        )
    elif not torch.cuda.is_available() or not torch.cuda.is_bf16_supported(
        including_emulation=False
    ):
        raise ValueError("BF16 LoRA requires a CUDA GPU with native BF16 support")
    return AutoModelForCausalLM.from_pretrained(
        base,
        revision=revision,
        device_map={"": 0},
        dtype=torch.bfloat16 if precision == "bf16" else torch.float16,
        use_safetensors=True,
        trust_remote_code=False,
        attn_implementation=attention,
        **options,
    )


def serialize_target(answer):
    if answer.keys() == {"name", "arguments"}:
        arguments = json.dumps(answer["arguments"], separators=(",", ":"), sort_keys=True)
        return '{"name":' + json.dumps(answer["name"]) + ',"arguments":' + arguments + "}"
    return json.dumps(answer, separators=(",", ":"), sort_keys=True)


def decision_mask(content, offsets, start):
    """Select tokens overlapping the decision in a canonical assistant target."""
    answer = json.loads(content)
    if content != serialize_target(answer):
        raise ValueError("Expected a canonical controller target")
    if "measurements" in answer:
        (field,) = answer.keys() - {"measurements", "caveats"}
        label = field
    elif answer.keys() == {"sections"}:
        field = label = "sections"
    elif len(answer) == 1 and next(iter(answer)) in {
        "holdout_pattern",
        "endpoint_vs_window",
        "majority_above_benchmark",
        "direction",
        "largest_lag_symbol",
    }:
        field = label = next(iter(answer))
    elif answer.keys() == {"name", "arguments"}:
        field, label = "name", answer["name"]
    elif answer == {"refuse": True} or answer == {"finish": True}:
        field = label = next(iter(answer))
    else:
        raise ValueError("Unrecognized controller decision")

    # Track top-level members so matching text in arguments or measurements is skipped.
    cursor = start + 1
    for key, value in answer.items():
        key_end = cursor + len(json.dumps(key))
        value_start = key_end + 1
        value_end = value_start + len(json.dumps(value, separators=(",", ":"), sort_keys=True))
        if key == field:
            if key in {"refuse", "finish"}:
                left, right = cursor + 1, key_end - 1
            else:
                quoted = isinstance(value, str)
                left, right = value_start + quoted, value_end - quoted
            break
        cursor = value_end + 1
    mask = [lo < right and hi > left and lo < hi for lo, hi in offsets]
    if not any(mask):
        raise ValueError("No decision token in assistant target")
    return label, mask


def encode(tok, row, max_tokens):
    msgs = row["messages"]
    ids = tok.apply_chat_template(msgs, tokenize=True, return_dict=False, enable_thinking=False)
    prefix = tok.apply_chat_template(
        msgs[:-1],
        tokenize=True,
        return_dict=False,
        enable_thinking=False,
        add_generation_prompt=True,
    )
    # The serving prefix must tokenize identically, and no target may be truncated.
    if ids[: len(prefix)] != prefix or not len(prefix) < len(ids) <= max_tokens:
        raise ValueError(f"Invalid target boundary or length {len(ids)}")
    content = msgs[-1]["content"]
    rendered = tok.apply_chat_template(msgs, tokenize=False, enable_thinking=False)
    tokens = tok(rendered, add_special_tokens=False, return_offsets_mapping=True)
    if tokens.input_ids != ids:
        raise ValueError("Chat token offsets differ from the serving template")
    end = len(ids)
    if "max_new_tokens" in row:
        turn_end = tok.convert_tokens_to_ids("<|im_end|>")
        if (
            type(turn_end) is not int
            or turn_end != tok.eos_token_id
            or ids[len(prefix) :].count(turn_end) != 1
        ):
            raise ValueError("Expected one Qwen assistant turn terminator")
        end = ids.index(turn_end, len(prefix)) + 1
        if end - len(prefix) > row["max_new_tokens"]:
            raise ValueError("Assistant target exceeds the serving generation budget")
    offsets = tokens.offset_mapping[len(prefix) : end]
    label, mask = decision_mask(content, offsets, rendered.rindex(content))
    positions = [i for i, selected in enumerate(mask) if selected]
    return ids[:end], len(prefix), label, positions


def load_tokenizer(directory, contract, base=BASE, revision=REVISION):
    """Check the same control files that the offline Transformers worker stages."""
    from transformers import AutoTokenizer

    if (contract["base"], contract["revision"]) != (base, revision):
        raise ValueError("Tokenizer provenance differs from the pinned base")
    if set(contract["files"]) != {"chat_template.jinja", "tokenizer.json", "tokenizer_config.json"}:
        raise ValueError("Tokenizer contract must pin all three control files")
    for name, expected in contract["files"].items():
        payload = (directory / name).read_bytes()
        if len(expected) == 40:
            header = f"blob {len(payload)}\0".encode()
            digest = hashlib.sha1(header + payload, usedforsecurity=False).hexdigest()
        else:
            digest = hashlib.sha256(payload).hexdigest()
        if digest != expected:
            raise ValueError(f"Pinned tokenizer asset differs: {name}")
    tokenizer = AutoTokenizer.from_pretrained(
        str(directory), local_files_only=True, trust_remote_code=False
    )
    if tokenizer.chat_template != (directory / "chat_template.jinja").read_text(encoding="utf-8"):
        raise ValueError("Tokenizer did not load the pinned chat template")
    return tokenizer


def initialize_adapter(model, config):
    from peft import LoraConfig, PeftModel, get_peft_model

    init = config.get("initial_adapter")
    if init is None:
        return get_peft_model(
            model,
            LoraConfig(
                r=config["rank"],
                lora_alpha=config["alpha"],
                lora_dropout=0.0,
                target_modules=["q_proj", "v_proj"],
                task_type="CAUSAL_LM",
                revision=config.get("revision"),
            ),
        )
    from huggingface_hub import hf_hub_download, list_repo_files

    repo, revision = init["repo"], init["revision"]
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Initial adapter requires a full commit SHA")
    files = list_repo_files(repo, revision=revision)
    (weights,) = (Path(f) for f in files if Path(f).name == "adapter_model.safetensors")
    path = Path(hf_hub_download(repo, weights.as_posix(), revision=revision))
    if hashlib.sha256(path.read_bytes()).hexdigest() != init["sha256"]:
        raise ValueError("Initial adapter weight digest differs")
    hf_hub_download(repo, (weights.parent / "adapter_config.json").as_posix(), revision=revision)
    cfg = json.loads((path.parent / "adapter_config.json").read_bytes())
    if cfg["base_model_name_or_path"] != BASE:
        raise ValueError("Initial adapter base differs")
    return PeftModel.from_pretrained(model, str(path.parent), is_trainable=True)


def target_weight(sample, label_weight):
    ids, offset, _, positions = sample
    ordinary_tokens = len(ids) - offset - len(positions)
    return ordinary_tokens + label_weight * len(positions)


def weighted_loss_sum(predictions, targets, positions, label_weight):
    import torch.nn.functional as F

    if label_weight == 1.0:
        return F.cross_entropy(predictions, targets, reduction="sum")
    losses = F.cross_entropy(predictions, targets, reduction="none")
    weights = losses.new_ones(losses.shape)
    weights[positions] = label_weight
    return (losses * weights).sum()


def accumulation_losses(samples, accumulate, label_weight, summed_loss):
    """Yield the backward contribution, per-example mean for logging, and step boundary."""
    for start in range(0, len(samples), accumulate):
        group = samples[start : start + accumulate]
        weights = [target_weight(sample, label_weight) for sample in group]
        denominator = sum(weights)
        for i, (sample, weight) in enumerate(zip(group, weights, strict=True), 1):
            total = summed_loss(sample)
            yield total / denominator, total / weight, i == len(group)


def run(train, valid, config, provenance, mode="train", *, checkpoint=None):
    os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
    import torch
    from huggingface_hub import snapshot_download

    base, revision, precision = training_profile(config)

    label_weight = config.get("label_weight", 1.0)
    if not math.isfinite(label_weight) or label_weight <= 0:
        raise ValueError("label_weight must be finite and positive")
    seed = config["seed"]
    torch.manual_seed(seed)
    random.seed(seed)
    contract = provenance["tokenizer_contract"]
    tokenizer_path = Path(
        snapshot_download(
            base, revision=revision, allow_patterns=[*contract["files"], "config.json"]
        )
    )
    tok = load_tokenizer(tokenizer_path, contract, base, revision)
    train = [encode(tok, r, config["max_tokens"]) for r in train]
    valid = [encode(tok, r, config["max_tokens"]) for r in valid]
    model = load_base(config["attention"], base, revision, precision)
    model.config.use_cache = False
    if precision == "nf4":
        from peft import prepare_model_for_kbit_training

        model = prepare_model_for_kbit_training(
            model, gradient_checkpointing_kwargs={"use_reentrant": False}
        )
    else:
        model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    model = initialize_adapter(model, config)

    def loss_sum(sample, *, score=False):
        ids, offset, _, positions = sample
        x = torch.tensor([ids], device="cuda")
        # Full-vocabulary logits for a 5k-token prompt exceed T4 memory; only the target
        # tokens carry loss, so keep the logits that predict them (positions offset-1..end-1).
        logits = model(input_ids=x, use_cache=False, logits_to_keep=len(ids) - offset + 1).logits
        logits = logits[:, :-1].float()
        targets = x[:, offset:].reshape(-1)
        predictions = logits.reshape(-1, logits.size(-1))
        value = weighted_loss_sum(predictions, targets, positions, label_weight)
        correct = None
        if score:
            correct = predictions[positions].argmax(-1).eq(targets[positions]).all().item()
        return value, correct

    lengths = sorted(len(sample[0]) for sample in train + valid)
    print("tokens min/median/max", lengths[0], lengths[len(lengths) // 2], lengths[-1], flush=True)
    decision_tokens = sum(len(sample[3]) for sample in train)
    assistant_tokens = sum(len(ids) - start for ids, start, _, _ in train)
    token_counts = dict(assistant=assistant_tokens, decision=decision_tokens)
    print("training target tokens", token_counts, "decision weight", label_weight, flush=True)
    params = [p for p in model.parameters() if p.requires_grad]
    optimizer = torch.optim.AdamW(params, lr=config["learning_rate"])

    def training_loss_sum(sample):
        value, _ = loss_sum(sample)
        if not torch.isfinite(value):
            raise ValueError("Non-finite training loss")
        return value

    if mode == "feasibility":
        longest = sorted(train, key=lambda s: len(s[0]), reverse=True)[: config["probe_steps"]]
        model.train()
        torch.cuda.reset_peak_memory_stats()
        timings = []
        for sample in longest:
            start = time.monotonic()
            (training_loss_sum(sample) / target_weight(sample, label_weight)).backward()
            torch.nn.utils.clip_grad_norm_(params, 1.0, error_if_nonfinite=True)
            optimizer.step()
            optimizer.zero_grad(set_to_none=True)
            torch.cuda.synchronize()
            timings.append({"tokens": len(sample[0]), "seconds": time.monotonic() - start})
        result = dict(
            gpu=torch.cuda.get_device_name(),
            total_memory=torch.cuda.get_device_properties(0).total_memory,
            peak_allocated_bytes=torch.cuda.max_memory_allocated(),
            steps=timings,
            train_examples=len(train),
            token_lengths=lengths,
            config=config,
        )
        (OUT / "feasibility.json").write_text(json.dumps(result, indent=1))
        print(json.dumps(result | {"token_lengths": len(lengths)}), flush=True)
        return

    def validation():
        model.eval()
        total = weight_sum = 0
        counts = {}
        with torch.inference_mode():
            for sample in valid:
                value, correct = loss_sum(sample, score=True)
                total += value.item()
                weight_sum += target_weight(sample, label_weight)
                count = counts.setdefault(sample[2], {"correct": 0, "examples": 0})
                count["correct"] += int(correct)
                count["examples"] += 1
        model.train()
        return {
            "validation_loss": total / weight_sum,
            "decision_token_accuracy": {
                k: c | {"accuracy": c["correct"] / c["examples"]} for k, c in counts.items()
            },
        }

    if checkpoint is not None:
        if precision != "bf16" or config["epochs"] != 1 or mode != "train":
            raise ValueError("Durable epoch requires the fresh single-epoch BF16 recipe")
        return run_durable_epoch(
            torch,
            checkpoint,
            model,
            optimizer,
            params,
            train,
            valid,
            config,
            provenance,
            validation,
            training_loss_sum,
        )

    accumulate = config["accumulate"]
    start = time.monotonic()
    history = [{"epoch": 0, **validation()}]
    model.train()
    print(history[0], flush=True)
    updates = 0
    with (OUT / "train.jsonl").open("w") as log:
        for epoch in range(1, config["epochs"] + 1):
            order = list(train)
            random.shuffle(order)
            losses = accumulation_losses(order, accumulate, label_weight, training_loss_sum)
            for i, (contribution, mean_loss, end_of_group) in enumerate(losses, 1):
                contribution.backward()
                if end_of_group:
                    torch.nn.utils.clip_grad_norm_(params, 1.0, error_if_nonfinite=True)
                    optimizer.step()
                    optimizer.zero_grad(set_to_none=True)
                    updates += 1
                print(
                    json.dumps(dict(epoch=epoch, example=i, loss=mean_loss.item())),
                    file=log,
                    flush=True,
                )
                if i % 25 == 0:
                    print("epoch", epoch, "example", i, "/", len(order), flush=True)
            history.append({"epoch": epoch, **validation()})
            print(history[-1], flush=True)
    adapter = OUT / "adapter"
    model.save_pretrained(adapter)
    record = dict(
        base=base,
        revision=revision,
        precision=precision,
        seed=seed,
        gpu=torch.cuda.get_device_name(),
        validation=history,
        train_examples=len(train),
        validation_examples=len(valid),
        updates=updates,
        seconds_including_validation=time.monotonic() - start,
        peak_allocated_bytes=torch.cuda.max_memory_allocated(),
        config=config,
        provenance=provenance,
        training_target_tokens=token_counts,
        versions={
            k: metadata.version(k)
            for k in ("transformers", "torch", "peft", "accelerate")
            + (("bitsandbytes",) if precision == "nf4" else ())
        },
        adapter_sha256=hashlib.sha256(
            (adapter / "adapter_model.safetensors").read_bytes()
        ).hexdigest(),
    )
    (OUT / "training.json").write_text(json.dumps(record, indent=1))
    print(json.dumps(record), flush=True)


def run_durable_epoch(
    torch,
    checkpoint,
    model,
    optimizer,
    params,
    train,
    valid,
    config,
    provenance,
    validation,
    loss_sum,
):
    from epoch_checkpoint import atomic_file, restore_epoch, save_epoch
    from peft import get_peft_model_state_dict, set_peft_model_state_dict

    started = time.monotonic()
    accumulate = config["accumulate"]
    # The pilot uses constant LR. The serialized scheduler preserves that same schedule.
    scheduler = torch.optim.lr_scheduler.ConstantLR(optimizer, factor=1.0)
    state = restore_epoch(
        torch,
        checkpoint,
        model,
        optimizer,
        scheduler,
        set_peft_model_state_dict,
        len(train),
        accumulate,
    )
    if state is None:
        baseline = validation()
        order = list(range(len(train)))
        random.shuffle(order)
        progress, cursor, step = [], 0, 0
        save_epoch(
            torch,
            checkpoint,
            model,
            optimizer,
            scheduler,
            get_peft_model_state_dict,
            step=step,
            cursor=cursor,
            order=order,
            progress=progress,
            baseline=baseline,
        )
        print(json.dumps({"baseline_validation": baseline}, allow_nan=False), flush=True)
    else:
        baseline, order, progress, cursor, step = (
            state[k] for k in ("baseline", "order", "progress", "cursor", "step")
        )
        del state
        print(json.dumps({"resumed_step": step, "next_batch_cursor": cursor}), flush=True)
    model.train()
    torch.cuda.reset_peak_memory_stats()
    for start in range(cursor, len(order), accumulate):
        if time.monotonic() >= checkpoint.deadline - 360:
            raise TimeoutError(
                "Stopped at a committed optimizer boundary to reserve validation time"
            )
        begin = time.monotonic()
        group = [train[index] for index in order[start : start + accumulate]]
        total = sum(target_weight(sample, config["label_weight"]) for sample in group)
        loss = 0.0
        for sample, (contribution, mean, _) in zip(
            group,
            accumulation_losses(group, accumulate, config["label_weight"], loss_sum),
            strict=True,
        ):
            contribution.backward()
            loss += mean.detach().item() * target_weight(sample, config["label_weight"])
        norm = torch.nn.utils.clip_grad_norm_(params, 1.0, error_if_nonfinite=True).item()
        optimizer.step()
        scheduler.step()
        optimizer.zero_grad(set_to_none=True)
        torch.cuda.synchronize()
        step += 1
        row = {
            "step": step,
            "cursor": start + len(group),
            "loss": loss / total,
            "gradient_norm": norm,
            "input_tokens": sum(len(sample[0]) for sample in group),
            "assistant_tokens": int(total),
            "step_seconds": time.monotonic() - begin,
            "peak_allocated_bytes": torch.cuda.max_memory_allocated(),
            "peak_reserved_bytes": torch.cuda.max_memory_reserved(),
        }
        row["input_tokens_per_second"] = row["input_tokens"] / row["step_seconds"]
        progress.append(row)
        save_epoch(
            torch,
            checkpoint,
            model,
            optimizer,
            scheduler,
            get_peft_model_state_dict,
            step=step,
            cursor=row["cursor"],
            order=order,
            progress=progress,
            baseline=baseline,
        )
        print(json.dumps(row, allow_nan=False), flush=True)

    final = validation()
    model.eval()
    path = checkpoint.root / "adapter"
    model.save_pretrained(path, safe_serialization=True, save_embedding_layers=False)
    names = ("adapter_config.json", "adapter_model.safetensors")
    hashes = {name: hashlib.sha256((path / name).read_bytes()).hexdigest() for name in names}
    config_export = json.loads((path / names[0]).read_bytes())
    if (
        config_export["base_model_name_or_path"],
        config_export["revision"],
        config_export["r"],
    ) != (
        config["base"],
        config["revision"],
        config["rank"],
    ):
        raise ValueError("Exported LoRA identity differs from the pinned configuration")
    with torch.inference_mode():
        sample = torch.tensor([valid[0][0][:128]], device="cuda")
        expected = model(input_ids=sample, use_cache=False, logits_to_keep=1).logits
        model.load_adapter(path, adapter_name="verified_export", is_trainable=False)
        model.set_adapter("verified_export")
        actual = model(input_ids=sample, use_cache=False, logits_to_keep=1).logits
        torch.testing.assert_close(expected, actual, rtol=0, atol=0)
    report = {
        "validation_before": baseline,
        "validation_after": final,
        "adapter_sha256": hashes,
        "reload": "exact_logits",
        "updates": step,
        "training_turns": len(train),
        "validation_turns": len(valid),
        "seconds_this_invocation": time.monotonic() - started,
        "config": config,
        "provenance": provenance,
    }
    payload = json.dumps(report, allow_nan=False, indent=2).encode()
    atomic_file(checkpoint.root / "training.json", lambda stream: stream.write(payload))
    checkpoint.commit()
    print(payload.decode(), flush=True)
    return report
