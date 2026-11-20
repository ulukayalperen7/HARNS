"""The local product commands work without a PostgreSQL service or credentials."""

import json
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from harns.interfaces.cli import main
from harns.storage.sqlite_lifecycle import SQLiteLifecycleStore
from harns.storage.sqlite_research import SQLiteResearchStore
from tests.test_weekday_research import inputs


@pytest.mark.parametrize("descriptive", [False, True])
def test_sqlite_weekday_cli_analyzes_and_reopens_without_postgres(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    descriptive: bool,
) -> None:
    store, memory, snapshot, config = inputs(tmp_path / "artifacts")
    path = tmp_path / "harns.sqlite"
    repository = SQLiteResearchStore(path)
    repository.migrate()
    repository.publish(snapshot)
    monkeypatch.setenv("HARNS_DATABASE_URL", "must-not-connect-to-this-secret")
    attempt = uuid4()
    args = [
        "--database",
        str(path),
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
        "--artifacts",
        str(tmp_path / "artifacts"),
    ]
    if descriptive:
        args.append("--descriptive")
    assert main(args + ["--output", str(tmp_path / "report.html")]) == (0 if descriptive else 1)
    output = capsys.readouterr().out
    assert "must-not-connect" not in output
    view = json.loads(output)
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
            "--artifacts",
            str(tmp_path / "artifacts"),
        ]
    ) == (0 if descriptive else 1)
    assert json.loads(capsys.readouterr().out) == view
    assert len(SQLiteLifecycleStore(path).history(UUID(view["run"]["run_id"]))[1]) == 11


def test_sqlite_storage_initialization_is_explicit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("HARNS_DATABASE_URL", raising=False)
    path = tmp_path / "workspace.sqlite"
    assert main(["--database", str(path), "storage-init"]) == 0
    assert json.loads(capsys.readouterr().out)["backend"] == "sqlite"
    assert path.is_file()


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
