"""Translate the pilot's PEFT attention adapters for the pinned local Qwen MLX model."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from safetensors.numpy import load_file, save_file


def convert(run, model, output):
    record = json.loads((run / "training.json").read_bytes())
    source = run / "adapter"
    cfg = json.loads((source / "adapter_config.json").read_bytes())
    weights = source / "adapter_model.safetensors"
    if (
        cfg["base_model_name_or_path"] != record["base"]
        or record["base"] != "Qwen/Qwen3.5-4B"
        or record["revision"] != "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"
        or hashlib.sha256(weights.read_bytes()).hexdigest() != record["adapter_sha256"]
        or cfg["peft_type"] != "LORA"
        or cfg["bias"] != "none"
        or cfg["use_rslora"]
        or cfg["use_dora"]
        or cfg["fan_in_fan_out"]
        or cfg["rank_pattern"]
        or cfg["alpha_pattern"]
        or set(cfg["target_modules"]) != {"q_proj", "v_proj"}
    ):
        raise ValueError("Checkpoint differs from the supported pilot configuration")
    text = json.loads((model / "config.json").read_bytes())["text_config"]
    original = load_file(weights)
    converted = {}
    for i, kind in enumerate(text["layer_types"]):
        if kind != "full_attention":
            continue
        for target in cfg["target_modules"]:
            name = f"model.layers.{i}.self_attn.{target}"
            for tag in ("A", "B"):
                array = original.pop(f"base_model.model.{name}.lora_{tag}.weight")
                if array.shape[0 if tag == "A" else 1] != cfg["r"] or not np.isfinite(array).all():
                    raise ValueError("Invalid LoRA matrix")
                converted[f"language_model.{name}.lora_{tag.lower()}"] = np.ascontiguousarray(
                    array.T
                )
    if original or not converted:
        raise ValueError("Incomplete adapter mapping")
    config = dict(
        fine_tune_type="lora",
        num_layers=len(text["layer_types"]),
        lora_parameters={
            "rank": cfg["r"],
            "scale": cfg["lora_alpha"] / cfg["r"],
            "dropout": 0.0,
            "keys": sorted("self_attn." + m for m in cfg["target_modules"]),
        },
    )
    output.mkdir(parents=True, exist_ok=False)
    (output / "adapter_config.json").write_text(json.dumps(config))
    save_file(converted, output / "adapters.safetensors")
    print(f"Converted {len(converted)} adapter matrices")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run", type=Path)
    parser.add_argument("model", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    convert(args.run, args.model, args.output)
