"""Explicit daily-strategy command configuration and bounded summaries."""

import json
from argparse import Namespace
from pathlib import Path
from uuid import uuid4

import pytest

from harns.interfaces.backtest import run_backtest
from harns.interfaces.cli import main
from tests.test_backtest_research import fixture


def arguments(root: Path) -> list[str]:
    return [
        "backtest-sma",
        "--snapshot",
        str(uuid4()),
        "--start",
        "2024-01-01",
        "--split",
        "2026-01-01",
        "--as-of",
        "2026-09-10",
        "--fast",
        "20",
        "--slow",
        "50",
        "--initial-cash",
        "1000",
        "--commission-bps",
        "10",
        "--slippage-bps",
        "5",
        "--artifacts",
        str(root),
    ]


def test_backtest_cli_requires_database_configuration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("HARNS_DATABASE_URL", raising=False)
    assert main(arguments(tmp_path)) == 2
    assert json.loads(capsys.readouterr().out) == {"error": "missing HARNS_DATABASE_URL"}


@pytest.mark.parametrize("value", ["private_cost_payload", "NaN"])
def test_backtest_cli_invalid_cost_is_sanitized(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], value: str
) -> None:
    args = arguments(tmp_path)
    args[args.index("--commission-bps") + 1] = value
    with pytest.raises(SystemExit) as error:
        main(args)
    assert error.value.code == 2
    captured = capsys.readouterr()
    assert "finite decimal required" in captured.err
    assert "private_cost_payload" not in captured.err and "Traceback" not in captured.err


@pytest.mark.parametrize("descriptive", [False, True])
def test_backtest_cli_retains_ledgers_and_bounds_metrics(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], descriptive: bool
) -> None:
    store, repo, snapshot, config = fixture(tmp_path)
    execution = config.execution
    args = Namespace(
        attempt_id=uuid4(),
        snapshot=snapshot.snapshot_id,
        start=execution.start,
        as_of=execution.as_of,
        split=config.split_on,
        fast=config.fast_period,
        slow=config.slow_period,
        initial_cash=execution.initial_cash,
        commission_bps=execution.commission_bps,
        slippage_bps=execution.slippage_bps,
        stop_loss_fraction=execution.stop_loss_fraction,
        descriptive=descriptive,
    )
    assert run_backtest(args, store, repo) == (0 if descriptive else 1)
    output = json.loads(capsys.readouterr().out)
    assert output["capital_currency"] == "TRY"
    assert set(output["periods"]) == {"full", "research", "out_of_sample"}
    if descriptive:
        result = output["periods"]["full"]["strategy"]
        assert result["final_equity"] == "270" and result["closed_trade_count"] == 2
        assert "equity" not in result and "fills" not in result and "trades" not in result
        assert output["periods"]["full"]["benchmark_return_difference"] == "-0.564"
    else:
        assert all(period["strategy"] is None for period in output["periods"].values())
