"""Exercise offline profile identity and staged worker inputs without a Windows installation."""

import json
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from harns.application import windows_study_runtime as windows
from harns.application.local_model_install import Asset, LocalModelError
from harns.application.model_routing import RoutingRejected, proposal_json


def test_windows_profile_pins_upstream_weights_and_original_adapter() -> None:
    base = windows.interpretation_model_profile()
    tuned = windows.interpretation_model_profile(adapted=True)
    assert base["model_id"] == "Qwen/Qwen3.5-4B"
    assert len(base["revision"]) == 40
    assert tuned == {
        **base,
        "adapter_sha256": windows.ADAPTER_FILES[1].digest,
        "adapter_config_sha256": windows.ADAPTER_FILES[0].digest,
    }
    assert json.loads(base["packages"])["torch"] == "2.13.0+cpu"
    legacy = windows.legacy_interpretation_model_profile(adapted=True)
    assert legacy["worker_digest"] != tuned["worker_digest"]
    previous = windows.previous_interpretation_model_profile(adapted=True)
    assert legacy | {"worker_digest": tuned["worker_digest"]} == previous
    assert previous["runtime_version"] == "5.5.4"
    assert json.loads(previous["packages"])["torch"] == "2.11.0+cpu"
    assert tuned["runtime_version"] == "5.10.1"
    assert json.loads(tuned["packages"])["filelock"] == "4.6.1"
    assert (
        sum(a.size for a in windows.BASE_FILES if a.filename.endswith(".safetensors")) == 9319828096
    )


@pytest.mark.parametrize("adapted", [False, True])
def test_windows_stages_verified_files_with_an_isolated_child(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, adapted: bool
) -> None:
    monkeypatch.setattr(windows, "_supported_host", lambda: True)
    monkeypatch.setenv("HF_TOKEN", "private")
    python = tmp_path / "venv/Scripts/python.exe"
    python.parent.mkdir(parents=True)
    python.touch()
    (tmp_path / "venv/pyvenv.cfg").touch()
    model = tmp_path / "model"
    model.mkdir()
    (model / "model.safetensors").write_bytes(b"base")
    (model / "pytorch_model.bin").touch()
    monkeypatch.setattr(
        windows, "BASE_FILES", (Asset("model.safetensors", "", 4, sha256(b"base").hexdigest()),)
    )
    adapter = tmp_path / "peft" if adapted else None
    if adapter:
        adapter.mkdir()
        names = ["adapter_config.json", "adapter_model.safetensors"]
        for name in names:
            (adapter / name).write_bytes(b"peft")
        monkeypatch.setattr(
            windows,
            "ADAPTER_FILES",
            tuple(Asset(name, "", 4, sha256(b"peft").hexdigest()) for name in names),
        )
    profile = windows.interpretation_model_profile(adapted=adapted)
    request = json.dumps({"model": profile}).encode()
    with patch.object(subprocess, "run") as run:

        def inspect_files(
            command: list[str], *, cwd: Path, env: dict[str, str], input: bytes, **kwargs: object
        ) -> SimpleNamespace:
            assert command[:3] == [str(python), "-IB", "-c"]
            assert json.loads(command[4]) == profile
            assert env["HF_HUB_OFFLINE"] == "1" and "HF_TOKEN" not in env
            assert input == request
            assert [p.name for p in (cwd / "model").iterdir()] == ["model.safetensors"]
            assert (cwd / "adapter").exists() is adapted
            return SimpleNamespace(stdout=b'{"text":"{}","finish_reason":"stop"}')

        run.side_effect = inspect_files
        assert windows.run_interpretation_model(request, runtime=tmp_path, adapter=adapter)
        (model / "model.safetensors").write_bytes(b"fake")
        with pytest.raises(LocalModelError, match="integrity"):
            windows.run_interpretation_model(request, runtime=tmp_path, adapter=adapter)
        run.assert_called_once()


