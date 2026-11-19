"""Bounded retained index-comparison command composition."""

import json
from argparse import Namespace
from dataclasses import replace
from datetime import date
from pathlib import Path
from uuid import uuid4

import pytest

from harns.interfaces.cli import main
from harns.interfaces.index import run_comparison
from harns.storage.prices import decode_prices, encode_prices
from tests.test_index_research import fixture


def test_index_cli_requires_database_configuration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("HARNS_DATABASE_URL", raising=False)
    assert (
        main(
            [
                "index-comparison",
                "--source-run",
                str(uuid4()),
                "--index-snapshot",
                str(uuid4()),
                "--artifacts",
                str(tmp_path),
            ]
        )
        == 2
    )
    assert json.loads(capsys.readouterr().out) == {"error": "missing HARNS_DATABASE_URL"}


@pytest.mark.parametrize("descriptive", [False, True])
def test_index_cli_keeps_full_path_in_retained_report(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], descriptive: bool
) -> None:
    artifacts, repository, source, index = fixture(tmp_path, descriptive=descriptive)
    args = Namespace(
        attempt_id=uuid4(),
        source_run=source.run_id,
        index_snapshot=index.snapshot_id,
        descriptive=descriptive,
    )
    assert run_comparison(args, artifacts, repository) == (0 if descriptive else 1)
    output = json.loads(capsys.readouterr().out)
    assert output["source_run"]["run_id"] == str(source.run_id)
    assert output["index_snapshot"]["symbol"] == "AUTHORED_INDEX"
    if descriptive:
        full = output["periods"]["full"]
        assert full["index"]["endpoint_return"] == "0.1"
        assert full["strategy_minus_index_return"] == "-0.83"
        assert full["index"]["missing_session_count"] == 0
        assert "path" not in full["index"] and "scheduled_sessions" not in full["index"]
    else:
        assert all(period["index"] is None for period in output["periods"].values())


def test_index_cli_exposes_incomplete_path_without_losing_endpoints(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    artifacts, repository, source, index = fixture(tmp_path)
    assert index.prices is not None
    bars = tuple(
        bar
        for bar in decode_prices(artifacts.read(index.prices))
        if bar.session_date != date(2026, 1, 8)
    )
    index = replace(index, prices=artifacts.put(encode_prices(bars)), row_count=len(bars))
    repository.records[index.snapshot_id] = index
    args = Namespace(
        attempt_id=uuid4(),
        source_run=source.run_id,
        index_snapshot=index.snapshot_id,
        descriptive=True,
    )
    assert run_comparison(args, artifacts, repository) == 0
    full = json.loads(capsys.readouterr().out)["periods"]["full"]["index"]
    assert full["endpoint_return"] == "0.1"
    assert full["max_drawdown"] is None and full["path_reason"] == "missing_sessions"
    assert full["missing_session_count"] == 1
