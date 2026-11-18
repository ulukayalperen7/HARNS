"""Exercise the installed package from outside the repository in real processes."""

import json
import os
import subprocess
import sys
from collections.abc import Callable
from importlib.metadata import version
from pathlib import Path

import pytest

type RunCli = Callable[..., subprocess.CompletedProcess[str]]


@pytest.fixture
def run_cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> RunCli:
    monkeypatch.delenv("HARNS_LOG_LEVEL", raising=False)
    monkeypatch.delenv("PYTHONPATH", raising=False)

    def run(*args: str, log_level: str | None = None) -> subprocess.CompletedProcess[str]:
        environment = os.environ.copy()
        if log_level is not None:
            environment["HARNS_LOG_LEVEL"] = log_level
        return subprocess.run(
            [sys.executable, "-I", "-m", "harns", *args],
            cwd=tmp_path,
            env=environment,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )

    return run


def test_smoke_checks_startup_without_creating_files(run_cli: RunCli, tmp_path: Path) -> None:
    result = run_cli("smoke")
    assert result.returncode == 0
    assert json.loads(result.stdout) == {"status": "ok", "version": version("harns")}
    assert json.loads(result.stderr)["message"] == "smoke_check_passed"
    assert list(tmp_path.iterdir()) == []


def test_configuration_failure_returns_nonzero_without_secret_or_traceback(run_cli: RunCli) -> None:
    result = run_cli("smoke", log_level="private-value\nforged-log")
    assert result.returncode == 2
    assert result.stdout == ""
    assert "private-value" not in result.stderr
    assert "Traceback" not in result.stderr
    payload = json.loads(result.stderr)
    assert payload["level"] == "ERROR"
    assert payload["message"].startswith("configuration_error: HARNS_LOG_LEVEL must be")


def test_log_level_filters_logs_but_preserves_command_result(run_cli: RunCli) -> None:
    result = run_cli("smoke", log_level="ERROR")
    assert result.returncode == 0
    assert json.loads(result.stdout)["status"] == "ok"
    assert result.stderr == ""


def test_reference_demo_executes_real_domain_operations(run_cli: RunCli) -> None:
    result = run_cli("reference-demo")
    assert result.returncode == 0
    assert json.loads(result.stdout) == {
        "fixture": "synthetic; not actual index membership",
        "identity_reused": True,
        "historical_members": 2,
        "current_members": 1,
        "frozen_members": 2,
        "system_edit_blocked": True,
    }
    assert json.loads(result.stderr)["message"] == "reference_demo_completed"


@pytest.mark.parametrize("flag", ["--help", "--version"])
def test_help_and_version_do_not_require_valid_runtime_settings(run_cli: RunCli, flag: str) -> None:
    result = run_cli(flag, log_level="invalid")
    assert result.returncode == 0
    assert "harns" in result.stdout
    assert result.stderr == ""
    if flag == "--version":
        assert result.stdout.strip() == f"harns {version('harns')}"


@pytest.mark.parametrize("args", [[], ["unknown"], ["smoke", "--unknown"]])
def test_invalid_command_returns_usage_error(run_cli: RunCli, args: list[str]) -> None:
    result = run_cli(*args)
    assert result.returncode == 2
    assert result.stdout == ""
    assert "usage:" in result.stderr


def test_import_does_not_read_settings_or_configure_logging(tmp_path: Path) -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            "import os, logging; os.environ['HARNS_LOG_LEVEL'] = 'invalid'; "
            "import harns.config, harns.logging, harns.interfaces.cli; "
            "assert not logging.getLogger('harns').handlers; "
            "assert not logging.getLogger().handlers",
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == result.stderr == ""


