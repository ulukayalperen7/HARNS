"""Run bounded study interpretations in a separately installed Windows x64 CPU environment."""

import json
import os
import platform
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from harns.application.local_model_install import (
    Asset,
    LocalModelError,
    inference_assets_digest,
    stage_inference_assets,
)
from harns.application.local_runtime import MAX_INTERPRETATION_RESPONSE_BYTES

MODEL = "Qwen/Qwen3.5-4B"
REVISION = "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"
PYTHON = "3.13.18"
_ORIGINAL_PACKAGES = {
    "torch": "2.11.0+cpu",
    "transformers": "5.5.4",
    "peft": "0.19.1",
    "accelerate": "1.15.0",
    "safetensors": "0.7.0",
    "tokenizers": "0.22.2",
    "huggingface-hub": "1.5.0",
}
PACKAGES = _ORIGINAL_PACKAGES | {
    "torch": "2.13.0+cpu",
    "transformers": "5.10.1",
    "filelock": "4.6.1",
    "setuptools": "84.2.1",
}
BASE_FILES = tuple(
    Asset(name, f"https://huggingface.co/{MODEL}/resolve/{REVISION}/{name}", size, digest)
    for name, size, digest in (
        ("chat_template.jinja", 7756, "a585dec894e63da457d9440ec6aa7caa16d20860"),
        ("config.json", 3161, "557d961b205319c6a7da5f757f565b69b3967b7d"),
        ("merges.txt", 3353259, "a494e019ca1502219fd0128658b979e5f05ae8e8"),
        (
            "model.safetensors-00001-of-00002.safetensors",
            5329398688,
            "26a93f066e1916adb13453dae5a0c707c0fbc71299ed98779571a907b8e74c61",
        ),
        (
            "model.safetensors-00002-of-00002.safetensors",
            3990429408,
            "cb544bd9bfae93dc59b0f22b292f5933573854a7f9b97835c67060d7d910e188",
        ),
        ("model.safetensors.index.json", 76196, "fddda6039f7c1d17260c9e923b8a72fd025d9a86"),
        (
            "tokenizer.json",
            12807982,
            "5f9e4d4901a92b997e463c1f46055088b6cca5ca61a6522d1b9f64c4bb81cb42",
        ),
        ("tokenizer_config.json", 16710, "eda48d3e75a8e59a8479ee4ec8b37f76e711d9c1"),
        ("vocab.json", 6722759, "0aa0ce0658d60ac4a5d609f4eadb0e8e43514176"),
    )
)
ADAPTER_FILES = (
    Asset(
        "adapter_config.json",
        "",
        1015,
        "2a8040aff7e8160a8a318926b090bea862faed6499c3fb93be993317531696fc",
    ),
    Asset(
        "adapter_model.safetensors",
        "",
        3674248,
        "b8535453a9028d161ab8c32f7e24358fd2e00bfe4c8d532f89f47df215b3d36e",
    ),
)
# Retained receipts from the original worker are replayable under its recorded identity.
_PRE_TURN_END_WORKER_DIGEST = "5741ec0fa2b41069f1903f88e228ae7f653e387ca46a6499e69fb270c94bc3d9"
_WORKER = """\
import importlib.metadata as metadata
import json
from pathlib import Path
import sys

def deny_network(event, args):
    if event in {"socket.connect", "socket.bind", "socket.getaddrinfo", "socket.sendto"}:
        raise PermissionError("Offline study process")
sys.addaudithook(deny_network)
profile = json.loads(sys.argv[1])
packages = json.loads(profile["packages"])
if not (sys.platform == "win32" and sys.version.split()[0] == profile["python"]
        and Path(sys.prefix).resolve() == Path(sys.argv[2]).resolve()
        and all(metadata.version(name) == version for name, version in packages.items())):
    raise ValueError("Unsupported local inference environment")
request = json.load(sys.stdin.buffer)
if request["model"] != profile:
    raise ValueError("Study profile mismatch")
settings = request["settings"]
if (settings["temperature"] != 0 or settings["enable_thinking"] is not False
        or type(settings["max_tokens"]) is not int or not 1 <= settings["max_tokens"] <= 2048):
    raise ValueError("Unsupported study generation settings")

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

model_path = str(Path("model").absolute())
tokenizer = AutoTokenizer.from_pretrained(
    model_path, local_files_only=True, trust_remote_code=False,
)
model = AutoModelForCausalLM.from_pretrained(
    model_path, dtype=torch.float32, attn_implementation="eager",
    use_safetensors=True, local_files_only=True, trust_remote_code=False,
)
if "adapter_sha256" in profile:
    from peft import PeftModel
    model = PeftModel.from_pretrained(model, str(Path("adapter").absolute()), local_files_only=True)
batch = tokenizer.apply_chat_template(
    request["messages"], tokenize=True, add_generation_prompt=True, enable_thinking=False,
    return_dict=True, return_tensors="pt",
)
model.eval()
turn_end = tokenizer.convert_tokens_to_ids("<|im_end|>")
if type(turn_end) is not int or turn_end != tokenizer.eos_token_id:
    raise ValueError("Unexpected Qwen assistant turn terminator")
configured = model.generation_config.eos_token_id
configured = [configured] if type(configured) is int else (configured or [])
stop = list(dict.fromkeys([turn_end, *configured]))
with torch.inference_mode():
    ids = model.generate(**batch, max_new_tokens=settings["max_tokens"], do_sample=False,
                         eos_token_id=stop, pad_token_id=tokenizer.pad_token_id)
tokens = ids[0, batch["input_ids"].shape[1]:]
finished = bool(len(tokens)) and int(tokens[-1]) in stop
sys.stdout.buffer.write(json.dumps({
    "text": tokenizer.decode(tokens[:-1] if finished else tokens,
                             skip_special_tokens=False, clean_up_tokenization_spaces=False),
    "finish_reason": "stop" if finished else "length",
}).encode())
"""


