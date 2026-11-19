"""Bounded metrics from retained strategy/index comparison reports."""

import argparse
import json
from uuid import uuid4

from harns.application.index_research import run_index_comparison
from harns.application.research import ResearchRepository, replay_run
from harns.application.snapshots import ArtifactStore
from harns.data.bist_calendar import bist_calendar


def run_comparison(
    arguments: argparse.Namespace, artifacts: ArtifactStore, repository: ResearchRepository
) -> int:
    run = run_index_comparison(
        arguments.attempt_id or uuid4(),
        arguments.source_run,
        arguments.index_snapshot,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=arguments.descriptive,
    )
    report = replay_run(run.run_id, artifacts, repository)
    periods = report["periods"]
    assert isinstance(periods, dict)
    summary = {}
    for label, period in periods.items():
        index = period["index"]
        metrics = None
        if isinstance(index, dict):
            metrics = {
                key: index[key]
                for key in ("endpoint_return", "endpoint_reason", "max_drawdown", "path_reason")
            }
            metrics["missing_session_count"] = len(index["missing_sessions"])
        summary[label] = {
            "start": period["start"],
            "as_of": period["as_of"],
            "index": metrics,
            "strategy_total_return": period["strategy_total_return"],
            "strategy_minus_index_return": period["strategy_minus_index_return"],
            "blocked_reasons": period["blocked_reasons"],
        }
    print(
        json.dumps(
            {
                "run": run.to_dict(),
                "source_run": report["source_run"],
                "index_snapshot": report["index_snapshot"],
                "analytical_state": report["analytical_state"],
                "cost_policy": report["cost_policy"],
                "periods": summary,
                "warnings": report["warnings"],
            }
        )
    )
    return 1 if report["analytical_state"] == "ANALYSIS_UNSAFE" else 0
