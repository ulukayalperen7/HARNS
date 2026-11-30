"""Serve the pinned HARNS PEFT checkpoint on a bf16-capable CUDA host."""

import argparse
import json
import os
import re
import subprocess
from hashlib import file_digest
from importlib.metadata import version
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

BASE = "Qwen/Qwen3.5-4B"
BASE_REVISION = "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"
ADAPTER = "efekurucay/HARNS-Qwen3.5-4B-LoRA"
PACKAGES = {"vllm": "0.31.0", "transformers": "5.17.0"}
FILES = {
    "adapter_model.safetensors": "HARNS_MODEL_ADAPTER_SHA256",
    "adapter_config.json": "HARNS_MODEL_ADAPTER_CONFIG_SHA256",
}


def stage_adapter(target: Path, revision: str, digests: dict[str, str]) -> int:
    from huggingface_hub import hf_hub_download

    for filename, digest in digests.items():
        staged = target / filename
        copyfile(hf_hub_download(ADAPTER, filename, revision=revision), staged)
        with staged.open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError(f"SHA-256 mismatch for {filename}")
    config = json.loads((target / "adapter_config.json").read_bytes())
    if config["peft_type"] != "LORA":
        raise ValueError("The adapter must declare PEFT LoRA")
    ranks = [config["r"], *config.get("rank_pattern", {}).values()]
    if any(type(rank) is not int or rank <= 0 for rank in ranks):
        raise ValueError("Invalid PEFT LoRA rank")
    max_rank = max(ranks)
    for supported in (1, 8, 16, 32, 64, 128, 256, 320, 512):
        if supported >= max_rank:
            return supported
    raise ValueError("PEFT LoRA rank exceeds the vLLM limit")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adapter-revision", required=True, help="Hugging Face commit SHA")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=8000, type=int)
    args = parser.parse_args()
    if not re.fullmatch(r"[a-f0-9]{40}", args.adapter_revision):
        parser.error("--adapter-revision must be a full lowercase Hugging Face commit SHA")
    digests = {filename: os.getenv(key, "") for filename, key in FILES.items()}
    for filename, digest in digests.items():
        if not re.fullmatch(r"[a-f0-9]{64}", digest):
            parser.error(f"Set {FILES[filename]} to the lowercase SHA-256 of {filename}")
    name = os.getenv("HARNS_MODEL_NAME", "harns-course-pilot")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,127}", name) or name == BASE:
        parser.error("HARNS_MODEL_NAME must be a distinct LoRA alias")
    key = os.getenv("VLLM_API_KEY", "")
    if not re.fullmatch(r"[A-Za-z0-9._~+/=-]+", key) or key in name:
        parser.error("Set VLLM_API_KEY to a bearer token separate from the model alias")
    for package, required in PACKAGES.items():
        if version(package) != required:
            parser.error(f"Install {package}=={required}")
    with TemporaryDirectory(prefix="harns-peft-") as temporary:
        rank = stage_adapter(Path(temporary), args.adapter_revision, digests)
        module = json.dumps({"name": name, "path": temporary, "base_model_name": BASE})
        return subprocess.run(
            [
                "vllm",
                "serve",
                BASE,
                "--revision",
                BASE_REVISION,
                "--tokenizer-revision",
                BASE_REVISION,
                "--load-format",
                "safetensors",
                "--dtype",
                "bfloat16",
                "--language-model-only",
                "--enable-lora",
                "--lora-modules",
                module,
                "--max-lora-rank",
                str(rank),
                "--max-model-len",
                "24576",
                "--max-num-seqs",
                "1",
                "--enforce-eager",
                "--generation-config",
                "vllm",
                "--no-enable-log-requests",
                "--host",
                args.host,
                "--port",
                str(args.port),
            ],
            env=os.environ
            | {
                "VLLM_ALLOW_RUNTIME_LORA_UPDATING": "0",
                "VLLM_DEBUG_LOG_API_SERVER_RESPONSE": "false",
            },
            check=False,
        ).returncode


if __name__ == "__main__":
    raise SystemExit(main())
