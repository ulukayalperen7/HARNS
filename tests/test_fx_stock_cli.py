"""Bounded FX relationship command composition and sanitized configuration errors."""

import json
from argparse import Namespace
from dataclasses import asdict
from pathlib import Path
from uuid import uuid4

import pytest

from harns.interfaces.cli import main
from harns.interfaces.fx_stock import run_relationship
from tests.test_fx_stock_research import inputs


def arguments(path: Path) -> list[str]:
    return [
        "fx-stock-relationship",
        "--snapshot",
        str(uuid4()),
        "--macro-report",
        str(path),
        "--start",
        "2024-01-01",
        "--as-of",
        "2026-09-10T23:59:59+03:00",
        "--artifacts",
        str(path.parent / "artifacts"),
    ]


def test_fx_stock_cli_requires_database_configuration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("HARNS_DATABASE_URL", raising=False)
    assert main(arguments(tmp_path / "ref.json")) == 2
    assert json.loads(capsys.readouterr().out) == {"error": "missing HARNS_DATABASE_URL"}


def test_fx_stock_cli_rejects_malformed_ref_before_database_access(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("HARNS_DATABASE_URL", "private-secret-invalid-connection")
    path = tmp_path / "private-source-ref.json"
    path.write_text('{"key":"a","key":"b","digest":"a","size":1}')
    assert main(arguments(path)) == 2
    output = capsys.readouterr().out
    assert json.loads(output) == {"error": "storage_operation_failed", "category": "ValueError"}
    assert "private" not in output


@pytest.mark.parametrize("descriptive", [False, True])
def test_fx_stock_cli_keeps_full_pairs_in_retained_report(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], descriptive: bool
) -> None:
    store, repo, snapshot, macro, config = inputs(tmp_path / "artifacts", descriptive=descriptive)
    path = tmp_path / "macro-ref.json"
    path.write_text(json.dumps(asdict(macro)))
    arguments = Namespace(
        macro_report=path,
        start=config.start,
        as_of=config.as_of,
        currency=config.currency,
        minimum_pairs=config.minimum_pairs,
        assumed_full_close_time=config.assumed_full_close_time,
        assumed_half_close_time=config.assumed_half_close_time,
        attempt_id=uuid4(),
        snapshot=snapshot.snapshot_id,
        descriptive=descriptive,
    )
    assert run_relationship(arguments, store, repo) == (0 if descriptive else 1)
    output = json.loads(capsys.readouterr().out)
    assert output["run"]["snapshot_ids"] == [str(snapshot.snapshot_id)]
    if descriptive:
        assert output["summary"]["pair_count"] == 3
        assert output["summary"]["excluded_count"] == 0
        assert "pairs" not in output["summary"] and "exclusions" not in output["summary"]
    else:
        assert output["summary"] is None
