"""Consent-gated installation of the desktop's pinned, offline MLX profile."""

from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import tarfile
import time
from collections.abc import Callable
from contextlib import nullcontext
from dataclasses import dataclass
from pathlib import Path
from ssl import create_default_context
from tempfile import TemporaryDirectory
from threading import Event
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, ProxyHandler, Request, build_opener

from certifi import where

MODEL_ID = "mlx-community/Qwen3.5-4B-8bit"
MODEL_REVISION = "1704583a86670ba531b7f2c92530a2f725cfd45b"
MODEL_DIRECTORY_NAME = f"{MODEL_ID.rsplit('/', 1)[-1]}-{MODEL_REVISION}"
RUNTIME_VERSION = "0.32.2"
PROFILE = f"mlx-{MODEL_DIRECTORY_NAME}"
STAGING = f".{PROFILE}-install"
_REPAIR = f".{PROFILE}-repair"
BASE_URL = "http://127.0.0.1:18080/v1"
_MARKER = ".harns-managed-model"
_IDENTITY = f"{MODEL_ID}\n{MODEL_REVISION}\n{RUNTIME_VERSION}\n".encode()
_CONTROL_FILES = {"config.json", "tokenizer_config.json", "chat_template.jinja"}
_MODEL_URL = f"https://huggingface.co/{MODEL_ID}/resolve/{MODEL_REVISION}"
_LICENSE_URL = (
    "https://huggingface.co/Qwen/Qwen3.5-4B/resolve/"
    "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a/LICENSE"
)
_SUPPORTED_HOSTS = frozenset(
    {
        "github.com",
        "release-assets.githubusercontent.com",
        "files.pythonhosted.org",
        "huggingface.co",
        "us.aws.cdn.hf.co",
        "eu.aws.cdn.hf.co",
        "cas-bridge.xethub.hf.co",
        "cdn-lfs.hf.co",
        "cdn-lfs-us-1.hf.co",
        "cdn-lfs-eu-1.hf.co",
    }
)
_BLOCK = 1024 * 1024
_INSTALL_SECONDS = 2 * 60 * 60
_RUNTIME_SECONDS = 180
Progress = Callable[[str, int], None]


class LocalModelError(ValueError):
    """Bounded user-facing setup or startup failure."""


@dataclass(frozen=True)
class Asset:
    filename: str
    url: str
    size: int
    digest: str


_PYTHON = Asset(
    "python.tar.gz",
    "https://github.com/astral-sh/python-build-standalone/releases/download/20261110/"
    "cpython-3.13.18%2B20261110-aarch64-apple-darwin-install_only.tar.gz",
    25_598_083,
    "1afd3983237c2a10277345f235be730e9cb49a123e0574ed252dbf3a841a24e4",
)

# The immutable Hub tree supplies Git blob IDs and LFS SHA-256 digests.
_MODEL = (
    Asset("LICENSE", _LICENSE_URL, 11544, "f938136e3adacfd92be087f6e113b5d6d97f678f"),
    *(
        Asset(name, f"{_MODEL_URL}/{name}", size, digest)
        for name, size, digest in (
            ("chat_template.jinja", 7756, "a585dec894e63da457d9440ec6aa7caa16d20860"),
            ("config.json", 3366, "f56eb9d8b1bd3bf5f0beb296038555c48b049859"),
            (
                "model.safetensors",
                5136696107,
                "87c362fdb36bdee8e32ff5961bdceca58d26c2d9b00738543cc0e17e985b46ce",
            ),
            ("model.safetensors.index.json", 101944, "4e32124654a0cc8c20b4fd93ccdb139f4aa3794b"),
            ("preprocessor_config.json", 390, "2ea84a437d448ff71b08df68fdd949d5cc4ebb64"),
            ("processor_config.json", 1300, "7ad6acdf4203f22b7b990e36ccc3a1fe38563d5e"),
            (
                "tokenizer.json",
                19989343,
                "87a7830d63fcf43bf241c3c5242e96e62dd3fdc29224ca26fed8ea333db72de4",
            ),
            ("tokenizer_config.json", 1139, "a068e2468cff426a9b105006e74e044030a6faf4"),
            ("video_preprocessor_config.json", 385, "3ba673a5ad7d4d13f54155ecd38b2a94a6dac8fe"),
            ("vocab.json", 6722759, "0aa0ce0658d60ac4a5d609f4eadb0e8e43514176"),
        )
    ),
)
MODEL_BYTES = sum(asset.size for asset in _MODEL)


