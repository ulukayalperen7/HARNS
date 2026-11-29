"""QLoRA trainer for recorded production routing and interpretation turns (runs on Kaggle).

`mode="feasibility"` runs a few optimizer steps on the longest examples and reports
memory and time without saving an adapter. `mode="train"` writes `adapter/` and
`training.json` in the layout `mlx_adapter.py` converts.
"""

import hashlib
import importlib.metadata as metadata
import json
import os
import random
import time
from pathlib import Path

os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
import torch  # noqa: E402
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training  # noqa: E402
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig  # noqa: E402

BASE = "Qwen/Qwen3.5-4B"
REVISION = "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"
OUT = Path("/kaggle/working")


def load_base(attention):
    return AutoModelForCausalLM.from_pretrained(
        BASE,
        revision=REVISION,
        device_map={"": 0},
        dtype=torch.float16,
        attn_implementation=attention,
        quantization_config=BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_use_double_quant=True,
            bnb_4bit_compute_dtype=torch.float16,
        ),
    )


def run(train, valid, config, provenance, mode="train"):
    seed = config["seed"]
    torch.manual_seed(seed)
    random.seed(seed)
    tok = AutoTokenizer.from_pretrained(BASE, revision=REVISION)
    model = load_base(config["attention"])
    model.config.use_cache = False
    model = prepare_model_for_kbit_training(
        model, gradient_checkpointing_kwargs={"use_reentrant": False}
    )
    model = get_peft_model(
        model,
        LoraConfig(
            r=config["rank"],
            lora_alpha=config["alpha"],
            lora_dropout=0.0,
            target_modules=["q_proj", "v_proj"],
            task_type="CAUSAL_LM",
        ),
    )

    def encode(row):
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
        if ids[: len(prefix)] != prefix or not len(prefix) < len(ids) <= config["max_tokens"]:
            raise ValueError(f"Invalid target boundary or length {len(ids)}")
        return ids, len(prefix)

    def loss(sample):
        ids, offset = sample
        x = torch.tensor([ids], device="cuda")
        # Full-vocabulary logits for a 5k-token prompt exceed T4 memory; only the target
        # tokens carry loss, so keep the logits that predict them (positions offset-1..end-1).
        logits = model(input_ids=x, use_cache=False, logits_to_keep=len(ids) - offset + 1).logits
        logits = logits[:, :-1].float()
        return torch.nn.functional.cross_entropy(
            logits.reshape(-1, logits.size(-1)), x[:, offset:].reshape(-1)
        )

    train = [encode(r) for r in train]
    valid = [encode(r) for r in valid]
    lengths = sorted(len(ids) for ids, _ in train + valid)
    print("tokens min/median/max", lengths[0], lengths[len(lengths) // 2], lengths[-1], flush=True)
    params = [p for p in model.parameters() if p.requires_grad]
    optimizer = torch.optim.AdamW(params, lr=config["learning_rate"])

    def step(sample, scale):
        value = loss(sample)
        if not torch.isfinite(value):
            raise ValueError("Non-finite training loss")
        (value / scale).backward()
        return value.item()

    if mode == "feasibility":
        longest = sorted(train, key=lambda s: len(s[0]), reverse=True)[: config["probe_steps"]]
        model.train()
        torch.cuda.reset_peak_memory_stats()
        timings = []
        for sample in longest:
            start = time.monotonic()
            step(sample, 1)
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
        total = tokens = 0
        with torch.inference_mode():
            for sample in valid:
                n = len(sample[0]) - sample[1]
                total += loss(sample).item() * n
                tokens += n
        model.train()
        return total / tokens

    accumulate = config["accumulate"]
    start = time.monotonic()
    history = [{"epoch": 0, "validation_loss": validation()}]
    model.train()
    updates = 0
    with (OUT / "train.jsonl").open("w") as log:
        for epoch in range(1, config["epochs"] + 1):
            order = list(train)
            random.shuffle(order)
            for i, sample in enumerate(order, 1):
                last = i == len(order)
                group = accumulate if not last or i % accumulate == 0 else i % accumulate
                value = step(sample, group)
                if i % accumulate == 0 or last:
                    torch.nn.utils.clip_grad_norm_(params, 1.0, error_if_nonfinite=True)
                    optimizer.step()
                    optimizer.zero_grad(set_to_none=True)
                    updates += 1
                print(json.dumps(dict(epoch=epoch, example=i, loss=value)), file=log, flush=True)
                if i % 25 == 0:
                    print("epoch", epoch, "example", i, "/", len(order), flush=True)
            history.append({"epoch": epoch, "validation_loss": validation()})
            print(history[-1], flush=True)
    adapter = OUT / "adapter"
    model.save_pretrained(adapter)
    record = dict(
        base=BASE,
        revision=REVISION,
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
        versions={
            k: metadata.version(k)
            for k in ("transformers", "torch", "peft", "accelerate", "bitsandbytes")
        },
        adapter_sha256=hashlib.sha256(
            (adapter / "adapter_model.safetensors").read_bytes()
        ).hexdigest(),
    )
    (OUT / "training.json").write_text(json.dumps(record, indent=1))
    print(json.dumps(record), flush=True)
