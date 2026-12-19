"""Run bounded study interpretations in a separately installed Windows x64 CPU environment."""

import ctypes
import json
import os
import platform
import subprocess
import sys
from collections.abc import Callable
from concurrent.futures import Future, wait
from contextlib import ExitStack
from ctypes import wintypes
from hashlib import sha256
from pathlib import Path
from stat import S_ISREG
from tempfile import TemporaryDirectory
from threading import Event, Lock, Thread
from time import monotonic

from harns.application.local_model_install import (
    Asset,
    LocalModelError,
    inference_assets_digest,
    stage_inference_assets,
)
from harns.application.local_runtime import MAX_INTERPRETATION_RESPONSE_BYTES
from harns.application.windows_study_job import WindowsStudyJob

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
_ONE_SHOT_WORKER_DIGEST = "abf6138d5a2e2d5ac1c00ce4829c9efc484b4a76124dde5677446dbe9e91da78"
_REQUEST_LIMIT = 16384
_TIMEOUT = 1800
_JOIN_JOB = """\
import ctypes
from ctypes import wintypes
import sys

# A Windows venv launcher can be a redirector. Enroll the actual interpreter
# before importing model libraries or handling any request.
kernel = ctypes.WinDLL("kernel32", use_last_error=True)
kernel.OpenJobObjectW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
kernel.OpenJobObjectW.restype = wintypes.HANDLE
kernel.GetCurrentProcess.restype = wintypes.HANDLE
kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
kernel.AssignProcessToJobObject.restype = wintypes.BOOL
kernel.CloseHandle.argtypes = [wintypes.HANDLE]
kernel.CloseHandle.restype = wintypes.BOOL
job = kernel.OpenJobObjectW(1, False, sys.argv[3])  # JOB_OBJECT_ASSIGN_PROCESS
if not job:
    raise ctypes.WinError()
try:
    if not kernel.AssignProcessToJobObject(job, kernel.GetCurrentProcess()):
        raise ctypes.WinError()
finally:
    kernel.CloseHandle(job)
"""
_GENERATE = """\
import importlib.metadata as metadata
import json
import os
from pathlib import Path
import sys

output = os.fdopen(os.dup(sys.stdout.fileno()), "wb")
with open(os.devnull, "wb") as discard:
    os.dup2(discard.fileno(), sys.stdout.fileno())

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

def read_request():
    line = sys.stdin.buffer.readline(16386)
    if not line:
        return None
    if not line.endswith(b"\\n") or len(line) > 16385:
        raise ValueError("Invalid study request frame")
    request = json.loads(line)
    if request["model"] != profile:
        raise ValueError("Study profile mismatch")
    settings = request["settings"]
    if (settings["temperature"] != 0 or settings["enable_thinking"] is not False
            or type(settings["max_tokens"]) is not int or not 1 <= settings["max_tokens"] <= 2048):
        raise ValueError("Unsupported study generation settings")
    return request

request = read_request()
if request is None:
    sys.exit(0)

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
model.eval()
turn_end = tokenizer.convert_tokens_to_ids("<|im_end|>")
if type(turn_end) is not int or turn_end != tokenizer.eos_token_id:
    raise ValueError("Unexpected Qwen assistant turn terminator")
configured = model.generation_config.eos_token_id
configured = [configured] if type(configured) is int else (configured or [])
stop = list(dict.fromkeys([turn_end, *configured]))

def generate(request):
    settings = request["settings"]
    batch = tokenizer.apply_chat_template(
        request["messages"], tokenize=True, add_generation_prompt=True, enable_thinking=False,
        return_dict=True, return_tensors="pt",
    )
    with torch.inference_mode():
        ids = model.generate(**batch, max_new_tokens=settings["max_tokens"], do_sample=False,
                             eos_token_id=stop, pad_token_id=tokenizer.pad_token_id)
    tokens = ids[0, batch["input_ids"].shape[1]:]
    finished = bool(len(tokens)) and int(tokens[-1]) in stop
    return json.dumps({
        "text": tokenizer.decode(tokens[:-1] if finished else tokens,
                                 skip_special_tokens=False, clean_up_tokenization_spaces=False),
        "finish_reason": "stop" if finished else "length",
    }).encode()

while request is not None:
    result = generate(request)
    if len(result) > 32768:
        raise ValueError("Study response too large")
    output.write(result + b"\\n")
    output.flush()
    request = read_request()
"""
_WORKER = _JOIN_JOB + _GENERATE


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


