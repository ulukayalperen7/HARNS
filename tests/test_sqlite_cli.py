"""Local CLI storage chooses the workspace and its associated artifacts."""

import json
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from harns.interfaces.cli import main
from harns.storage.sqlite_lifecycle import SQLiteLifecycleStore
from harns.storage.sqlite_research import SQLiteResearchStore
from tests.test_weekday_research import inputs


@pytest.mark.parametrize("descriptive", [False, True])
def test_sqlite_weekday_cli_analyzes_and_reopens(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    descriptive: bool,
) -> None:
    from harns.interfaces import research

    monkeypatch.setattr(research, "default_workspace", lambda: tmp_path)
    _, _, snapshot, config = inputs(tmp_path / "artifacts")
    path = tmp_path / "harns.sqlite"
    repository = SQLiteResearchStore(path)
    repository.migrate()
    repository.publish(snapshot)
    attempt = uuid4()
    args = [
        "analyze-weekday",
        "--snapshot",
        str(snapshot.snapshot_id),
        "--start",
        str(config.start),
        "--split",
        str(config.split),
        "--as-of",
        str(config.as_of),
        "--per-side-cost-bps",
        str(config.per_side_cost_bps),
        "--attempt-id",
        str(attempt),
    ]
    if descriptive:
        args.append("--descriptive")
    assert main(args + ["--output", str(tmp_path / "report.html")]) == (0 if descriptive else 1)
    view = json.loads(capsys.readouterr().out)
    assert view["analytical_state"] == ("INVESTIGATE" if descriptive else "ANALYSIS_UNSAFE")
    assert "<!DOCTYPE html>" in (tmp_path / "report.html").read_text()
    assert main(args) == (0 if descriptive else 1)
    assert json.loads(capsys.readouterr().out) == view
    assert main(
        [
            "--database",
            str(path),
            "inspect-weekday",
            "--run-id",
            view["run"]["run_id"],
        ]
    ) == (0 if descriptive else 1)
    assert json.loads(capsys.readouterr().out) == view
    assert len(SQLiteLifecycleStore(path).history(UUID(view["run"]["run_id"]))[1]) == 11


def test_sqlite_storage_initialization_is_explicit(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "workspace.sqlite"
    assert main(["--database", str(path), "storage-init"]) == 0
    assert json.loads(capsys.readouterr().out)["backend"] == "sqlite"
    assert path.is_file()


def test_default_workspace_only_created_by_initialization(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from harns.interfaces import research

    workspace = tmp_path / "workspace"
    monkeypatch.setattr(research, "default_workspace", lambda: workspace)
    assert main(["harness-history", "--run-id", str(uuid4())]) == 2
    assert json.loads(capsys.readouterr().out)["error"] == "storage_operation_failed"
    assert not workspace.exists()
    assert main(["storage-init"]) == 0
    assert json.loads(capsys.readouterr().out) == {"status": "initialized", "backend": "sqlite"}
    assert (workspace / "harns.sqlite").is_file()


def test_capture_without_initialized_workspace_never_acquires_prices(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from harns.interfaces import research

    workspace = tmp_path / "workspace"
    monkeypatch.setattr(research, "default_workspace", lambda: workspace)
    monkeypatch.setattr(
        research, "acquire_selected_price", lambda *_, **__: pytest.fail("unexpected price capture")
    )
    assert main(["capture", "THYAO.IS", "--start", "2026-01-02", "--end", "2026-01-08"]) == 2
    assert json.loads(capsys.readouterr().out) == {
        "error": "storage_operation_failed",
        "category": "OperationalError",
    }
    assert not workspace.exists()


def test_sqlite_inspection_does_not_create_an_absent_database(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "absent.sqlite"
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    assert (
        main(
            [
                "--database",
                str(path),
                "harness-history",
                "--run-id",
                str(uuid4()),
                "--artifacts",
                str(artifacts),
            ]
        )
        == 2
    )
    assert json.loads(capsys.readouterr().out)["error"] == "storage_operation_failed"
    assert not path.exists()
