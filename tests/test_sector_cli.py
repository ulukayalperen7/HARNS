"""Bounded command composition for the retained sector-entry strategy."""

import json
from argparse import Namespace
from dataclasses import asdict
from pathlib import Path
from uuid import uuid4

import pytest

from harns.interfaces.cli import main
from harns.interfaces.sector import run_sector
from tests.test_sector_research import fixture


def arguments(root: Path) -> list[str]:
    return [
        "backtest-sector",
        "--source-run",
        str(uuid4()),
        "--cohort-ref",
        str(root / "ref.json"),
        "--target-code",
        "EREGL",
        "--peer",
        f"KRDMD={uuid4()}",
        "--lookback",
        "20",
        "--minimum-lag",
        "0.05",
        "--artifacts",
        str(root / "artifacts"),
    ]


def test_sector_cli_requires_database_configuration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("HARNS_DATABASE_URL", raising=False)
    assert main(arguments(tmp_path)) == 2
    assert json.loads(capsys.readouterr().out) == {"error": "missing HARNS_DATABASE_URL"}


def test_sector_cli_rejects_invalid_cohort_ref_before_database_access(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("HARNS_DATABASE_URL", "private-invalid-connection")
    (tmp_path / "ref.json").write_text('{"key":"a","key":"b","digest":"a","size":1}')
    assert main(arguments(tmp_path)) == 2
    result = capsys.readouterr().out
    assert json.loads(result) == {"error": "storage_operation_failed", "category": "ValueError"}
    assert "private" not in result


@pytest.mark.parametrize("descriptive", [False, True])
def test_sector_cli_bounds_ledgers_and_entry_evidence(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], descriptive: bool
) -> None:
    store, repo, source, peer, config = fixture(tmp_path / "artifacts", descriptive=descriptive)
    path = tmp_path / "ref.json"
    path.write_text(json.dumps(asdict(config.cohort_ref)))
    args = Namespace(
        attempt_id=uuid4(),
        source_run=source.run_id,
        cohort_ref=path,
        target_code=config.target_code,
        peer=[f"KRDMD={peer.snapshot_id}"],
        lookback=config.entry.lookback,
        minimum_lag=config.entry.minimum_lag,
        descriptive=descriptive,
    )
    assert run_sector(args, store, repo) == (0 if descriptive else 1)
    output = json.loads(capsys.readouterr().out)
    assert output["source_run"]["run_id"] == str(source.run_id)
    full = output["periods"]["full"]
    if descriptive:
        assert full["entry_counts"] == {"technical": 2, "pass": 2, "fail": 0, "unknown": 0}
        assert full["strategy"]["final_equity"] == "270"
        assert "fills" not in full["strategy"] and "equity" not in full["strategy"]
        assert "entry_decisions" not in full and "filtered_signals" not in full
        assert full["technical_baseline"]["ledger_reference"]["run_id"] == str(source.run_id)
    else:
        assert full["strategy"] is None
