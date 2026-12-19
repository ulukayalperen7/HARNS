"""Exercise offline profile identity and staged worker inputs without a Windows installation."""

import json
import os
import subprocess
import sys
import venv
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from threading import Event
from time import monotonic, sleep
from typing import Any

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
    one_shot = windows.one_shot_model_profile(adapted=True)
    assert one_shot["worker_digest"] == (
        "abf6138d5a2e2d5ac1c00ce4829c9efc484b4a76124dde5677446dbe9e91da78"
    )
    assert one_shot | {"worker_digest": tuned["worker_digest"]} == tuned
    assert legacy | {"worker_digest": one_shot["worker_digest"]} == previous
    assert previous["runtime_version"] == "5.5.4"
    assert json.loads(previous["packages"])["torch"] == "2.11.0+cpu"
    assert tuned["runtime_version"] == "5.10.1"
    assert json.loads(tuned["packages"])["filelock"] == "4.6.1"
    assert (
        sum(a.size for a in windows.BASE_FILES if a.filename.endswith(".safetensors")) == 9319828096
    )


def _worker_fixture(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, adapted: bool = False
) -> tuple[windows.WindowsStudyWorker, bytes, Path, list[subprocess.Popen[bytes]]]:
    runtime = tmp_path / "çalışma alanı 研究"
    monkeypatch.setattr(windows, "_supported_host", lambda: True)
    monkeypatch.setenv("HF_TOKEN", "private")
    python = runtime / "venv/Scripts/python.exe"
    if sys.platform == "win32":
        venv.EnvBuilder().create(runtime / "venv")
    else:
        python.parent.mkdir(parents=True)
        python.touch()
        (runtime / "venv/pyvenv.cfg").touch()
    model = runtime / "model"
    model.mkdir()
    (model / "model.safetensors").write_bytes(b"base")
    (model / "pytorch_model.bin").touch()
    monkeypatch.setattr(
        windows, "BASE_FILES", (Asset("model.safetensors", "", 4, sha256(b"base").hexdigest()),)
    )
    adapter = runtime / "peft" if adapted else None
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
    script = windows._JOIN_JOB if sys.platform == "win32" else ""
    script += """
import json, os, sys, time
from pathlib import Path
assert Path("model/model.safetensors").read_bytes() == b"base"
for line in sys.stdin.buffer:
    request = json.loads(line)
    assert request["model"] == json.loads(sys.argv[1])
    if request.get("crash"):
        os._exit(2)
    if request.get("pause"):
        Path(sys.argv[2]).parent.joinpath("generating").touch()
        time.sleep(120)
    if request.get("oversize"):
        sys.stdout.buffer.write(b"x" * 40000 + b"\\n")
    else:
        sys.stdout.buffer.write(json.dumps({
            "pid": os.getpid(), "cwd": str(Path.cwd()), "text": request["text"]
        }, ensure_ascii=False).encode() + b"\\n")
    sys.stdout.buffer.flush()
"""
    monkeypatch.setattr(windows, "_WORKER", script)
    profile = windows.interpretation_model_profile(adapted=adapted)
    request = json.dumps({"model": profile, "text": "İşlem 研究"}, indent=2).encode()
    processes: list[subprocess.Popen[bytes]] = []
    real_popen = subprocess.Popen

    class TestJob:
        name = "posix-fixture"

        def close(self) -> None:
            if processes and processes[-1].poll() is None:
                processes[-1].kill()

    def start(
        command: list[str], *, cwd: Path, env: dict[str, str], **kwargs: Any
    ) -> subprocess.Popen[bytes]:
        assert command[:3] == [str(python), "-IB", "-c"]
        assert json.loads(command[4]) == profile
        assert env["HF_HUB_OFFLINE"] == "1" and "HF_TOKEN" not in env
        assert [p.name for p in (cwd / "model").iterdir()] == ["model.safetensors"]
        assert (cwd / "adapter").exists() is adapted
        if sys.platform != "win32":
            command[0] = sys.executable
        process = real_popen(command, cwd=cwd, env=env, **kwargs)
        processes.append(process)
        return process

    if sys.platform != "win32":
        monkeypatch.setattr(windows, "WindowsStudyJob", TestJob)
    monkeypatch.setattr(subprocess, "Popen", start)
    return windows.WindowsStudyWorker(runtime, adapter), request, model, processes