def _wheels() -> tuple[Asset, ...]:
    return tuple(
        Asset(wheel["filename"], wheel["url"], wheel["size"], wheel["sha256"])
        for wheel in json.loads(Path(__file__).with_name("local_model_wheels.json").read_text())
    )


def download_bytes() -> int:
    return _PYTHON.size + MODEL_BYTES + sum(asset.size for asset in _wheels())


def installed_model_bytes(directory: Path, *, license_required: bool) -> int:
    assets = _MODEL if license_required else _MODEL[1:]
    for asset in assets:
        path = directory / asset.filename
        if path.is_symlink() or not path.is_file() or path.stat().st_size != asset.size:
            raise LocalModelError("Managed model files are missing or incomplete.")
        if asset.filename in _CONTROL_FILES:
            digest = _asset_digest(asset)
            digest.update(path.read_bytes())
            if digest.hexdigest() != asset.digest:
                raise LocalModelError("A managed model configuration failed its integrity check.")
    return sum(asset.size for asset in assets)


def inference_assets_digest(assets: tuple[Asset, ...] | None = None) -> str:
    """Identify the exact set of files available to controlled inference."""
    selected = _MODEL[1:] if assets is None else assets
    manifest = [(asset.filename, asset.size, asset.digest) for asset in selected]
    return hashlib.sha256(json.dumps(manifest, separators=(",", ":")).encode()).hexdigest()


def stage_inference_assets(
    source: Path,
    target: Path,
    *,
    assets: tuple[Asset, ...] | None = None,
    check: Callable[[], None] | None = None,
) -> None:
    """Copy and verify the same bytes that the isolated inference process will load."""
    target.mkdir()
    for asset in _MODEL[1:] if assets is None else assets:
        _verify_asset(asset, source / asset.filename, target / asset.filename, check=check)


def owned_profile(profile: Path) -> bool:
    marker = profile / _MARKER
    return (
        not profile.is_symlink()
        and not marker.is_symlink()
        and marker.is_file()
        and marker.stat().st_size == len(_IDENTITY)
        and marker.read_bytes() == _IDENTITY
    )


def managed_python(profile: Path) -> Path:
    environment = profile / "python"
    python = environment / "bin" / "python3.13"
    if (
        not owned_profile(profile)
        or environment.resolve() != profile.resolve() / "python"
        or not python.resolve().is_relative_to(environment.resolve())
    ):
        raise LocalModelError(
            "The managed MLX runtime is outside its fixed installation directory."
        )
    validate_runtime(environment, python)
    return python


def validate_runtime(environment: Path, python: Path) -> None:
    package_path = Path("lib/python3.13/site-packages")
    packages = environment / package_path
    required = (Path("mlx_lm/server.py"), Path(f"mlx_lm-{RUNTIME_VERSION}.dist-info/METADATA"))
    if (
        not python.is_file()
        or packages.resolve() != environment.resolve() / package_path
        or any(
            not (packages / path).is_file()
            or (packages / path).resolve() != packages.resolve() / path
            for path in required
        )
    ):
        raise LocalModelError("The pinned MLX runtime is missing or incomplete.")


def _check_url(url: str) -> None:
    parsed = urlsplit(url)
    if (
        parsed.scheme != "https"
        or parsed.hostname not in _SUPPORTED_HOSTS
        or parsed.port is not None
        or parsed.username is not None
        or parsed.password is not None
    ):
        raise LocalModelError("The download source returned an unexpected address.")


class _Redirect(HTTPRedirectHandler):
    max_redirections = 5

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]
        _check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _check(cancellation: Event, deadline: float) -> None:
    if cancellation.is_set():
        raise LocalModelError("Model installation was interrupted. Start the download again.")
    if time.monotonic() >= deadline:
        raise LocalModelError("Model setup timed out. Retry with a stable internet connection.")


def _asset_digest(asset: Asset) -> hashlib._Hash:
    if len(asset.digest) == 64:
        return hashlib.sha256()
    # Non-LFS assets use Git's blob header as part of the pinned digest.
    return hashlib.sha1(f"blob {asset.size}\0".encode(), usedforsecurity=False)


