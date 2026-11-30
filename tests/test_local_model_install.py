"""Model setup accepts only pinned bytes and publishes a complete profile at once."""

import hashlib
import io
import json
import os
import shutil
import tarfile
import time
from collections.abc import Callable
from pathlib import Path
from threading import Event
from typing import Any

import pytest

from harns.application import local_model_install as install
from harns.application import local_runtime


def test_pinned_model_sizes_and_paths() -> None:
    assert install.MODEL_BYTES == 5_163_536_033
    assert install.download_bytes() == 5_270_400_373
    name = install.MODEL_ID.split("/")[1]
    assert f"{name}-{install.MODEL_REVISION}" == install.MODEL_DIRECTORY_NAME
    assert f"mlx-{install.MODEL_DIRECTORY_NAME}" == install.PROFILE


@pytest.mark.skipif(os.name != "posix", reason="Managed MLX setup uses POSIX file locking")
@pytest.mark.parametrize("content", [b"correct", b"corrupt"])
def test_downloaded_model_is_verified_before_offline_registration(
    content: bytes, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runtime = tmp_path / "runtime"
    environment = runtime / ".venv"
    interpreter = environment / "bin/python"
    interpreter.parent.mkdir(parents=True)
    interpreter.touch()
    packages = environment / "lib/python3.13/site-packages"
    for path in ("mlx_lm/server.py", f"mlx_lm-{install.RUNTIME_VERSION}.dist-info/METADATA"):
        (packages / path).parent.mkdir(parents=True)
        (packages / path).touch()

    manifest = runtime / "model.json"
    manifest.write_text("prior configuration")
    model = tmp_path / "models" / install.MODEL_DIRECTORY_NAME
    model.mkdir(parents=True)
    weights = model / "model.safetensors"
    weights.write_bytes(content)
    asset = install.Asset(weights.name, "", 7, hashlib.sha256(b"correct").hexdigest())
    monkeypatch.setattr(install, "_MODEL", (install._MODEL[0], asset))

    def forbidden(*args: object) -> None:
        pytest.fail("Offline registration must not download any assets")

    monkeypatch.setattr(install, "_download", forbidden)
    if content == b"correct":
        install.install_profile(runtime, lambda phase, size: None, Event())
        assert json.loads(manifest.read_text()) == {
            "base_url": install.BASE_URL,
            "model_id": install.MODEL_ID,
            "revision": install.MODEL_REVISION,
            "model_path": str(model),
        }
        assert local_runtime._installed(tmp_path) == local_runtime.InstalledModel(
            interpreter, model, 7
        )
    else:
        with pytest.raises(install.LocalModelError, match="integrity"):
            install.install_profile(runtime, lambda phase, size: None, Event())
        assert manifest.read_text() == "prior configuration"
    assert not (runtime / install.PROFILE).exists()
    assert weights.read_bytes() == content


def test_inference_uses_only_hash_checked_copies_of_pinned_assets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    model = tmp_path / "model"
    model.mkdir()
    asset = install.Asset("model.safetensors", "", 7, hashlib.sha256(b"correct").hexdigest())
    license_file = install.Asset("LICENSE", "", 0, "")
    monkeypatch.setattr(install, "_MODEL", (license_file, asset))
    weights = model / asset.filename
    weights.write_bytes(b"correct")
    (model / "adapter.safetensors").write_bytes(b"unregistered")
    staged = tmp_path / "staged"
    install.stage_inference_assets(model, staged)
    assert list(staged.iterdir()) == [staged / asset.filename]
    weights.write_bytes(b"corrupt")
    assert (staged / asset.filename).read_bytes() == b"correct"
    with pytest.raises(install.LocalModelError, match="integrity"):
        install.stage_inference_assets(model, tmp_path / "rejected")


@pytest.mark.skipif(os.name != "posix", reason="Managed MLX setup uses POSIX file locking")
def test_verified_snapshot_supplies_model_files_when_installing_runtime(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runtime = tmp_path / "runtime"
    snapshot = tmp_path / "models" / install.MODEL_DIRECTORY_NAME
    snapshot.mkdir(parents=True)
    model = install.Asset("model.safetensors", "", 3, hashlib.sha256(b"mlx").hexdigest())
    license_file = install.Asset(
        "LICENSE", "", 3, hashlib.sha1(b"blob 3\0MIT", usedforsecurity=False).hexdigest()
    )
    (snapshot / model.filename).write_bytes(b"mlx")
    runtime.mkdir()
    (runtime / "Qwen-LICENSE").write_bytes(b"MIT")
    monkeypatch.setattr(install, "_MODEL", (license_file, model))
    monkeypatch.setattr(install, "_wheels", tuple)
    monkeypatch.setattr(shutil, "disk_usage", lambda path: type("Space", (), {"free": 10**12})())
    monkeypatch.setattr(install, "_run", lambda *args: None)

    def download(
        asset: install.Asset,
        target: Path,
        advance: Callable[[int], None],
        cancellation: Event,
        deadline: float,
    ) -> None:
        assert asset == install._PYTHON
        with tarfile.open(target, "w:gz"):
            pass

    monkeypatch.setattr(install, "_download", download)
    install.install_profile(runtime, lambda phase, size: None, Event())
    published = runtime / install.PROFILE / "model"
    assert (published / model.filename).read_bytes() == b"mlx"
    assert (published / "LICENSE").read_bytes() == b"MIT"
    assert (snapshot / model.filename).read_bytes() == b"mlx"


@pytest.mark.parametrize(
    ("content", "valid"),
    [(b"correct", True), (b"wrong", False), (b"corrupt", False), (b"correct extra", False)],
)
def test_streamed_download_size_and_digest(
    content: bytes, valid: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    asset = install.Asset(
        "weights.safetensors",
        "https://huggingface.co/test/weights.safetensors",
        7,
        hashlib.sha256(b"correct").hexdigest(),
    )

    class Opener:
        def open(self, request: Any, *, timeout: int) -> io.BytesIO:
            assert request.full_url == asset.url
            assert request.headers["Accept-encoding"] == "identity"
            assert timeout == 20
            return io.BytesIO(content)

    monkeypatch.setattr(install, "build_opener", lambda *handlers: Opener())
    destination = tmp_path / asset.filename
    sizes: list[int] = []
    if valid:
        install._download(asset, destination, sizes.append, Event(), time.monotonic() + 1)
        assert destination.read_bytes() == content
    else:
        with pytest.raises(install.LocalModelError, match="integrity"):
            install._download(asset, destination, sizes.append, Event(), time.monotonic() + 1)
    assert sum(sizes) <= asset.size


@pytest.mark.parametrize(
    "url",
    [
        "file:///tmp/file",
        "http://huggingface.co/file",
        "https://huggingface.co.evil.invalid/",
        "https://huggingface.co:9000/",
        "https://alice@huggingface.co/",
    ],
)
def test_unexpected_download_destinations_fail(url: str) -> None:
    with pytest.raises(install.LocalModelError, match="unexpected address"):
        install._check_url(url)


@pytest.mark.skipif(os.name != "posix", reason="Managed MLX setup uses POSIX file locking")
def test_partial_installation_stays_unpublished_and_retries_after_interruption(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runtime = tmp_path / "runtime"
    stage = runtime / install.STAGING
    published = runtime / install.PROFILE
    stage.mkdir(parents=True)
    (stage / "abandoned").touch()
    (runtime / "model.json").write_text("externally configured")
    wheel = install.Asset("runtime.whl", "https://files.pythonhosted.org/wheel", 5, "")
    weights = install.Asset("model.safetensors", "https://huggingface.co/weights", 3, "")
    monkeypatch.setattr(install, "_wheels", lambda: (wheel,))
    monkeypatch.setattr(install, "_MODEL", (weights,))
    monkeypatch.setattr(shutil, "disk_usage", lambda path: type("Space", (), {"free": 10**12})())
    cancelled = Event()
    progress: list[tuple[str, int]] = []
    commands: list[list[str]] = []
    stop_while_downloading = True

    def download(
        asset: install.Asset,
        target: Path,
        advance: Callable[[int], None],
        cancellation: Event,
        deadline: float,
    ) -> None:
        assert not published.exists()
        assert not (stage / "abandoned").exists()
        if asset == install._PYTHON:
            with tarfile.open(target, "w:gz") as archive:
                file = tarfile.TarInfo("python/bin/python3.13")
                file.size = 1
                archive.addfile(file, io.BytesIO(b"x"))
        elif asset == weights and stop_while_downloading:
            cancellation.set()
            install._check(cancellation, deadline)
        else:
            target.write_bytes(b"x" * asset.size)
        advance(asset.size)

    def run(command: list[str], cwd: Path, cancellation: Event, deadline: float) -> None:
        assert Path(command[0]).is_file()
        commands.append(command)

    monkeypatch.setattr(install, "_download", download)
    monkeypatch.setattr(install, "_run", run)

    def update(phase: str, bytes_downloaded: int) -> None:
        assert not published.exists()
        progress.append((phase, bytes_downloaded))

    with pytest.raises(install.LocalModelError, match="interrupted"):
        install.install_profile(runtime, update, cancelled)
    assert not stage.exists() and not published.exists()

    cancelled.clear()
    stop_while_downloading = False
    install.install_profile(runtime, update, cancelled)
    assert not stage.exists()
    assert (published / "python/bin/python3.13").is_file()
    assert (published / "model/model.safetensors").read_bytes() == b"xxx"
    assert (runtime / "model.json").read_text() == "externally configured"
    assert commands[3][0] == str(stage / "python/bin/python3.13")
    assert "--no-index" in commands[3] and "--no-deps" in commands[3]
    assert commands[5][-2:] == ["mlx_lm.server", "--help"]
    assert progress[-1] == (
        "Finishing installation",
        install._PYTHON.size + wheel.size + weights.size,
    )
    assert install.owned_profile(published)


@pytest.mark.skipif(os.name != "posix", reason="Managed MLX setup uses POSIX file locking")
def test_repair_preserves_original_if_install_fails_and_replaces_owned_profile_on_retry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runtime = tmp_path / "runtime"
    profile = runtime / install.PROFILE
    profile.mkdir(parents=True)
    marker = profile / install._MARKER
    marker.write_bytes(install._IDENTITY)
    (profile / "incomplete").touch()
    monkeypatch.setattr(shutil, "disk_usage", lambda path: type("Space", (), {"free": 10**12})())
    monkeypatch.setattr(install, "_wheels", tuple)
    monkeypatch.setattr(install, "_MODEL", ())
    should_fail = True

    def download(
        asset: install.Asset,
        target: Path,
        advance: Callable[[int], None],
        cancellation: Event,
        deadline: float,
    ) -> None:
        if should_fail:
            raise OSError("Network interrupted")
        assert (profile / "incomplete").is_file()
        with tarfile.open(target, "w:gz"):
            pass

    monkeypatch.setattr(install, "_download", download)
    monkeypatch.setattr(install, "_run", lambda *args: None)

    def update(phase: str, size: int) -> None:
        assert (profile / "incomplete").is_file()

    with pytest.raises(OSError, match="Network interrupted"):
        install.install_profile(runtime, update, Event())
    assert (profile / "incomplete").is_file()
    assert not (runtime / install.STAGING).exists()
    should_fail = False
    install.install_profile(runtime, update, Event())
    assert install.owned_profile(profile)
    assert not (profile / "incomplete").exists()
    assert not (runtime / install._REPAIR).exists()


@pytest.mark.skipif(os.name != "posix", reason="Managed MLX setup uses POSIX file locking")
def test_unmanaged_profile_is_not_replaced(tmp_path: Path) -> None:
    profile = tmp_path / install.PROFILE
    profile.mkdir()
    configuration = profile / "other-config.json"
    configuration.touch()
    with pytest.raises(install.LocalModelError, match="unmanaged directory"):
        install.install_profile(tmp_path, lambda phase, size: None, Event())
    assert configuration.is_file()
