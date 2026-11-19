"""Bounded metrics and entry-coverage summaries for stored Strategy B."""

import argparse
import json
from uuid import UUID, uuid4

from harns.analytics.sector_filter import SectorEntryConfig
from harns.application.research import ResearchRepository, replay_run
from harns.application.sector_research import PeerBinding, SectorBacktestConfig, run_sector_backtest
from harns.application.snapshots import ArtifactStore
from harns.application.verification import artifact_ref, read_json
from harns.data.bist_calendar import bist_calendar


def run_sector(
    arguments: argparse.Namespace, artifacts: ArtifactStore, repository: ResearchRepository
) -> int:
    with arguments.cohort_ref.open("rb") as source:
        payload = source.read(4097)
    if len(payload) > 4096:
        raise ValueError("course reference size limit")
    ref = artifact_ref(read_json(payload))
    peers = []
    for raw in arguments.peer:
        code, separator, identity = raw.partition("=")
        if not separator:
            raise ValueError("peer binding requires CODE=UUID")
        peers.append(PeerBinding(code, UUID(identity)))
    config = SectorBacktestConfig(
        ref,
        arguments.target_code,
        tuple(peers),
        SectorEntryConfig(arguments.lookback, arguments.minimum_lag),
    )
    run = run_sector_backtest(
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
        label: {
            "start": period["start"],
            "as_of": period["as_of"],
            "strategy": {key: period["strategy"][key] for key in fields}
            if period["strategy"] is not None
            else None,
            "technical_baseline": period["technical_baseline"],
            "buy_and_hold": period["buy_and_hold"],
            "sector_minus_technical_return": period["sector_minus_technical_return"],
            "entry_counts": period["entry_counts"],
            "blocked_reasons": period["blocked_reasons"],
        }
        for label, period in periods.items()
    }
    print(
        json.dumps(
            {
                "run": run.to_dict(),
                "source_run": report["source_run"],
                "capital_currency": report["capital_currency"],
                "analytical_state": report["analytical_state"],
                "parameters": report["parameters"],
                "periods": summary,
                "warnings": report["warnings"],
            }
        )
    )
    return 1 if report["analytical_state"] == "ANALYSIS_UNSAFE" else 0