def _verify_asset(
    asset: Asset,
    path: Path,
    target: Path | None = None,
    *,
    check: Callable[[], None] | None = None,
) -> None:
    if path.is_symlink() or not path.is_file():
        raise LocalModelError(f"Pinned model file {asset.filename} is missing or unsafe.")
    digest = _asset_digest(asset)
    remaining = asset.size
    with path.open("rb") as content, target.open("xb") if target else nullcontext() as copy:
        while remaining:
            if check is not None:
                check()
            if not (block := content.read(min(_BLOCK, remaining))):
                break
            digest.update(block)
            if copy is not None:
                copy.write(block)
            remaining -= len(block)
        if remaining or content.read(1) or digest.hexdigest() != asset.digest:
            raise LocalModelError(f"Pinned model file {asset.filename} failed its integrity check.")


def _download(
    asset: Asset, path: Path, progress: Callable[[int], None], cancellation: Event, deadline: float
) -> None:
    _check(cancellation, deadline)
    _check_url(asset.url)
    opener = build_opener(
        ProxyHandler({}), HTTPSHandler(context=create_default_context(cafile=where())), _Redirect()
    )
    digest = _asset_digest(asset)
    request = Request(asset.url, headers={"Accept-Encoding": "identity"})
    with opener.open(request, timeout=20) as response, path.open("xb") as output:
        remaining = asset.size
        while remaining:
            _check(cancellation, deadline)
            chunk = response.read1(min(remaining, _BLOCK))
            if not chunk:
                break
            digest.update(chunk)
            output.write(chunk)
            remaining -= len(chunk)
            progress(len(chunk))
        if remaining or response.read(1) or digest.hexdigest() != asset.digest:
            raise LocalModelError("A download failed its integrity check. Retry installation.")


def process_environment(cache: Path) -> dict[str, str]:
    return {
        "PATH": "/usr/bin:/bin",
        "HOME": str(Path.home()),
        "LANG": "en_US.UTF-8",
        "HF_HOME": str(cache),
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "HF_HUB_DISABLE_IMPLICIT_TOKEN": "1",
        "HF_HUB_DISABLE_TELEMETRY": "1",
        "PIP_CONFIG_FILE": os.devnull,
        "PYTHONDONTWRITEBYTECODE": "1",
    }


def _run(command: list[str], cwd: Path, cancellation: Event, deadline: float) -> None:
    _check(cancellation, deadline)
    with subprocess.Popen(
        command,
        cwd=cwd,
        env=process_environment(cwd / "cache"),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    ) as process:
        expires = min(deadline, time.monotonic() + _RUNTIME_SECONDS)
        try:
            while process.poll() is None:
                _check(cancellation, expires)
                cancellation.wait(0.1)
        finally:
            if process.poll() is None:
                process.kill()
        if process.returncode != 0:
            raise LocalModelError("The pinned MLX runtime could not install. Retry model setup.")


def install_profile(runtime: Path, progress: Progress, cancellation: Event) -> None:
    """Verify local model files or stage downloads, then publish the fixed-path profile."""
    if sys.platform == "win32":
        raise LocalModelError("Managed MLX requires Apple Silicon and macOS 14 or later.")
    import fcntl

    runtime.mkdir(parents=True, exist_ok=True)
    if runtime.is_symlink():
        raise LocalModelError("The managed runtime directory must be a local directory.")
    lock_path = runtime / ".mlx-install.lock"
    descriptor = os.open(lock_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "a+b") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise LocalModelError("Another HARNS window is installing the model.") from error
        _install_locked(runtime, progress, cancellation)


