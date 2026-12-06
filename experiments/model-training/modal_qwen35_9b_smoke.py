"""Opt-in H100 smoke plan using public 9B weights and synthetic prompts.

Running Modal incurs resource use. It accepts no private paths or examples,
uses a temporary synthetic adapter, and takes no optimizer step.
"""

import json
from hashlib import file_digest
from pathlib import Path
from tempfile import TemporaryDirectory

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
    if model.dtype != torch.bfloat16:
        raise ValueError("Expected a BF16 base")
    model.config.use_cache = False
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    model = initialize_adapter(model, {"rank": 16, "alpha": 32, "revision": revision})
    trainable = [(name, param) for name, param in model.named_parameters() if param.requires_grad]
    if not trainable or any("lora_" not in name for name, _ in trainable):
        raise ValueError("Expected only LoRA parameters to be trainable")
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
    gradients = [p.grad for _, p in trainable]
    if any(g is None or not torch.isfinite(g).all().item() for g in gradients) or not any(
        torch.count_nonzero(g).item() for g in gradients if g is not None
    ):
        raise ValueError("Adapter gradients are missing, all zero, or nonfinite")
    loss_value = loss.detach().item()
    del output, loss, gradients
    model.zero_grad(set_to_none=True)
    model.eval()
    with torch.no_grad(), TemporaryDirectory(prefix="harns-synthetic-lora-") as tmp:
        # Fresh LoRA initially has no effect. Seed a synthetic B tensor so activation is testable.
        torch.manual_seed(481)
        for name, param in trainable:
            if ".lora_B." in name:
                param.normal_(std=0.01)
        sample = x[:, :128]
        active = model(input_ids=sample, use_cache=False, logits_to_keep=1).logits.float()
        with model.disable_adapter():
            inactive = model(input_ids=sample, use_cache=False, logits_to_keep=1).logits.float()
        activation_delta = (active - inactive).abs().max().item()
        if not torch.isfinite(active).all().item() or not activation_delta > 0.02:
            raise ValueError("Synthetic adapter produced no measurable change in logits")

        model.save_pretrained(tmp, safe_serialization=True, save_embedding_layers=False)
        config_path = Path(tmp) / "adapter_config.json"
        weights_path = Path(tmp) / "adapter_model.safetensors"
        config = json.loads(config_path.read_bytes())
        if (config["base_model_name_or_path"], config["revision"], config["peft_type"]) != (
            base,
            revision,
            "LORA",
        ):
            raise ValueError("Exported adapter differs from the pinned base or adapter format")
        with config_path.open("rb") as config_file, weights_path.open("rb") as weights_file:
            config_sha256 = file_digest(config_file, "sha256").hexdigest()
            weights_sha256 = file_digest(weights_file, "sha256").hexdigest()
        model.load_adapter(tmp, adapter_name="roundtrip", is_trainable=False)
        model.set_adapter("roundtrip")
        reloaded = model(input_ids=sample, use_cache=False, logits_to_keep=1).logits.float()
        torch.testing.assert_close(reloaded, active, rtol=0, atol=0)
    torch.cuda.synchronize()
    device = torch.cuda.get_device_properties(0)
    return {
        "base_revision": revision,
        "context_tokens": context_tokens,
        "finite_loss": loss_value,
        "device": device.name,
        "capacity_bytes": device.total_memory,
        "peak_allocated_bytes": torch.cuda.max_memory_allocated(),
        "peak_reserved_bytes": torch.cuda.max_memory_reserved(),
        "tokenizer_checks": checks,
        "adapter_roundtrip": "passed",
        "adapter_activation_max_logit_delta": activation_delta,
        "adapter_config_sha256": config_sha256,
        "adapter_weights_sha256": weights_sha256,
    }


@app.local_entrypoint()
def main(approve_gpu: bool = False, context_tokens: int = 2048):
    if not approve_gpu:
        raise SystemExit("GPU authorization is required before setting --approve-gpu")
    if not 128 <= context_tokens <= 6144:
        raise SystemExit("Context tokens must be between 128 and 6144")
    print(probe.remote(context_tokens))
