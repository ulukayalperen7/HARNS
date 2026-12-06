"""Opt-in H100 smoke plan using public 9B weights and synthetic prompts.

Running Modal incurs resource use. It accepts no private paths or examples,
writes no adapters, and takes no optimizer step.
"""

from pathlib import Path

import modal

app = modal.App("harns-qwen35-9b-smoke")
image = (
    modal.Image.debian_slim(python_version="3.13")
    .pip_install(
        "torch==2.11.0", "transformers==5.17.0", "accelerate==1.15.0", "peft==0.19.1", "jinja2"
    )
    .add_local_python_source("routing_trainer", "check_qwen35_9b")
    .add_local_file(
        str(Path(__file__).with_name("qwen35_9b_tokenizer.json")), "/root/qwen35_9b_tokenizer.json"
    )
)


@app.function(gpu="H100", image=image, timeout=600, retries=0, memory=8192, cpu=2)
def probe(context_tokens: int):
    import torch
    from check_qwen35_9b import CONTRACT, check
    from huggingface_hub import snapshot_download
    from routing_trainer import initialize_adapter, load_base

    if type(context_tokens) is not int or not 128 <= context_tokens <= 6144:
        raise ValueError("context tokens outside the smoke limit")
    base, revision = CONTRACT["base"], CONTRACT["revision"]
    local = snapshot_download(
        base,
        revision=revision,
        allow_patterns=[
            "config.json",
            *CONTRACT["files"],
        ],
    )
    tokenizer, checks = check(Path(local))
    torch.cuda.reset_peak_memory_stats()
    model = load_base("sdpa", base, revision, "bf16")
    model.config.use_cache = False
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    model = initialize_adapter(model, {"rank": 16, "alpha": 32})
    tokens = tokenizer.encode(
        "A synthetic historical research placeholder. ", add_special_tokens=False
    )
    probe_ids = (tokens * (context_tokens // len(tokens) + 1))[:context_tokens]
    x = torch.tensor([probe_ids], device="cuda")
    output = model(input_ids=x, use_cache=False, logits_to_keep=33).logits
    loss = torch.nn.functional.cross_entropy(output[0, :-1].float(), x[0, -32:])
    if not torch.isfinite(loss):
        raise ValueError("Nonfinite smoke loss")
    loss.backward()
    gradients = [p.grad for p in model.parameters() if p.requires_grad and p.grad is not None]
    if not gradients or not all(torch.isfinite(g).all().item() for g in gradients):
        raise ValueError("Adapter gradients are missing or nonfinite")
    torch.cuda.synchronize()
    device = torch.cuda.get_device_properties(0)
    return {
        "base_revision": revision,
        "context_tokens": context_tokens,
        "finite_loss": float(loss),
        "device": device.name,
        "capacity_bytes": device.total_memory,
        "peak_allocated_bytes": torch.cuda.max_memory_allocated(),
        "peak_reserved_bytes": torch.cuda.max_memory_reserved(),
        "tokenizer_checks": checks,
    }


@app.local_entrypoint()
def main(approve_gpu: bool = False, context_tokens: int = 2048):
    if not approve_gpu:
        raise SystemExit("GPU authorization is required before setting --approve-gpu")
    if not 128 <= context_tokens <= 6144:
        raise SystemExit("Context tokens must be between 128 and 6144")
    print(probe.remote(context_tokens))
