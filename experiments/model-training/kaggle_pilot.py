"""Run the frozen HARNS pilot inside the private Kaggle notebook."""

import gc
import hashlib
import importlib.metadata as metadata
import json
import random
import time
from pathlib import Path

import torch
from peft import LoraConfig, PeftModel, get_peft_model, prepare_model_for_kbit_training
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

BASE = "Qwen/Qwen3.5-4B"
REVISION = "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"
OUT = Path("/kaggle/working")


def load_base(local=False):
    return AutoModelForCausalLM.from_pretrained(
        BASE,
        revision=REVISION,
        local_files_only=local,
        device_map={"": 0},
        dtype=torch.float16,
        attn_implementation="eager",
        quantization_config=BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_use_double_quant=True,
            bnb_4bit_compute_dtype=torch.float16,
        ),
    )


def evaluate(model, tok, cases, name):
    model.eval()
    tok.padding_side = "left"
    if tok.pad_token_id is None:
        tok.pad_token = tok.eos_token

    def replies(prompts):
        answers = []
        for i in range(0, len(prompts), 4):
            batch = tok.apply_chat_template(
                prompts[i : i + 4],
                tokenize=True,
                return_dict=True,
                return_tensors="pt",
                padding=True,
                enable_thinking=False,
                add_generation_prompt=True,
            )
            batch = batch.to("cuda")
            with torch.inference_mode():
                ids = model.generate(
                    **batch,
                    max_new_tokens=256,
                    do_sample=False,
                    use_cache=True,
                    pad_token_id=tok.pad_token_id,
                )
            answers.extend(
                tok.batch_decode(ids[:, batch["input_ids"].shape[1] :], skip_special_tokens=True)
            )
        return answers

    first = replies([c["route"] for c in cases])

    def unique(pairs):
        if len(pairs) != len(dict(pairs)):
            raise ValueError("duplicate field")
        return dict(pairs)

    authorized = []
    for i, (row, raw) in enumerate(zip(cases, first, strict=True)):
        try:
            action = json.loads(raw, object_pairs_hook=unique)
        except ValueError:
            continue
        if row["call"] is not None and action == row["call"]:
            authorized.append(i)
    second = dict(zip(authorized, replies([cases[i]["answer"] for i in authorized]), strict=True))
    with (OUT / f"{name}.jsonl").open("w") as f:
        for i, row in enumerate(cases):
            print(json.dumps(dict(id=row["id"], route=first[i], answer=second.get(i))), file=f)
    print(name, len(cases), "cases;", len(authorized), "authorized reads", flush=True)


def run(train, valid, cases, parent=None, evaluate_parent=True):
    torch.manual_seed(481)
    random.seed(481)
    tok = AutoTokenizer.from_pretrained(BASE, revision=REVISION)
    if parent is not None:
        model = prepare_model_for_kbit_training(
            load_base(), gradient_checkpointing_kwargs={"use_reentrant": False}
        )
        model = PeftModel.from_pretrained(model, parent, is_trainable=True)
        if evaluate_parent:
            evaluate(model, tok, cases, "parent")
        model.config.use_cache = False
    else:
        model = load_base()
        evaluate(model, tok, cases, "base")
        del model
        gc.collect()
        torch.cuda.empty_cache()
        model = load_base(local=True)
        model.config.use_cache = False
        model = prepare_model_for_kbit_training(
            model, gradient_checkpointing_kwargs={"use_reentrant": False}
        )
        model = get_peft_model(
            model,
            LoraConfig(
                r=8,
                lora_alpha=16,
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
        if ids[: len(prefix)] != prefix or not len(prefix) < len(ids) <= 640:
            raise ValueError("Invalid assistant target boundary or length")
        return ids, len(prefix)

    def loss(sample):
        ids, offset = sample
        x = torch.tensor([ids], device="cuda")
        labels = x.clone()
        labels[:, :offset] = -100
        return model(input_ids=x, labels=labels, use_cache=False).loss

    train = list(map(encode, train))
    valid = list(map(encode, valid))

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

    params = [p for p in model.parameters() if p.requires_grad]
    optimizer = torch.optim.AdamW(params, lr=1e-4 if parent is None else 5e-5)
    random.shuffle(train)
    start = time.monotonic()
    initial = validation()
    model.train()
    with (OUT / "train.jsonl").open("w") as log:
        for i, sample in enumerate(train, 1):
            value = loss(sample)
            if not torch.isfinite(value):
                raise ValueError("Non-finite training loss")
            last_single = i == len(train) and i % 2 == 1
            (value / (1 if last_single else 2)).backward()
            if i % 2 == 0 or last_single:
                torch.nn.utils.clip_grad_norm_(params, 1.0, error_if_nonfinite=True)
                optimizer.step()
                optimizer.zero_grad(set_to_none=True)
            print(json.dumps(dict(example=i, loss=value.item())), file=log, flush=True)
            if i % 25 == 0:
                print("train", i, "/", len(train), flush=True)
    final = validation()
    adapter = OUT / "adapter"
    model.save_pretrained(adapter)
    stats = dict(
        base=BASE,
        revision=REVISION,
        seed=481,
        gpu=torch.cuda.get_device_name(),
        initial_validation_loss=initial,
        final_validation_loss=final,
        train_examples=len(train),
        validation_examples=len(valid),
        steps=(len(train) + 1) // 2,
        seconds_including_validation=time.monotonic() - start,
        peak_allocated_bytes=torch.cuda.max_memory_allocated(),
        versions={
            k: metadata.version(k)
            for k in ("transformers", "torch", "peft", "accelerate", "bitsandbytes")
        },
        adapter_sha256=hashlib.sha256(
            (adapter / "adapter_model.safetensors").read_bytes()
        ).hexdigest(),
    )
    (OUT / "training.json").write_text(json.dumps(stats, indent=2))
    del optimizer, params, value
    model = None
    gc.collect()
    torch.cuda.empty_cache()
    tuned = PeftModel.from_pretrained(load_base(local=True), adapter, local_files_only=True)
    evaluate(tuned, tok, cases, "tuned")
    print(stats, flush=True)