def test_storage_cli_requires_explicit_connection_without_leaking_it(
    run_cli: RunCli,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("HARNS_DATABASE_URL", raising=False)
    result = run_cli("storage-init")
    assert result.returncode == 2
    assert json.loads(result.stdout)["error"] == "missing HARNS_DATABASE_URL"
    assert "Traceback" not in result.stderr


def test_storage_cli_sanitizes_database_failures(
    run_cli: RunCli,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("HARNS_DATABASE_URL", "private-secret-invalid-connection")
    result = run_cli("storage-init")
    assert result.returncode == 2
    assert "private-secret" not in result.stdout + result.stderr
    assert json.loads(result.stdout)["error"] == "storage_operation_failed"


def test_research_help_does_not_require_database(run_cli: RunCli) -> None:
    result = run_cli("catch-up", "--help")
    assert result.returncode == 0
    assert "--descriptive" in result.stdout


def test_calendar_command_is_offline_and_database_independent(
    run_cli: RunCli,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("HARNS_DATABASE_URL", "unusable-private-connection")
    result = run_cli("calendar", "--start", "2024-04-08", "--end", "2024-04-16")
    assert result.returncode == 0
    document = json.loads(result.stdout)
    assert document["sessions"] == ["2024-04-08", "2024-04-09", "2024-04-15"]
    assert document["half_days"] == ["2024-04-09"]
    assert document["scope"] == "scheduled_sessions_only"


def test_calendar_command_rejects_unsupported_coverage(run_cli: RunCli) -> None:
    result = run_cli("calendar", "--start", "2027-01-01", "--end", "2027-01-10")
    assert result.returncode == 2
    assert "calendar coverage" in result.stderr


def test_quarantine_help_describes_explicit_transform_without_database(run_cli: RunCli) -> None:
    result = run_cli("quarantine", "--help")
    assert result.returncode == 0
    assert "snapshot_id" in result.stdout
    assert "--attempt-id" in result.stdout


def test_weekday_help_and_required_cost_are_database_independent(run_cli: RunCli) -> None:
    result = run_cli("weekday", "--help")
    assert result.returncode == 0
    assert "--split" in result.stdout and "--per-side-cost-bps" in result.stdout
    result = run_cli(
        "weekday",
        "--snapshot",
        "00000000-0000-0000-0000-000000000001",
        "--start",
        "2024-01-01",
        "--split",
        "2026-01-01",
        "--as-of",
        "2026-09-10",
        "--artifacts",
        "unused",
    )
    assert result.returncode == 2
    assert "--per-side-cost-bps" in result.stderr


def test_reversal_help_is_offline_and_describes_pinned_inputs(run_cli: RunCli) -> None:
    result = run_cli("reversal", "--help")
    assert result.returncode == 0
    assert "--snapshot" in result.stdout and "--high-volume-ratio" in result.stdout
    assert "--horizons" in result.stdout and "--min-sample" in result.stdout


def test_local_kap_import_is_offline_and_preserves_source(
    run_cli: RunCli, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from harns.application.snapshots import ArtifactRef
    from harns.storage.artifacts import LocalArtifacts
    from tests.test_kap import document

    monkeypatch.setenv("HARNS_DATABASE_URL", "unusable-private-connection")
    source = tmp_path / "synthetic.html"
    source.write_bytes(document())
    target = tmp_path / "artifacts"
    result = run_cli(
        "import-kap", "--input", str(source), "--disclosure-id", "123", "--artifacts", str(target)
    )
    assert result.returncode == 0, result.stderr
    manifest = json.loads(result.stdout)
    assert manifest["status"] == "evidence_only" and manifest["tables"] == 1
    assert LocalArtifacts(target).read(ArtifactRef(**manifest["capture"])) == document()
    assert "SHOULD_NOT_APPEAR" not in result.stdout + result.stderr
    failed = run_cli(
        "import-kap",
        "--input",
        str(tmp_path / "not-present-private-source.html"),
        "--disclosure-id",
        "123",
        "--artifacts",
        str(target),
    )
    assert failed.returncode == 2
    assert "private-source" not in failed.stdout + failed.stderr
    assert "Traceback" not in failed.stderr


def test_reversal_storage_failure_is_sanitized(
    run_cli: RunCli, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HARNS_DATABASE_URL", "private-secret-invalid-connection")
    result = run_cli(
        "reversal",
        "--snapshot",
        "00000000-0000-0000-0000-000000000001",
        "--start",
        "2024-01-01",
        "--as-of",
        "2026-09-10",
        "--artifacts",
        "artifacts",
    )
    assert result.returncode == 2
    assert "private-secret" not in result.stdout + result.stderr
    assert json.loads(result.stdout)["error"] == "storage_operation_failed"


def test_weekday_database_failure_is_sanitized(
    run_cli: RunCli, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HARNS_DATABASE_URL", "private-secret-invalid-connection")
    result = run_cli(
        "weekday",
        "--snapshot",
        "00000000-0000-0000-0000-000000000001",
        "--start",
        "2024-01-01",
        "--split",
        "2026-01-01",
        "--as-of",
        "2026-09-10",
        "--per-side-cost-bps",
        "10",
        "--artifacts",
        "artifacts",
    )
    assert result.returncode == 2
    assert "private-secret" not in result.stdout + result.stderr
    assert json.loads(result.stdout)["error"] == "storage_operation_failed"
