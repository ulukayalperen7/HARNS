"""Manage the desktop's fixed Apple Silicon model runtime on loopback."""

import json
import os
import platform
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Lock, Thread

from harns.application.local_model_install import (
    BASE_URL,
    MODEL_BYTES,
    MODEL_DIRECTORY_NAME,
    MODEL_ID,
    MODEL_REVISION,
    PROFILE,
    RUNTIME_VERSION,
    STAGING,
    LocalModelError,
    download_bytes,
    inference_assets_digest,
    install_profile,
    installed_model_bytes,
    managed_python,
    owned_profile,
    process_environment,
    stage_inference_assets,
    validate_runtime,
)

_START_FAILURE = "The local model could not start. Check port 18080, then retry startup."
_INSTALL_FAILURE = (
    "Model setup could not finish. Check your connection and free disk space, then retry."
)
_INTERPRETATION_FAILURE = "The isolated MLX interpretation could not finish."
MAX_INTERPRETATION_RESPONSE_BYTES = 32768
COURSE_ADAPTER_FILES = {
    "adapters.safetensors": "f2b63e60a8076c9f88950f6533b19fddce78c762e6315ef6b99438958dbda2a2",
    "adapter_config.json": "12f4dd3eec31bb4771e522ada9ef59fb657137d8b6700d3faced2f045f3ad6f4",
}
BLENDED_ADAPTER_FILES = {
    "adapters.safetensors": "58742de3187e23d9367e23c40ee7794ce34b36c92ae64770ca2d778b7ea85ce9",
    "adapter_config.json": "f1c9578da10be9f28982a088e92da55bfc4142ddb1ce3a925bf7e287b1542cc2",
}
COMPACT_STUDY_PROTOCOL = "compact-study"
_INTERPRETATION_TEMPLATE = """\
import importlib.metadata
import json
import sys

request = json.load(sys.stdin)
profile = request["model"]
python_version = ".".join(map(str, sys.version_info[:3]))
runtime_version = importlib.metadata.version("mlx-lm")
if (python_version, runtime_version) != (profile["python"], profile["runtime_version"]):
    raise ValueError("Unexpected interpreter or MLX-LM version")

from mlx_lm import load, stream_generate
from mlx_lm.sample_utils import make_sampler

settings = request["settings"]
model, tokenizer = load(sys.argv[1]ADAPTER_ARGUMENT)
rendered = tokenizer.apply_chat_template(
    request["messages"], tokenize=False, add_generation_prompt=True,
    enable_thinking=settings["enable_thinking"],
)
prompt = tokenizer.encode(rendered, add_special_tokens=False)
parts = []
for chunk in stream_generate(
    model, tokenizer, prompt, max_tokens=settings["max_tokens"],
    sampler=make_sampler(temp=settings["temperature"]),
):
    parts.append(chunk.text)
sys.stdout.write(json.dumps({
    "text": "".join(parts), "finish_reason": chunk.finish_reason,
}, separators=(",", ":")))
"""


def model_directory() -> Path:
    version = platform.mac_ver()[0].partition(".")[0]
    if (
        sys.platform != "darwin"
        or platform.machine() != "arm64"
        or not version.isdigit()
        or int(version) < 14
    ):
        raise LocalModelError("Managed MLX requires Apple Silicon and macOS 14 or later.")
    return Path.home() / "Library" / "Application Support" / "HARNS"


@dataclass(frozen=True)
class InstalledModel:
    python: Path
    weights: Path
    size: int


def _installed(root: Path) -> InstalledModel:
    runtime = root / "runtime"
    profile = runtime / PROFILE
    if profile.is_symlink() or runtime.is_symlink():
        raise LocalModelError("The managed MLX profile must be a local directory.")
    managed = profile.is_dir()
    if managed:
        python = managed_python(profile)
        model = profile / "model"
    else:
        manifest = runtime / "model.json"
        if not manifest.is_file():
            raise LocalModelError("The local model runtime is not installed.")
        if manifest.is_symlink() or manifest.stat().st_size > 16384:
            raise LocalModelError("The local model runtime configuration is invalid.")
        model = root / "models" / MODEL_DIRECTORY_NAME
        settings = json.loads(manifest.read_text())
        if (
            not isinstance(settings, dict)
            or settings.get("base_url") != BASE_URL
            or settings.get("model_id") != MODEL_ID
            or settings.get("revision") != MODEL_REVISION
        ):
            raise LocalModelError("The local model profile does not match the supported revision.")
        if settings.get("model_path") != str(model):
            raise LocalModelError("The model must be in the managed model directory.")
        environment = runtime / ".venv"
        python = environment / "bin" / "python"
        validate_runtime(environment, python)
    if (
        model.is_symlink()
        or not model.is_dir()
        or model.resolve() != root.resolve() / model.relative_to(root)
    ):
        raise LocalModelError("The model must be in the managed model directory.")
    return InstalledModel(python, model, installed_model_bytes(model, license_required=managed))


