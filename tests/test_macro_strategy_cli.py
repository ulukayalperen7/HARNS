"""Bounded stored Strategy D command output and local index validation."""

import json
from argparse import Namespace
from dataclasses import asdict
from pathlib import Path
from uuid import uuid4

import pytest

from harns.interfaces.cli import main
from harns.interfaces.macro_strategy import run_macro
from tests.test_macro_research import fixture


def args(root: Path) -> list[str]:
    return [
        "backtest-macro",
        "--source-run",
        str(uuid4()),
        "--bundle-index",
        str(root / "bundles.json"),
        "--max-fx-spread-fraction",
        ".10",
        "--max-cbrt-percent",
        "20",
        "--max-fed-upper-percent",
        "5",
        "--max-cpi-yoy-percent",
        "20",
        "--artifacts",
        str(root / "artifacts"),
    ]


def test_macro_strategy_cli_requires_database(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("HARNS_DATABASE_URL", raising=False)
    assert main(args(tmp_path)) == 2
    assert json.loads(capsys.readouterr().out) == {"error": "missing HARNS_DATABASE_URL"}


def test_macro_strategy_cli_sanitizes_invalid_index(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("HARNS_DATABASE_URL", "private-invalid-connection")
    (tmp_path / "bundles.json").write_text('{"private":"value","private":"again"}')
    assert main(args(tmp_path)) == 2
    assert json.loads(capsys.readouterr().out) == {
        "error": "storage_operation_failed",
        "category": "ValueError",
    }


@pytest.mark.parametrize("descriptive", [False, True])
def test_macro_strategy_cli_returns_metrics_not_ledgers(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], descriptive: bool
) -> None:
    store, repo, source, config = fixture(tmp_path / "artifacts", descriptive=descriptive)
    path = tmp_path / "bundles.json"
    path.write_text(
        json.dumps(
            {
                "schema_version": "1",
                "bundles": [
                    {
                        "session_date": item.session_date.isoformat(),
                        "bundle_ref": asdict(item.bundle_ref),
                    }
                    for item in config.bundles
                ],
            }
        )
    )
    arguments = Namespace(
        attempt_id=uuid4(),
        source_run=source.run_id,
        bundle_index=path,
        max_fx_spread_fraction=config.entry.max_fx_spread_fraction,
        max_cbrt_percent=config.entry.max_cbrt_percent,
        max_fed_upper_percent=config.entry.max_fed_upper_percent,
        max_cpi_yoy_percent=config.entry.max_cpi_yoy_percent,
        descriptive=descriptive,
    )
    assert run_macro(arguments, store, repo) == (0 if descriptive else 1)
    raw = capsys.readouterr().out
    output = json.loads(raw)
    assert "fills" not in raw and "entry_decisions" not in raw and "filtered_signals" not in raw
    assert output["source_run"]["run_id"] == str(source.run_id)
    assert (output["periods"]["full"]["strategy"] is not None) == descriptive