def one_shot_model_profile(*, adapted: bool = False) -> dict[str, str]:
    return interpretation_model_profile(adapted=adapted) | {
        "worker_digest": _ONE_SHOT_WORKER_DIGEST
    }


def previous_interpretation_model_profile(*, adapted: bool = False) -> dict[str, str]:
    return one_shot_model_profile(adapted=adapted) | {
        "runtime_version": _ORIGINAL_PACKAGES["transformers"],
        "packages": json.dumps(_ORIGINAL_PACKAGES, sort_keys=True, separators=(",", ":")),
    }


def legacy_interpretation_model_profile(*, adapted: bool = False) -> dict[str, str]:
    return previous_interpretation_model_profile(adapted=adapted) | {
        "worker_digest": _PRE_TURN_END_WORKER_DIGEST
    }


def _supported_host() -> bool:
    return sys.platform == "win32" and platform.machine().lower() in {"amd64", "x86_64"}


def _local(path: Path) -> Path:
    if path.drive.startswith("\\\\"):
        raise LocalModelError("Use local Windows study files.")
    resolved = path.resolve()
    if resolved.drive.startswith("\\\\"):
        raise LocalModelError("Use local Windows study files.")
    return resolved


class _FileBasicInfo(ctypes.Structure):
    _fields_ = [
        ("CreationTime", ctypes.c_longlong),
        ("LastAccessTime", ctypes.c_longlong),
        ("LastWriteTime", ctypes.c_longlong),
        ("ChangeTime", ctypes.c_longlong),
        ("FileAttributes", wintypes.DWORD),
    ]


def _file_identity(path: Path) -> tuple[Path, int, int, int, int, int]:
    if not S_ISREG(path.lstat().st_mode):
        raise LocalModelError(f"The Windows study file {path.name} is unsafe.")
    resolved = _local(path)
    with resolved.open("rb") as stream:
        fd = stream.fileno()
        state = os.fstat(fd)
        changed = state.st_ctime_ns
        if sys.platform == "win32":
            import msvcrt

            # Windows st_ctime is the creation time. Also observe metadata changes
            # so an in-place write with a restored modification time retires the worker.
            info = _FileBasicInfo()
            query = ctypes.WinDLL("kernel32", use_last_error=True).GetFileInformationByHandleEx
            query.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
            query.restype = wintypes.BOOL
            if not query(msvcrt.get_osfhandle(fd), 0, ctypes.byref(info), ctypes.sizeof(info)):
                raise ctypes.WinError()
            changed = info.ChangeTime
    return resolved, state.st_dev, state.st_ino, state.st_size, state.st_mtime_ns, changed


def _reap(process: subprocess.Popen[bytes], job: WindowsStudyJob) -> None:
    try:
        job.close()
    finally:
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
        finally:
            assert process.stdin is not None and process.stdout is not None
            process.stdin.close()
            process.stdout.close()


def _exchange(process: subprocess.Popen[bytes], frame: bytes, result: Future[bytes]) -> None:
    assert process.stdin is not None and process.stdout is not None
    try:
        process.stdin.write(frame)
        process.stdin.flush()
        line = process.stdout.readline(MAX_INTERPRETATION_RESPONSE_BYTES + 2)
        if not line:
            raise LocalModelError("The Windows study worker exited without a response. Retry.")
        if not line.endswith(b"\n") or not 1 < len(line) <= MAX_INTERPRETATION_RESPONSE_BYTES + 1:
            raise LocalModelError("The Windows study worker returned an invalid response frame.")
        result.set_result(line[:-1])
    except (OSError, LocalModelError) as error:
        result.set_exception(error)