def test_rejects_non_windows_and_wrong_interpreter_before_model_import(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(windows, "_supported_host", lambda: False)
    with pytest.raises(LocalModelError, match="Windows x64"):
        windows.run_interpretation_model(b"{}", runtime=tmp_path)
    profile = windows.interpretation_model_profile()
    profile["python"] = "invalid"
    result = subprocess.run(
        [sys.executable, "-IB", "-c", windows._WORKER, json.dumps(profile), str(tmp_path)],
        input=b"{}",
        capture_output=True,
        check=False,
    )
    assert result.returncode and b"Unsupported local inference environment" in result.stderr


@pytest.mark.parametrize("adapted", [False, True])
@pytest.mark.parametrize(
    ("ending", "text", "reason"),
    [
        (248046, '{"refuse":true}', "stop"),
        (248044, '{"refuse":true}', "stop"),
        (248046, '{"refuse":', "stop"),
        (123, '{"refuse":true}', "length"),
        (248046, '{"refuse":true}<|im_start|>', "stop"),
    ],
)
def test_worker_uses_pinned_local_loaders_and_preserves_generation_boundary(
    tmp_path: Path, adapted: bool, ending: int, text: str, reason: str
) -> None:
    profile = windows.interpretation_model_profile(adapted=adapted)
    # Exercise the worker in a disposable Python process with deterministic tensor doubles.
    prelude = """
import contextlib, importlib.metadata, json, os, pathlib, socket, sys, types
from unittest.mock import MagicMock
profile = json.loads(sys.argv[1])
sys.platform = "win32"
sys.version = profile["python"]
importlib.metadata.version = json.loads(profile["packages"]).__getitem__
model = MagicMock()
model.generation_config.eos_token_id = 248044
test_end, test_text, test_reason = json.loads(sys.argv[3])
def generate(**kwargs):
    assert kwargs["eos_token_id"] == [248046, 248044]
    assert kwargs["pad_token_id"] == 248044
    result = MagicMock()
    result.__getitem__.return_value = [41, test_end]
    return result
model.generate.side_effect = generate
batch = {"input_ids": types.SimpleNamespace(shape=(1, 4))}
tokenizer = MagicMock()
tokenizer.apply_chat_template.return_value = batch
tokenizer.eos_token_id = 248046
tokenizer.pad_token_id = 248044
tokenizer.convert_tokens_to_ids.side_effect = {"<|im_end|>": 248046}.__getitem__
def decode(tokens, **options):
    assert tokens == ([41] if test_reason == "stop" else [41, test_end])
    assert options == {"skip_special_tokens": False, "clean_up_tokenization_spaces": False}
    return test_text
tokenizer.decode.side_effect = decode
def load_model(path, **options):
    assert pathlib.Path(path) == pathlib.Path.cwd() / "model"
    assert options["use_safetensors"] and options["local_files_only"]
    assert not options["trust_remote_code"]
    try:
        socket.getaddrinfo("example.invalid", 80)
    except PermissionError:
        pass
    else:
        raise AssertionError("Network access allowed")
    return model
def load_tokenizer(path, **options):
    assert options == {"local_files_only": True, "trust_remote_code": False}
    return tokenizer
def load_adapter(base, path, **options):
    assert base is model and pathlib.Path(path) == pathlib.Path.cwd() / "adapter"
    assert options == {"local_files_only": True}
    return model
sys.modules["torch"] = types.SimpleNamespace(
    float32=object(), inference_mode=contextlib.nullcontext)
sys.modules["transformers"] = types.SimpleNamespace(
    AutoTokenizer=types.SimpleNamespace(from_pretrained=load_tokenizer),
    AutoModelForCausalLM=types.SimpleNamespace(from_pretrained=load_model))
sys.modules["peft"] = types.SimpleNamespace(
    PeftModel=types.SimpleNamespace(from_pretrained=load_adapter))
"""
    request = {
        "model": profile,
        "messages": [],
        "settings": {"temperature": 0, "enable_thinking": False, "max_tokens": 4},
    }
    result = subprocess.run(
        [
            sys.executable,
            "-IB",
            "-c",
            prelude + windows._WORKER,
            json.dumps(profile),
            sys.prefix,
            json.dumps([ending, text, reason]),
        ],
        input=json.dumps(request).encode(),
        cwd=tmp_path,
        capture_output=True,
        check=True,
    )
    assert json.loads(result.stdout) == {"text": text, "finish_reason": reason}
    if reason == "stop" and text == '{"refuse":true}':
        assert proposal_json(result.stdout) == {"refuse": True}
    else:
        with pytest.raises(RoutingRejected):
            proposal_json(result.stdout)