def _interpretation_worker(adapted: bool) -> str:
    argument = ", adapter_path=sys.argv[2]" if adapted else ""
    return _INTERPRETATION_TEMPLATE.replace("ADAPTER_ARGUMENT", argument)


def default_local_adapter() -> Path | None:
    try:
        path = model_directory() / "models" / "harns-blended"
    except LocalModelError:
        return None
    return path if path.exists() or path.is_symlink() else None


def interpretation_model_profile(*, adapted: bool = False, blended: bool = False) -> dict[str, str]:
    files = BLENDED_ADAPTER_FILES if blended else COURSE_ADAPTER_FILES
    adapted = adapted or blended
    profile = {
        "model_id": MODEL_ID,
        "revision": MODEL_REVISION,
        "assets_digest": inference_assets_digest(),
        "runtime": "isolated_mlx",
        "runtime_version": RUNTIME_VERSION,
        "python": "3.13.18",
        "worker_digest": sha256(_interpretation_worker(adapted).encode()).hexdigest(),
    }

    if adapted:
        profile["adapter_sha256"] = files["adapters.safetensors"]
        profile["adapter_config_sha256"] = files["adapter_config.json"]
    if blended:
        profile["study_protocol"] = COMPACT_STUDY_PROTOCOL
    return profile


def _verified_adapter_file(source: Path, name: str, digest: str) -> bytes:
    path = source / name
    if source.is_symlink() or path.is_symlink() or not path.is_file():
        raise LocalModelError("The selected adapter is missing or invalid.")
    with path.open("rb") as stream:
        payload = stream.read(32 * 1024 * 1024 + 1)
    if len(payload) > 32 * 1024 * 1024 or sha256(payload).hexdigest() != digest:
        raise LocalModelError("The selected adapter differs from the pinned weights or config.")
    return payload


def _stage_adapter(source: Path, target: Path, files: dict[str, str]) -> None:
    target.mkdir()
    for name, digest in files.items():
        (target / name).write_bytes(_verified_adapter_file(source, name, digest))


def _stage_course_adapter(source: Path, target: Path) -> None:
    _stage_adapter(source, target, COURSE_ADAPTER_FILES)


def run_interpretation_model(request: bytes, *, adapter: Path | None = None) -> bytes:
    """Generate in a child process using a private copy of the verified model files."""
    try:
        installed = _installed(model_directory())
        with TemporaryDirectory(prefix="harns-interpretation-") as temporary:
            root = Path(temporary)
            model = root / "model"
            if adapter is not None:
                files = (
                    BLENDED_ADAPTER_FILES
                    if adapter == default_local_adapter()
                    else COURSE_ADAPTER_FILES
                )
                _stage_adapter(adapter, root / "adapter", files)
            stage_inference_assets(installed.weights, model)
            command = [
                "/usr/bin/sandbox-exec",
                "-p",
                "(version 1)(allow default)(deny network*)",
                str(installed.python),
                "-IB",
                "-c",
                _interpretation_worker(adapter is not None),
                str(model),
            ]
            if adapter is not None:
                command.append(str(root / "adapter"))
            output = subprocess.run(
                command,
                input=request,
                cwd=root,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                env=process_environment(root / "cache"),
                timeout=120,
                check=True,
            ).stdout
        if not output or len(output) > MAX_INTERPRETATION_RESPONSE_BYTES:
            raise LocalModelError(_INTERPRETATION_FAILURE)
        return output
    except (OSError, subprocess.SubprocessError) as error:
        raise LocalModelError(_INTERPRETATION_FAILURE) from error


