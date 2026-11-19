"""Bounded local file composition and metrics for stored Strategy C."""

import argparse
import json
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from harns.analytics.fundamental_filter import FundamentalEntryConfig
from harns.application.fundamental_research import (
    FundamentalBacktestConfig,
    IssuerReleaseBinding,
    run_fundamental_backtest,
)
from harns.application.research import ResearchRepository, replay_run
from harns.application.snapshots import ArtifactStore
from harns.application.verification import retain_verified
from harns.data.bist_calendar import bist_calendar


def run_fundamental(
    arguments: argparse.Namespace, artifacts: ArtifactStore, repository: ResearchRepository
) -> int:
    bindings = []
    for identity, availability, path in arguments.issuer_release:
        with Path(path).open("rb") as source:
            payload = source.read(65537)
        if len(payload) > 65536:
            raise ValueError("issuer import manifest size limit")
        bindings.append(
            IssuerReleaseBinding(
                identity,
                retain_verified(payload, artifacts),
                None if availability == "unknown" else datetime.fromisoformat(availability),
            )
        )
    config = FundamentalBacktestConfig(
        FundamentalEntryConfig(
            arguments.issuer_ref,
            arguments.scope,
            arguments.currency,
            arguments.margin_period_basis,
            arguments.minimum_margin_change,
            arguments.maximum_leverage_change,
            arguments.max_statement_age_days,
        ),
        tuple(bindings),
        arguments.assumed_full_close_time,
        arguments.assumed_half_close_time,
    )
    run = run_fundamental_backtest(
        arguments.attempt_id or uuid4(),
        arguments.source_run,
        config,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=arguments.descriptive,
    )
    report = replay_run(run.run_id, artifacts, repository)
    periods = report["periods"]
    assert isinstance(periods, dict)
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
    summary = {
        name: {
            "start": period["start"],
            "as_of": period["as_of"],
            "entry_counts": period["entry_counts"],
            "strategy": {key: period["strategy"][key] for key in fields}
            if period["strategy"]
            else None,
            "sector_baseline": period["sector_baseline"],
            "technical_baseline": period["technical_baseline"],
            "buy_and_hold": period["buy_and_hold"],
            "fundamental_minus_sector_return": period["fundamental_minus_sector_return"],
            "blocked_reasons": period["blocked_reasons"],
        }
        for name, period in periods.items()
    }
    print(
        json.dumps(
            {
                "run": run.to_dict(),
                "source_run": report["source_run"],
                "capital_currency": report["capital_currency"],
                "analytical_state": report["analytical_state"],
                "config_artifact": report["config_artifact"],
                "periods": summary,
                "warnings": report["warnings"],
            }
        )
    )
    return 1 if report["analytical_state"] == "ANALYSIS_UNSAFE" else 0
