"""Consent-gated installation of the desktop's pinned, offline MLX profile."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from ssl import create_default_context
from tempfile import TemporaryDirectory
from threading import Event
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, ProxyHandler, Request, build_opener

from certifi import where

MODEL_ID = "mlx-community/Qwen3.5-4B-4bit"
MODEL_REVISION = "0e7ffd5c629ef7719d4cbc04069232580bfa9d9c"
RUNTIME_VERSION = "0.32.2"
PROFILE = "mlx"
STAGING = ".mlx-install"
_REPAIR = ".mlx-repair"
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
            ("config.json", 3366, "cb3e1a878a5c4a0505e0c9967da45820b2ca6bd3"),
            (
                "model.safetensors",
                3034300695,
                "5fb9acd0246866381cf8c5c354c6db1019f6498eec4ccb4f5edcc71ffeacb2db",
            ),
            ("model.safetensors.index.json", 101944, "40196ba58595ef9b3fad25a8a6daf3288b953c19"),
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
    source: Path, target: Path, *, assets: tuple[Asset, ...] | None = None
) -> None:
    """Copy and verify the same bytes that the isolated inference process will load."""
    target.mkdir()
    for asset in _MODEL[1:] if assets is None else assets:
        path = source / asset.filename
        if path.is_symlink() or not path.is_file():
            raise LocalModelError("A pinned inference file is missing or unsafe.")
        digest = _asset_digest(asset)
        remaining = asset.size
        with path.open("rb") as content, (target / asset.filename).open("xb") as copy:
            while remaining and (block := content.read(min(_BLOCK, remaining))):
                digest.update(block)
                copy.write(block)
                remaining -= len(block)
            if remaining or content.read(1) or digest.hexdigest() != asset.digest:
                raise LocalModelError("A pinned inference file failed its integrity check.")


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
    """Stage private downloads and publish the complete fixed-path profile together."""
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
    replacing = target.exists() or target.is_symlink()
    if replacing:
        if not owned_profile(target):
            raise LocalModelError("An unmanaged directory already occupies the MLX install path.")
        try:
            managed_python(target)
            if (target / "model").is_symlink():
                raise LocalModelError("The model must be in the managed model directory.")
            installed_model_bytes(target / "model", license_required=True)
            return
        except LocalModelError:
            pass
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
    if shutil.disk_usage(runtime).free < download_bytes() + 1024**3:
        raise LocalModelError("Model setup requires about 4 GB of free disk space.")
    stage.mkdir(mode=0o700)
    downloaded = 0
    phase = "Downloading runtime"
    deadline = time.monotonic() + _INSTALL_SECONDS

    def advance(size: int) -> None:
        nonlocal downloaded
        downloaded += size
        progress(phase, downloaded)

    try:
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
        model = stage / "model"
        model.mkdir()
        phase = "Downloading model"
        progress(phase, downloaded)
        for asset in _MODEL:
            _download(asset, model / asset.filename, advance, cancellation, deadline)
        _check(cancellation, deadline)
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
