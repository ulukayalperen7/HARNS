"""Bounded local Strategy C command composition."""

import json
from argparse import Namespace
from pathlib import Path
from uuid import uuid4

import pytest

from harns.interfaces.cli import main
from harns.interfaces.fundamental import run_fundamental
from tests.test_fundamental_research import fixture


def test_fundamental_command_requires_database(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("HARNS_DATABASE_URL", raising=False)
    assert (
        main(
            [
                "backtest-fundamental",
                "--source-run",
                str(uuid4()),
                "--issuer-ref",
                "issuer",
                "--scope",
                "consolidated",
                "--currency",
                "TRY",
                "--margin-period-basis",
                "annual",
                "--minimum-margin-change",
                ".02",
                "--maximum-leverage-change",
                "0",
                "--max-statement-age-days",
                "180",
                "--artifacts",
                str(tmp_path),
            ]
        )
        == 2
    )
    assert json.loads(capsys.readouterr().out) == {"error": "missing HARNS_DATABASE_URL"}


@pytest.mark.parametrize("descriptive", [True, False])
def test_fundamental_cli_exposes_metrics_without_ledgers_or_raw_measures(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], descriptive: bool
) -> None:
    artifacts, repository, source, config = fixture(tmp_path / "artifacts", descriptive=descriptive)
    manifest = tmp_path / "issuer.json"
    manifest.write_bytes(artifacts.read(config.releases[0].manifest))
    arguments = Namespace(
        attempt_id=uuid4(),
        source_run=source.run_id,
        issuer_ref=config.entry.issuer_ref,
        scope=config.entry.scope,
        currency=config.entry.currency,
        margin_period_basis="annual",
        minimum_margin_change=config.entry.minimum_margin_change,
        maximum_leverage_change=config.entry.maximum_leverage_change,
        max_statement_age_days=180,
        assumed_full_close_time=config.assumed_full_close_time,
        assumed_half_close_time=config.assumed_half_close_time,
        issuer_release=[("annual", "2026-01-02T00:00:00+00:00", str(manifest))],
        descriptive=descriptive,
    )
    assert run_fundamental(arguments, artifacts, repository) == (0 if descriptive else 1)
    output = capsys.readouterr().out
    report = json.loads(output)
    assert report["source_run"]["run_id"] == str(source.run_id)
    assert "entry_decisions" not in output and "filtered_signals" not in output
    assert "measures" not in output and "fills" not in output
    assert (report["periods"]["full"]["strategy"] is not None) == descriptive