class ManagedLocalModel:
    def __init__(self, status: Callable[[], dict[str, object]]) -> None:
        self._status = status
        self._lock = Lock()
        self._start_lock = Lock()
        self._process: subprocess.Popen[bytes] | None = None
        self._adapted_chat_model: str | None = None
        self._start_error: str | None = None
        self._installer: Thread | None = None
        self._cancel_install = Event()
        self._phase: str | None = None
        self._downloaded = 0
        self._install_error: str | None = None

    def settings(self, *, probe: bool = True) -> dict[str, object]:
        platform_supported = False
        can_install = False
        repair_available = False
        incomplete_setup = False
        installed = None
        readiness_error = None
        try:
            root = model_directory()
            platform_supported = True
            profile = root / "runtime" / PROFILE
            repair_available = owned_profile(profile)
            can_install = repair_available or (not profile.exists() and not profile.is_symlink())
            incomplete_setup = can_install and (profile.parent / STAGING).is_dir()
            installed = _installed(root)
        except LocalModelError as error:
            readiness_error = str(error)
        except (OSError, ValueError):
            readiness_error = "The managed model files could not be checked."
        status = self._status() if probe else {}
        connected = status.get("connected") is True
        models = status.get("models")
        with self._lock:
            process = self._process
            if process is not None and process.poll() is not None:
                self._start_error = _START_FAILURE
                self._process = None
            start_state = "stopped"
            if self._process is not None:
                start_state = "running" if connected else "starting"
            elif self._start_error is not None:
                start_state = "failed"
            return {
                "model_id": MODEL_ID,
                "revision": MODEL_REVISION,
                "runtime_version": RUNTIME_VERSION,
                "model_bytes": MODEL_BYTES,
                "download_bytes": download_bytes(),
                "installed_bytes": installed.size if installed else None,
                "offline_ready": installed is not None,
                "platform_supported": platform_supported,
                "can_install": can_install and installed is None and self._phase is None,
                "repair_available": repair_available and installed is None,
                "connected": connected if probe else None,
                "advertised_models": len(models) if isinstance(models, list) else 0,
                "start_state": start_state,
                "phase": self._phase,
                "downloaded_bytes": self._downloaded,
                "install_error": self._install_error
                or (
                    "An incomplete setup is on this device. Retry to start the download again."
                    if incomplete_setup and installed is None and self._phase is None
                    else None
                ),
                "start_error": self._start_error,
                "readiness_error": readiness_error,
            }

    def request_install(self) -> dict[str, object]:
        root = model_directory()
        with self._lock:
            if self._phase is None:
                try:
                    _installed(root)
                except (OSError, ValueError):
                    self._phase = "Preparing download"
                    self._downloaded = 0
                    self._install_error = None
                    self._cancel_install.clear()
                    self._installer = Thread(
                        target=self._install, args=(root / "runtime",), daemon=True
                    )
                    try:
                        self._installer.start()
                    except RuntimeError as error:
                        self._phase = None
                        self._installer = None
                        raise LocalModelError(_INSTALL_FAILURE) from error
        return self.settings(probe=False)

    def _install(self, runtime: Path) -> None:
        failure = None

        def update(phase: str, downloaded: int) -> None:
            with self._lock:
                self._phase = phase
                self._downloaded = downloaded

        try:
            install_profile(runtime, update, self._cancel_install)
        except LocalModelError as error:
            failure = str(error)
        except Exception:
            failure = _INSTALL_FAILURE
        finally:
            with self._lock:
                self._phase = None
                self._install_error = failure
                self._installer = None

    def start(self) -> dict[str, object]:
        with self._start_lock:
            try:
                return self._start()
            except LocalModelError as error:
                with self._lock:
                    self._start_error = str(error)
                raise
            except (OSError, ValueError) as error:
                with self._lock:
                    self._start_error = _START_FAILURE
                raise LocalModelError(_START_FAILURE) from error

    def _start(self) -> dict[str, object]:
        status = self._status()
        if status.get("connected"):
            return status
        root = model_directory()
        installed = _installed(root)
        if sys.platform == "win32":
            raise LocalModelError("Managed MLX requires Apple Silicon and macOS 14 or later.")
        with self._lock:
            self._start_error = None
            if self._process is None or self._process.poll() is not None:
                adapter_args = []
                adapter = default_local_adapter()
                if adapter is not None:
                    for name, digest in BLENDED_ADAPTER_FILES.items():
                        _verified_adapter_file(adapter, name, digest)
                    adapter_args = ["--adapter-path", str(adapter)]
                cache = root / "runtime" / "huggingface"
                (cache / "hub").mkdir(parents=True, exist_ok=True)
                log = root / "runtime" / "server.log"
                log_descriptor = os.open(
                    log, os.O_CREAT | os.O_APPEND | os.O_WRONLY | os.O_NOFOLLOW, 0o600
                )
                with os.fdopen(log_descriptor, "ab") as output:
                    self._process = subprocess.Popen(
                        [
                            str(installed.python),
                            "-IB",
                            "-m",
                            "mlx_lm.server",
                            "--model",
                            str(installed.weights),
                            *adapter_args,
                            "--host",
                            "127.0.0.1",
                            "--port",
                            "18080",
                        ],
                        cwd=root / "runtime",
                        stdin=subprocess.DEVNULL,
                        stdout=output,
                        stderr=subprocess.STDOUT,
                        env=process_environment(cache),
                    )
                self._adapted_chat_model = (
                    str(installed.weights.resolve()) if adapter_args else None
                )
            process = self._process
        deadline = time.monotonic() + 12
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise LocalModelError(_START_FAILURE)
            status = self._status()
            if status.get("connected"):
                return status
            time.sleep(0.25)
        return {**status, "error": "The local model is starting. Check its status shortly."}

    def chat_model(self, advertised: str) -> str:
        with self._lock:
            if (
                advertised == self._adapted_chat_model
                and self._process is not None
                and self._process.poll() is None
            ):
                return "default_model"
        return advertised

    def stop(self) -> None:
        with self._lock:
            self._cancel_install.set()
            installer = self._installer
        if installer is not None:
            installer.join(timeout=1)
        with self._start_lock:
            process = self._process
            if process is not None and process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
