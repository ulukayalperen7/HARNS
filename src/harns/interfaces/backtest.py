"""Bounded summaries of stored SMA strategy evaluation."""

import argparse
import json
from uuid import uuid4

from harns.application.backtest_research import SmaBacktestConfig, run_sma_backtest
from harns.application.research import ResearchRepository, replay_run
from harns.application.snapshots import ArtifactStore
from harns.data.bist_calendar import bist_calendar
from harns.domain.strategies import DailyBacktestConfig


def run_backtest(
    arguments: argparse.Namespace, artifacts: ArtifactStore, repository: ResearchRepository
) -> int:
    execution = DailyBacktestConfig(
        arguments.start,
        arguments.as_of,
        arguments.initial_cash,
        arguments.commission_bps,
        arguments.slippage_bps,
        arguments.stop_loss_fraction,
    )
    config = SmaBacktestConfig(execution, arguments.split, arguments.fast, arguments.slow)
    run = run_sma_backtest(
        arguments.attempt_id or uuid4(),
        arguments.snapshot,
        config,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=arguments.descriptive,
    )
    report = replay_run(run.run_id, artifacts, repository)
    periods = report["periods"]
    assert isinstance(periods, dict)
    summary = {}
    fields = (
        "status",
        "cash",
        "final_quantity",
        "final_equity",
        "total_return",
        "max_drawdown",
        "realized_pnl",
        "unrealized_pnl",
        "closed_trade_count",
        "win_rate",
    )
    for label, period in periods.items():
        summary[label] = {
            "start": period["start"],
            "as_of": period["as_of"],
            "blocked_reasons": period["blocked_reasons"],
            "benchmark_return_difference": period["benchmark_return_difference"],
            **{
                name: {key: period[name][key] for key in fields}
                if period[name] is not None
                else None
                for name in ("strategy", "benchmark")
            },
        }
    print(
        json.dumps(
            {
                "run": run.to_dict(),
                "analytical_state": report["analytical_state"],
                "parameters": report["parameters"],
                "capital_currency": report["capital_currency"],
                "periods": summary,
                "warnings": report["warnings"],
            }
        )
    )
    return 1 if report["analytical_state"] == "ANALYSIS_UNSAFE" else 0
