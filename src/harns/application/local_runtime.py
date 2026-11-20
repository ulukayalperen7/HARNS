"""Start the installed Apple Silicon model runtime with a fixed loopback command."""

import json
import os
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from threading import Lock
from typing import Any


def model_directory() -> Path:
    if sys.platform != "darwin":
        raise ValueError("Managed MLX startup requires Apple Silicon macOS.")
    return Path.home() / "Library" / "Application Support" / "HARNS"


class ManagedLocalModel:
    def __init__(self, status: Callable[[], dict[str, object]]) -> None:
        self._status = status
        self._lock = Lock()
        self._process: subprocess.Popen[bytes] | None = None

    def start(self) -> dict[str, object]:
        with self._lock:
            status = self._status()
            if status.get("connected"):
                return status
            root = model_directory()
            manifest = root / "runtime" / "model.json"
            if not manifest.is_file() or manifest.stat().st_size > 16384:
                raise ValueError("The local model runtime is not installed.")
            settings: Any = json.loads(manifest.read_text())
            if (
                not isinstance(settings, dict)
                or settings.get("base_url") != "http://127.0.0.1:18080/v1"
            ):
                raise ValueError("The local model runtime configuration is invalid.")
            raw_path = settings.get("model_path")
            if not isinstance(raw_path, str):
                raise ValueError("The local model path is invalid.")
            model = Path(raw_path).resolve()
            if not model.is_dir() or not model.is_relative_to((root / "models").resolve()):
                raise ValueError("The configured model must be in the managed model directory.")
            python = root / "runtime" / ".venv" / "bin" / "python"
            if not python.is_file():
                raise ValueError("The local model interpreter is missing.")
            if self._process is None or self._process.poll() is not None:
                cache = root / "runtime" / "huggingface"
                (cache / "hub").mkdir(parents=True, exist_ok=True)
                environment = dict(
                    os.environ, HF_HOME=str(cache), HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1"
                )
                with (root / "runtime" / "server.log").open("ab") as output:
                    self._process = subprocess.Popen(
                        [
                            str(python),
                            "-m",
                            "mlx_lm.server",
                            "--model",
                            str(model),
                            "--host",
                            "127.0.0.1",
                            "--port",
                            "18080",
                        ],
                        stdin=subprocess.DEVNULL,
                        stdout=output,
                        stderr=subprocess.STDOUT,
                        env=environment,
                    )
            deadline = time.monotonic() + 12
            while time.monotonic() < deadline:
                status = self._status()
                if status.get("connected"):
                    return status
                if self._process.poll() is not None:
                    raise ValueError("The local model runtime could not start.")
                time.sleep(0.25)
            return {**status, "error": "The local model is starting. Connect again shortly."}

    def stop(self) -> None:
        with self._lock:
            if self._process is not None and self._process.poll() is None:
                self._process.terminate()
                try:
                    self._process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self._process.kill()
                    self._process.wait(timeout=5)
