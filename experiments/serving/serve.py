"""Serve a pinned base or HARNS PEFT checkpoint on a BF16-capable CUDA host."""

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


def stage_adapter(
    target: Path,
    revision: str | None,
    digests: dict[str, str],
    *,
    base: str,
    base_revision: str,
    adapter: str,
    directory: Path | None,
) -> int:
    for filename, digest in digests.items():
        staged = target / filename
        if directory is None:
            from huggingface_hub import hf_hub_download

            source = Path(hf_hub_download(adapter, filename, revision=revision))
        else:
            source = directory / filename
        copyfile(source, staged)
        with staged.open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError(f"SHA-256 mismatch for {filename}")
    config = json.loads((target / "adapter_config.json").read_bytes())
    if config["peft_type"] != "LORA":
        raise ValueError("The adapter must declare PEFT LoRA")
    if config.get("base_model_name_or_path") != base or config.get("revision") not in {
        None,
        base_revision,
    }:
        raise ValueError("Adapter configuration differs from the pinned base identity")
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
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--adapter-revision", help="Hugging Face adapter commit SHA")
    source.add_argument("--adapter-dir", type=Path, help="Stage a private local PEFT directory")
    source.add_argument("--base-only", action="store_true", help="Serve unchanged research weights")
    parser.add_argument("--base")
    parser.add_argument("--base-revision")
    parser.add_argument("--adapter-repo", default=ADAPTER)
    parser.add_argument("--max-model-len", type=int, default=24576)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=8000, type=int)
    args = parser.parse_args()
    if args.base_only and (args.base is None or args.base_revision is None):
        parser.error("Set --base and --base-revision for base-only research")
    args.base = args.base or BASE
    args.base_revision = args.base_revision or BASE_REVISION
    if args.adapter_revision is not None and not re.fullmatch(
        r"[a-f0-9]{40}", args.adapter_revision
    ):
        parser.error("--adapter-revision must be a full lowercase Hugging Face commit SHA")
    if not re.fullmatch(r"[a-f0-9]{40}", args.base_revision) or (
        args.base != BASE and args.base_revision == BASE_REVISION
    ):
        parser.error("Pass the full lowercase commit SHA of the selected base")
    if not 2048 <= args.max_model_len <= 24576:
        parser.error("--max-model-len must be between 2048 and 24576")
    key = os.getenv("VLLM_API_KEY", "")
    if not re.fullmatch(r"[A-Za-z0-9._~+/=-]+", key):
        parser.error("Set VLLM_API_KEY to a bearer token")
    for package, required in PACKAGES.items():
        if version(package) != required:
            parser.error(f"Install {package}=={required}")
    if args.base_only:
        if (
            set(FILES.values()) & os.environ.keys()
            or os.getenv("HARNS_MODEL_NAME", args.base) != args.base
            or key in args.base
        ):
            parser.error("Base-only serving requires the base name and no adapter digests")
        return serve(args, [])
    digests = {filename: os.getenv(key, "") for filename, key in FILES.items()}
    for filename, digest in digests.items():
        if not re.fullmatch(r"[a-f0-9]{64}", digest):
            parser.error(f"Set {FILES[filename]} to the lowercase SHA-256 of {filename}")
    name = os.getenv("HARNS_MODEL_NAME", "harns-course-pilot" if args.base == BASE else "")
    if args.base != BASE and name == "harns-course-pilot":
        parser.error("Use a separate alias for candidate inference")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,127}", name) or name == args.base:
        parser.error("HARNS_MODEL_NAME must be a distinct LoRA alias")
    if key in name:
        parser.error("Keep VLLM_API_KEY separate from the model alias")
    with TemporaryDirectory(prefix="harns-peft-") as temporary:
        rank = stage_adapter(
            Path(temporary),
            args.adapter_revision,
            digests,
            base=args.base,
            base_revision=args.base_revision,
            adapter=args.adapter_repo,
            directory=args.adapter_dir,
        )
        module = json.dumps({"name": name, "path": temporary, "base_model_name": args.base})
        return serve(
            args, ["--enable-lora", "--lora-modules", module, "--max-lora-rank", str(rank)]
        )


def serve(args: argparse.Namespace, adapter_options: list[str]) -> int:
    return subprocess.run(
        [
            "vllm",
            "serve",
            args.base,
            "--revision",
            args.base_revision,
            "--tokenizer-revision",
            args.base_revision,
            "--load-format",
            "safetensors",
            "--dtype",
            "bfloat16",
            "--language-model-only",
            *adapter_options,
            "--max-model-len",
            str(args.max_model_len),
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
