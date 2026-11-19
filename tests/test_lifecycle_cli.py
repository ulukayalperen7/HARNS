"""Lifecycle inspection is read-only and never exposes storage credentials."""

import json
from pathlib import Path
from uuid import uuid4

import pytest

from harns.interfaces.cli import main
from tests.test_lifecycle import command, setup


def test_history_cli_reads_verified_events_without_advancing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    import harns.interfaces.lifecycle as composition

    service, repo, store, run = setup(tmp_path)
    event = service.advance(run.run_id, command(run, store, "QUESTION_VALIDATED"))
    monkeypatch.setenv("HARNS_DATABASE_URL", "never-print-this-credential")
    monkeypatch.setattr(composition, "PostgresLifecycleStore", lambda _: repo)
    before = (dict(repo.runs), dict(repo.events))
    assert main(["harness-history", "--run-id", str(run.run_id), "--artifacts", str(tmp_path)]) == 0
    output = capsys.readouterr().out
    report = json.loads(output)
    assert report["run"] == event.after.to_dict()
    assert report["events"] == [event.to_dict()]
    assert (
        report["verification_scope"] == "lifecycle_order_and_artifact_integrity_not_financial_truth"
    )
    assert "never-print-this-credential" not in output
    assert (repo.runs, repo.events) == before


def test_history_failure_is_sanitized(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    import harns.interfaces.lifecycle as composition

    _, repo, _, _ = setup(tmp_path)
    monkeypatch.setenv("HARNS_DATABASE_URL", "never-print-this-credential")
    monkeypatch.setattr(composition, "PostgresLifecycleStore", lambda _: repo)
    assert main(["harness-history", "--run-id", str(uuid4()), "--artifacts", str(tmp_path)]) == 2
    output = capsys.readouterr().out
    assert json.loads(output)["error"] == "storage_operation_failed"
    assert "never-print-this-credential" not in output


def test_read_only_history_does_not_create_a_missing_artifact_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("HARNS_DATABASE_URL", "never-print-this-credential")
    absent = tmp_path / "missing-artifacts"
    assert main(["harness-history", "--run-id", str(uuid4()), "--artifacts", str(absent)]) == 2
    assert not absent.exists()
    output = capsys.readouterr().out
    assert json.loads(output)["error"] == "storage_operation_failed"
    assert "never-print-this-credential" not in output