@pytest.mark.parametrize("adapted", [False, True])
def test_reuses_verified_copy_and_retires_it_when_sources_change(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, adapted: bool
) -> None:
    worker, request, model, processes = _worker_fixture(tmp_path, monkeypatch, adapted=adapted)
    try:
        first = json.loads(worker.generate(request))
        assert first["text"] == "İşlem 研究"
        assert json.loads(worker.generate(request)) == first
        assert len(processes) == 1
        replacement = model / "replacement"
        replacement.write_bytes(b"base")
        replacement.replace(model / "model.safetensors")
        second = json.loads(worker.generate(request))
        assert len(processes) == 2 and second["cwd"] != first["cwd"]
        assert processes[0].poll() is not None and not Path(first["cwd"]).exists()
        config = model.parent / "venv" / "pyvenv.cfg"
        state = config.stat()
        os.utime(config, ns=(state.st_atime_ns, state.st_mtime_ns + 1_000_000_000))
        third = json.loads(worker.generate(request))
        assert len(processes) == 3 and third["cwd"] != second["cwd"]
        assert processes[1].poll() is not None and not Path(second["cwd"]).exists()
        selected = model / "model.safetensors"
        original = selected.stat()
        selected.write_bytes(b"fake")
        os.utime(selected, ns=(original.st_atime_ns, original.st_mtime_ns))
        with pytest.raises(LocalModelError, match="integrity"):
            worker.generate(request)
        assert len(processes) == 3
        assert processes[2].poll() is not None and not Path(third["cwd"]).exists()
    finally:
        worker.close()


@pytest.mark.parametrize("failure", ["crash", "oversize", "timeout", "cancel", "shutdown"])
def test_worker_failure_reaps_process_and_allows_fresh_generation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    worker, request, model, processes = _worker_fixture(tmp_path, monkeypatch)
    initial = json.loads(worker.generate(request))
    payload = json.loads(request)
    message = {"crash": "exited", "oversize": "frame", "timeout": "timed out"}
    try:
        if failure in {"shutdown", "cancel"}:
            payload["pause"] = True
            cancel = Event()
            with ThreadPoolExecutor(max_workers=1) as pool:
                running = pool.submit(worker.generate, json.dumps(payload).encode(), cancel=cancel)
                try:
                    deadline = monotonic() + 5
                    while not (model.parent / "generating").exists() and monotonic() < deadline:
                        sleep(0.01)
                    assert (model.parent / "generating").exists()
                    with pytest.raises(LocalModelError, match="busy"):
                        worker.generate(request)
                finally:
                    if failure == "shutdown":
                        worker.close()
                    else:
                        cancel.set()
                with pytest.raises(LocalModelError, match="cancelled"):
                    running.result(timeout=5)
        else:
            payload["pause" if failure == "timeout" else failure] = True
            with monkeypatch.context() as timing:
                if failure == "timeout":
                    timing.setattr(windows, "_TIMEOUT", 0.3)
                with pytest.raises(LocalModelError, match=message[failure]):
                    worker.generate(json.dumps(payload).encode())
        assert len(processes) == 1 and processes[0].poll() is not None
        assert not Path(initial["cwd"]).exists()
        if failure == "shutdown":
            with pytest.raises(LocalModelError, match="cancelled"):
                worker.generate(request)
        else:
            recovered = json.loads(worker.generate(request))
            assert recovered["cwd"] != initial["cwd"] and len(processes) == 2
    finally:
        worker.close()
    assert all(process.poll() is not None for process in processes)


def test_rejects_non_windows_and_wrong_interpreter_before_model_import(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(windows, "_supported_host", lambda: False)
    with pytest.raises(LocalModelError, match="Windows x64"):
        windows.run_interpretation_model(b"{}", runtime=tmp_path)
    profile = windows.interpretation_model_profile()
    profile["python"] = "invalid"
    result = subprocess.run(
        [sys.executable, "-IB", "-c", windows._GENERATE, json.dumps(profile), str(tmp_path)],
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
            prelude + windows._GENERATE,
            json.dumps(profile),
            sys.prefix,
            json.dumps([ending, text, reason]),
        ],
        input=(json.dumps(request).encode() + b"\n") * 2,
        cwd=tmp_path,
        capture_output=True,
        check=True,
    )
    lines = result.stdout.splitlines()
    assert [json.loads(line) for line in lines] == [
        {"text": text, "finish_reason": reason},
        {"text": text, "finish_reason": reason},
    ]
    if reason == "stop" and text == '{"refuse":true}':
        assert proposal_json(lines[0]) == {"refuse": True}
    else:
        with pytest.raises(RoutingRejected):
            proposal_json(lines[0])
