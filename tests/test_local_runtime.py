"""Managed model startup uses the pinned local profile and reports real readiness."""

import json
import os
import subprocess
import sys
from pathlib import Path
from threading import Event
from typing import Any

import pytest

from harns.application import local_model_install as install
from harns.application import local_runtime
from harns.interfaces.desktop_api import DesktopAPI


@pytest.fixture
def managed_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "model root"
    monkeypatch.setattr(local_runtime, "model_directory", lambda: root)
    monkeypatch.setattr(install, "_MODEL", (install.Asset("weights", "", 10, ""),))
    return root


def managed_profile(root: Path) -> tuple[Path, Path]:
    profile = root / "runtime" / install.PROFILE
    python = profile / "python/bin/python3.13"
    python.parent.mkdir(parents=True)
    (profile / install._MARKER).write_bytes(install._IDENTITY)
    python.touch()
    packages = profile / "python/lib/python3.13/site-packages"
    (packages / "mlx_lm").mkdir(parents=True)
    (packages / "mlx_lm/server.py").touch()
    (packages / f"mlx_lm-{install.RUNTIME_VERSION}.dist-info").mkdir()
    (packages / f"mlx_lm-{install.RUNTIME_VERSION}.dist-info/METADATA").touch()
    model = profile / "model"
    model.mkdir()
    (model / "weights").write_bytes(b"0123456789")
    return python, model


def test_connected_runtime_needs_no_launch(monkeypatch: pytest.MonkeyPatch) -> None:
    status = {"runtime": "mlx", "connected": True, "models": ["local"]}

    def forbidden() -> Path:
        raise AssertionError("running server must not start another process")

    monkeypatch.setattr(local_runtime, "model_directory", forbidden)
    assert local_runtime.ManagedLocalModel(lambda: status).start() == status


def test_missing_runtime_is_explicit(managed_root: Path) -> None:
    manager = local_runtime.ManagedLocalModel(lambda: {"connected": False})
    status = manager.settings()
    assert status["offline_ready"] is False
    assert status["connected"] is False
    assert status["installed_bytes"] is None
    assert status["can_install"] is True
    assert not managed_root.exists()
    with pytest.raises(ValueError, match="not installed"):
        manager.start()


def test_interpretation_profile_pins_the_8bit_base_and_course_adapter() -> None:
    profile = local_runtime.interpretation_model_profile(adapted=True)
    assert profile["model_id"] == "mlx-community/Qwen3.5-4B-8bit"
    assert profile["revision"] == "1704583a86670ba531b7f2c92530a2f725cfd45b"
    assert (
        profile["assets_digest"]
        == "8be72cab22dd212274664e2aac711ca39a44eb2b71adac3e569a1f9c875cf2f0"
    )
    assert profile["adapter_sha256"] == local_runtime.COURSE_ADAPTER_FILES["adapters.safetensors"]
    assert (
        profile["adapter_config_sha256"]
        == local_runtime.COURSE_ADAPTER_FILES["adapter_config.json"]
    )


def test_desktop_study_uses_the_installed_blended_identity(
    managed_root: Path, tmp_path: Path
) -> None:
    adapter = managed_root / "models" / "harns-blended"
    assert local_runtime.default_local_adapter() is None
    adapter.mkdir(parents=True)
    assert local_runtime.default_local_adapter() == adapter
    api = DesktopAPI(tmp_path / "study", study_adapter=adapter)
    if sys.platform == "win32":
        from harns.application.windows_study_runtime import (
            interpretation_model_profile as windows_study_profile,
        )

        assert api._study_interpretation.profile == windows_study_profile(adapted=True)
    else:
        assert api._study_interpretation.profile == local_runtime.interpretation_model_profile(
            blended=True
        )
    with pytest.raises(install.LocalModelError, match="missing or invalid"):
        local_runtime._stage_adapter(
            adapter, tmp_path / "staged", local_runtime.BLENDED_ADAPTER_FILES
        )


def test_abandoned_stage_offers_retry_without_starting_download(managed_root: Path) -> None:
    staging = managed_root / "runtime" / install.STAGING
    staging.mkdir(parents=True)
    (staging / "partial-download").touch()
    status = local_runtime.ManagedLocalModel(lambda: {"connected": False}).settings()
    assert status["can_install"] is True and status["phase"] is None
    assert status["offline_ready"] is False
    assert "incomplete setup" in str(status["install_error"])
    assert (staging / "partial-download").is_file()


def test_outside_model_path_cannot_launch(managed_root: Path) -> None:
    runtime = managed_root / "runtime"
    runtime.mkdir(parents=True)
    (runtime / "model.json").write_text(
        json.dumps(
            {
                "base_url": "http://127.0.0.1:18080/v1",
                "model_id": install.MODEL_ID,
                "revision": install.MODEL_REVISION,
                "model_path": str(managed_root),
            }
        )
    )
    with pytest.raises(ValueError, match="managed model directory"):
        local_runtime.ManagedLocalModel(lambda: {"connected": False}).start()


def test_readiness_requires_actual_files_and_separates_local_connection(managed_root: Path) -> None:
    _, model = managed_profile(managed_root)
    manager = local_runtime.ManagedLocalModel(lambda: {"connected": False})
    status = manager.settings()
    assert status["offline_ready"] is True
    assert status["connected"] is False
    assert status["installed_bytes"] == 10
    (model / "weights").write_bytes(b"incomplete content")
    status = manager.settings()
    assert status["offline_ready"] is False
    assert status["installed_bytes"] is None
    assert status["can_install"] is True and status["repair_available"] is True
    assert "incomplete" in str(status["readiness_error"])