def _install_locked(runtime: Path, progress: Progress, cancellation: Event) -> None:
    target = runtime / PROFILE
    stage = runtime / STAGING
    backup = runtime / _REPAIR
    deadline = time.monotonic() + _INSTALL_SECONDS

    def check() -> None:
        _check(cancellation, deadline)

    replacing = target.exists() or target.is_symlink()
    if replacing:
        if not owned_profile(target):
            raise LocalModelError("An unmanaged directory already occupies the MLX install path.")
        try:
            managed_python(target)
            if (target / "model").is_symlink():
                raise LocalModelError("The model must be in the managed model directory.")
            progress("Verifying installed model", 0)
            for asset in _MODEL:
                _verify_asset(asset, target / "model" / asset.filename, check=check)
            check()
            return
        except LocalModelError:
            check()
    if backup.exists() or backup.is_symlink():
        if not owned_profile(backup):
            raise LocalModelError("An unmanaged directory already occupies the MLX repair path.")
        if not replacing:
            backup.rename(target)
            replacing = True
        else:
            shutil.rmtree(backup)
    if stage.is_symlink():
        raise LocalModelError("The model staging directory must be a local directory.")
    if stage.exists():
        shutil.rmtree(stage)
    snapshot = runtime.parent / "models" / MODEL_DIRECTORY_NAME
    reuse = snapshot.exists() or snapshot.is_symlink()
    if reuse:
        fixed_path = runtime.parent.resolve() / "models" / MODEL_DIRECTORY_NAME
        if not snapshot.is_dir() or snapshot.resolve() != fixed_path:
            raise LocalModelError("The downloaded model must be in its fixed local directory.")
        if not replacing and _register_snapshot(runtime, snapshot, progress, check):
            return

    required_space = download_bytes() + 1024**3
    if shutil.disk_usage(runtime).free < required_space:
        gigabytes = math.ceil(required_space / 10**8) / 10
        raise LocalModelError(f"Model setup requires about {gigabytes:g} GB of free disk space.")
    stage.mkdir(mode=0o700)
    downloaded = 0
    phase = "Downloading runtime"

    def advance(size: int) -> None:
        nonlocal downloaded
        downloaded += size
        progress(phase, downloaded)

    try:
        model = stage / "model"
        model.mkdir()
        model_downloads = _MODEL
        if reuse:
            progress("Verifying downloaded model", downloaded)
            for asset in _MODEL[1:]:
                _verify_asset(asset, snapshot / asset.filename, model / asset.filename, check=check)
            model_downloads = _MODEL[:1]
            license_file = runtime / "Qwen-LICENSE"
            if license_file.is_file():
                _verify_asset(_MODEL[0], license_file, model / "LICENSE", check=check)
                model_downloads = ()
        with TemporaryDirectory(dir=stage) as directory:
            downloads = Path(directory)
            files = (_PYTHON, *_wheels())
            progress(phase, downloaded)
            for asset in files:
                _download(asset, downloads / asset.filename, advance, cancellation, deadline)
            progress("Installing runtime", downloaded)
            with tarfile.open(downloads / _PYTHON.filename, "r:gz") as archive:
                archive.extractall(stage, filter="data")
            python = stage / "python" / "bin" / "python3.13"
            pip = [str(python), "-IB", "-m", "pip", "--isolated", "--disable-pip-version-check"]
            _run(
                [
                    *pip,
                    "install",
                    "--no-index",
                    "--no-deps",
                    "--no-compile",
                    "--no-cache-dir",
                    *(str(downloads / asset.filename) for asset in files[1:]),
                ],
                downloads,
                cancellation,
                deadline,
            )
            _run([*pip, "check"], downloads, cancellation, deadline)
            _run(
                [str(python), "-IB", "-m", "mlx_lm.server", "--help"],
                downloads,
                cancellation,
                deadline,
            )
        if model_downloads:
            phase = "Downloading model"
            progress(phase, downloaded)
            for asset in model_downloads:
                _download(asset, model / asset.filename, advance, cancellation, deadline)
        check()
        progress("Finishing installation", downloaded)
        (stage / _MARKER).write_bytes(_IDENTITY)
        if replacing:
            target.rename(backup)
        try:
            stage.rename(target)
        except OSError:
            if replacing:
                backup.rename(target)
            raise
        if replacing:
            shutil.rmtree(backup, ignore_errors=True)
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def _register_snapshot(
    runtime: Path, snapshot: Path, progress: Progress, check: Callable[[], None]
) -> bool:
    environment = runtime / ".venv"
    if environment.is_symlink():
        return False
    try:
        validate_runtime(environment, environment / "bin" / "python")
    except LocalModelError:
        return False
    # MLX can pick up extra weights or tokenizer files when it loads a directory directly.
    allowed = {asset.filename for asset in _MODEL} | {".cache", ".gitattributes"}
    if any(path.name not in allowed for path in snapshot.iterdir()):
        return False
    progress("Verifying downloaded model", 0)
    for asset in _MODEL[1:]:
        _verify_asset(asset, snapshot / asset.filename, check=check)
    check()
    manifest = {
        "base_url": BASE_URL,
        "model_id": MODEL_ID,
        "revision": MODEL_REVISION,
        "model_path": str(snapshot),
    }
    with TemporaryDirectory(dir=runtime) as directory:
        staged_manifest = Path(directory) / "model.json"
        staged_manifest.touch(mode=0o600)
        staged_manifest.write_text(json.dumps(manifest, indent=2) + "\n")
        staged_manifest.replace(runtime / "model.json")
    return True