def interpretation_model_profile(*, adapted: bool = False) -> dict[str, str]:
    profile = {
        "model_id": MODEL,
        "revision": REVISION,
        "assets_digest": inference_assets_digest(BASE_FILES),
        "runtime": "windows_transformers_cpu_fp32",
        "runtime_version": PACKAGES["transformers"],
        "python": PYTHON,
        "packages": json.dumps(PACKAGES, sort_keys=True, separators=(",", ":")),
        "worker_digest": sha256(_WORKER.encode()).hexdigest(),
    }
    if adapted:
        profile.update(
            adapter_sha256=ADAPTER_FILES[1].digest, adapter_config_sha256=ADAPTER_FILES[0].digest
        )
    return profile


def previous_interpretation_model_profile(*, adapted: bool = False) -> dict[str, str]:
    return interpretation_model_profile(adapted=adapted) | {
        "runtime_version": _ORIGINAL_PACKAGES["transformers"],
        "packages": json.dumps(_ORIGINAL_PACKAGES, sort_keys=True, separators=(",", ":")),
    }


def legacy_interpretation_model_profile(*, adapted: bool = False) -> dict[str, str]:
    return previous_interpretation_model_profile(adapted=adapted) | {
        "worker_digest": _PRE_TURN_END_WORKER_DIGEST
    }


def _supported_host() -> bool:
    return sys.platform == "win32" and platform.machine().lower() in {"amd64", "x86_64"}


def run_interpretation_model(
    request: bytes, *, runtime: Path, adapter: Path | None = None
) -> bytes:
    """Load only the selected local files and return the worker's bounded response."""
    if not _supported_host():
        raise LocalModelError("The selected study runtime requires Windows x64.")
    profile = interpretation_model_profile(adapted=adapter is not None)
    try:
        if not 0 < len(request) <= 16384 or json.loads(request)["model"] != profile:
            raise LocalModelError("Study request differs from the selected Windows profile.")
        locations = (runtime,) if adapter is None else (runtime, adapter)
        if any(path.resolve().drive.startswith("\\\\") for path in locations):
            raise LocalModelError("Use local Windows study files.")
        venv = runtime / "venv"
        python = venv / "Scripts" / "python.exe"
        if not python.is_file() or not (venv / "pyvenv.cfg").is_file():
            raise LocalModelError("The Windows study Python environment is missing.")
        with TemporaryDirectory(prefix="harns-study-") as temporary:
            directory = Path(temporary)
            stage_inference_assets(runtime / "model", directory / "model", assets=BASE_FILES)
            if adapter is not None:
                stage_inference_assets(adapter, directory / "adapter", assets=ADAPTER_FILES)
            env = {key: os.environ[key] for key in ("SYSTEMROOT", "WINDIR") if key in os.environ}
            env.update(
                TEMP=temporary,
                TMP=temporary,
                HF_HOME=str(directory / "cache"),
                HF_HUB_OFFLINE="1",
                TRANSFORMERS_OFFLINE="1",
                HF_HUB_DISABLE_TELEMETRY="1",
                HF_HUB_DISABLE_IMPLICIT_TOKEN="1",
                TOKENIZERS_PARALLELISM="false",
            )
            result = subprocess.run(
                [
                    str(python.absolute()),
                    "-IB",
                    "-c",
                    _WORKER,
                    json.dumps(profile),
                    str(venv.resolve()),
                ],
                cwd=directory,
                env=env,
                input=request,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                check=True,
                timeout=1800,
            )
        if not 0 < len(result.stdout) <= MAX_INTERPRETATION_RESPONSE_BYTES:
            raise LocalModelError("The Windows study response exceeded the output bounds.")
        return result.stdout
    except LocalModelError:
        raise
    except (OSError, subprocess.SubprocessError, ValueError, TypeError, KeyError) as error:
        raise LocalModelError(
            "The pinned Windows study runtime could not generate a response."
        ) from error