@pytest.mark.skipif(os.name != "posix", reason="Managed MLX uses POSIX filesystem features")
def test_installed_interpreter_cannot_redirect_to_another_environment(managed_root: Path) -> None:
    python, _ = managed_profile(managed_root)
    environment = python.parent.parent
    external = managed_root / "elsewhere"
    environment.rename(external)
    environment.symlink_to(external, target_is_directory=True)
    manager = local_runtime.ManagedLocalModel(lambda: {"connected": False})
    assert manager.settings()["offline_ready"] is False
    with pytest.raises(ValueError, match="outside its fixed installation directory"):
        manager.start()


@pytest.mark.skipif(os.name != "posix", reason="Managed MLX uses POSIX filesystem features")
def test_managed_start_uses_fixed_loopback_and_offline_environment(
    managed_root: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    python, model = managed_profile(managed_root)
    launched: list[Any] = []

    class Process:
        def poll(self) -> None:
            return None

    def launch(command: object, **kwargs: Any) -> Process:
        launched.append((command, kwargs))
        return Process()

    monkeypatch.setattr(subprocess, "Popen", launch)
    manager = local_runtime.ManagedLocalModel(lambda: {"connected": bool(launched)})
    assert manager.start()["connected"] is True
    assert manager.start()["connected"] is True
    assert manager.settings()["start_state"] == "running"
    assert len(launched) == 1
    command, options = launched[0]
    assert command == [
        str(python),
        "-IB",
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
    assert options["env"]["HF_HOME"] == str(managed_root / "runtime/huggingface")
    assert (managed_root / "runtime/huggingface/hub").is_dir()
    assert "shell" not in options


@pytest.mark.skipif(os.name != "posix", reason="Managed MLX uses POSIX filesystem features")
def test_process_exit_and_retry_are_independent_of_installation(
    managed_root: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    managed_profile(managed_root)
    process_exited = True
    launched = False

    class Process:
        def poll(self) -> int | None:
            return 1 if process_exited else None

    def launch(*args: Any, **kwargs: Any) -> Process:
        nonlocal launched
        launched = True
        return Process()

    monkeypatch.setattr(subprocess, "Popen", launch)
    manager = local_runtime.ManagedLocalModel(
        lambda: {"connected": launched and not process_exited}
    )
    with pytest.raises(ValueError, match="could not start"):
        manager.start()
    status = manager.settings()
    assert status["offline_ready"] is True and status["connected"] is False
    assert status["start_state"] == "failed"
    launched = False
    process_exited = False
    assert manager.start()["connected"] is True
    status = manager.settings()
    assert status["start_state"] == "running" and status["start_error"] is None


def test_download_requires_bridge_consent_and_reports_failed_attempt_and_retry(
    tmp_path: Path,
    managed_root: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    entered = Event()
    release = Event()
    attempts = 0

    def installer(runtime: Path, progress: install.Progress, cancellation: Event) -> None:
        nonlocal attempts
        assert runtime == managed_root / "runtime"
        attempts += 1
        progress("Downloading model", 100)
        entered.set()
        assert release.wait(5)
        if attempts == 1:
            raise OSError("private URL must not leak into settings")
        managed_profile(managed_root)

    monkeypatch.setattr(local_runtime, "install_profile", installer)
    api = DesktopAPI(tmp_path / "workspace")
    monkeypatch.setattr(api._local_model, "_status", lambda: {"connected": False})
    for bad_payload in [{}, {"consent": 1}, {"consent": False}, {"consent": True, "path": "/tmp"}]:
        assert api.install_local_model(bad_payload)["ok"] is False
    assert api.get_local_model_settings()["data"]["can_install"] is True
    assert attempts == 0 and not managed_root.exists()
    try:
        assert api.install_local_model({"consent": True})["ok"] is True
        assert entered.wait(5)
        worker = api._local_model._installer
        assert worker is not None
        assert api.install_local_model({"consent": True})["ok"] is True
        assert attempts == 1
        active = api.get_local_model_settings()["data"]
        assert active["downloaded_bytes"] == 100 and active["phase"] == "Downloading model"
        assert active["offline_ready"] is False
        release.set()
        worker.join(5)
        failed = api.get_local_model_settings()["data"]
        assert failed["phase"] is None and failed["can_install"] is True
        assert failed["offline_ready"] is False and failed["connected"] is False
        assert "retry" in failed["install_error"] and "private" not in failed["install_error"]

        entered.clear()
        release.clear()
        assert api.install_local_model({"consent": True})["ok"] is True
        assert entered.wait(5)
        worker = api._local_model._installer
        assert worker is not None
        release.set()
        worker.join(5)
        installed = api.get_local_model_settings()["data"]
        assert installed["offline_ready"] is True and installed["connected"] is False
        assert installed["phase"] is None and installed["install_error"] is None
        assert attempts == 2
    finally:
        release.set()
        api._local_model.stop()


def test_selected_course_adapter_rejects_a_substituted_checkpoint(tmp_path: Path) -> None:
    path = tmp_path / "input"
    path.mkdir()
    for filename in local_runtime.COURSE_ADAPTER_FILES:
        (path / filename).write_bytes(b"substituted")
    with pytest.raises(install.LocalModelError, match="differs"):
        local_runtime._stage_course_adapter(path, tmp_path / "staged")
