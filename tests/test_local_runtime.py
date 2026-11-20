"""Managed model startup never accepts a caller-selected command or model path."""

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from harns.application import local_runtime


def test_connected_runtime_needs_no_launch(monkeypatch: pytest.MonkeyPatch) -> None:
    status = {"runtime": "mlx", "connected": True, "models": ["local"]}

    def forbidden() -> Path:
        raise AssertionError("running server must not start another process")

    monkeypatch.setattr(local_runtime, "model_directory", forbidden)
    assert local_runtime.ManagedLocalModel(lambda: status).start() == status


def test_missing_runtime_is_explicit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(local_runtime, "model_directory", lambda: tmp_path)
    with pytest.raises(ValueError, match="not installed"):
        local_runtime.ManagedLocalModel(lambda: {"connected": False}).start()


def test_outside_model_path_cannot_launch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "runtime").mkdir()
    (tmp_path / "runtime/model.json").write_text(
        json.dumps(
            {
                "base_url": "http://127.0.0.1:18080/v1",
                "model_path": str(tmp_path),
            }
        )
    )
    monkeypatch.setattr(local_runtime, "model_directory", lambda: tmp_path)
    with pytest.raises(ValueError, match="managed model directory"):
        local_runtime.ManagedLocalModel(lambda: {"connected": False}).start()


def test_managed_start_uses_fixed_loopback_and_offline_environment(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime = tmp_path / "runtime"
    (runtime / ".venv/bin").mkdir(parents=True)
    (runtime / ".venv/bin/python").touch()
    model = tmp_path / "models/local-model"
    model.mkdir(parents=True)
    (runtime / "model.json").write_text(
        json.dumps(
            {
                "base_url": "http://127.0.0.1:18080/v1",
                "model_path": str(model),
            }
        )
    )
    launched: list[Any] = []

    class Process:
        def poll(self) -> None:
            return None

    def launch(command: object, **kwargs: Any) -> Process:
        launched.append((command, kwargs))
        return Process()

    monkeypatch.setattr(local_runtime, "model_directory", lambda: tmp_path)
    monkeypatch.setattr(subprocess, "Popen", launch)
    manager = local_runtime.ManagedLocalModel(lambda: {"connected": bool(launched)})
    assert manager.start()["connected"] is True
    assert manager.start()["connected"] is True
    assert len(launched) == 1
    command, options = launched[0]
    assert command == [
        str(runtime / ".venv/bin/python"),
        "-m",
        "mlx_lm.server",
        "--model",
        str(model),
        "--host",
        "127.0.0.1",
        "--port",
        "18080",
    ]
    assert options["env"]["HF_HUB_OFFLINE"] == "1"
    assert options["env"]["TRANSFORMERS_OFFLINE"] == "1"
    assert options["env"]["HF_HOME"] == str(runtime / "huggingface")
    assert (runtime / "huggingface/hub").is_dir()
    assert "shell" not in options