class WindowsStudyWorker:
    """Keep one verified Windows profile and one in-flight generation per owner."""

    def __init__(self, runtime: Path, adapter: Path | None = None) -> None:
        self._runtime = runtime.absolute()
        self._adapter = adapter.absolute() if adapter is not None else None
        self._profile = interpretation_model_profile(adapted=adapter is not None)
        self._busy = Lock()
        self._closed = Event()
        self._process: subprocess.Popen[bytes] | None = None
        self._identity: object = None
        self._resources = ExitStack()

    def close(self) -> None:
        self._closed.set()
        with self._busy:
            self._retire()

    def _retire(self) -> None:
        self._process = None
        self._identity = None
        self._resources.close()

    def _input_identity(self, venv: Path, python: Path) -> object:
        groups = [(_local(self._runtime / "model"), BASE_FILES)]
        if self._adapter is not None:
            groups.append((_local(self._adapter), ADAPTER_FILES))
        try:
            interpreter = (_file_identity(python), _file_identity(venv / "pyvenv.cfg"))
        except FileNotFoundError as error:
            raise LocalModelError("The Windows study Python environment is missing.") from error
        packages = venv / "Lib" / "site-packages"
        try:
            package_state = packages.stat()
            installed = (_local(packages), package_state.st_ino, package_state.st_mtime_ns)
        except FileNotFoundError:
            installed = None
        try:
            files = tuple(
                _file_identity(root / asset.filename) for root, assets in groups for asset in assets
            )
        except FileNotFoundError as error:
            raise LocalModelError("Pinned Windows study model files are missing.") from error
        return self._profile, interpreter, installed, files

    def _start(
        self, venv: Path, python: Path, identity: object, check: Callable[[], None]
    ) -> subprocess.Popen[bytes]:
        with ExitStack() as resources:
            temporary = resources.enter_context(TemporaryDirectory(prefix="harns-study-"))
            directory = Path(temporary)
            stage_inference_assets(
                self._runtime / "model", directory / "model", assets=BASE_FILES, check=check
            )
            if self._adapter is not None:
                stage_inference_assets(
                    self._adapter, directory / "adapter", assets=ADAPTER_FILES, check=check
                )
            if identity != self._input_identity(venv, python):
                raise LocalModelError("Windows study files changed during verification. Retry.")
            check()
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
            job = WindowsStudyJob()
            resources.callback(job.close)
            creation_flags = 0
            if sys.platform == "win32":
                creation_flags = subprocess.CREATE_NO_WINDOW
            process = subprocess.Popen(
                [str(python), "-IB", "-c", _WORKER, json.dumps(self._profile), str(venv), job.name],
                cwd=directory,
                env=env,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                creationflags=creation_flags,
            )
            resources.callback(_reap, process, job)
            self._resources = resources.pop_all()
        self._process, self._identity = process, identity
        return process

    def generate(self, request: bytes, *, cancel: Event | None = None) -> bytes:
        if not _supported_host():
            raise LocalModelError("The selected study runtime requires Windows x64.")
        try:
            if not 0 < len(request) <= _REQUEST_LIMIT:
                raise ValueError("request size")
            payload = json.loads(request)
            if not isinstance(payload, dict) or payload.get("model") != self._profile:
                raise ValueError("profile mismatch")
            frame = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode() + b"\n"
            if len(frame) > _REQUEST_LIMIT + 1:
                raise ValueError("frame size")
        except (ValueError, RecursionError) as error:
            raise LocalModelError(
                "Study request differs from the selected Windows profile."
            ) from error
        if not self._busy.acquire(blocking=False):
            raise LocalModelError("The Windows study worker is busy. Retry after it finishes.")
        deadline = monotonic() + _TIMEOUT

        def check() -> None:
            if self._closed.is_set() or (cancel is not None and cancel.is_set()):
                raise LocalModelError("Windows study generation was cancelled.")
            if monotonic() >= deadline:
                raise LocalModelError("Windows study generation timed out. Retry.")

        thread = None
        try:
            check()
            venv = _local(self._runtime / "venv")
            python = venv / "Scripts" / "python.exe"
            identity = self._input_identity(venv, python)
            process = self._process
            if process is None or process.poll() is not None or self._identity != identity:
                self._retire()
                process = self._start(venv, python, identity, check)
            result: Future[bytes] = Future()
            thread = Thread(target=_exchange, args=(process, frame, result), daemon=True)
            thread.start()
            while not wait((result,), timeout=0.1).done:
                check()
            check()
            return result.result()
        except BaseException as error:
            self._retire()
            if isinstance(error, (OSError, subprocess.SubprocessError)):
                raise LocalModelError(
                    "The pinned Windows study runtime could not generate a response."
                ) from error
            raise
        finally:
            if thread is not None and thread.ident is not None:
                thread.join()
            self._busy.release()


def run_interpretation_model(
    request: bytes, *, runtime: Path, adapter: Path | None = None
) -> bytes:
    """Use a scoped worker for the single-request CLI entry point."""
    worker = WindowsStudyWorker(runtime, adapter)
    try:
        return worker.generate(request)
    finally:
        worker.close()
