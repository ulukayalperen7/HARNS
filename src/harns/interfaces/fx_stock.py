"""Bounded stored FX/stock research composition without financial UI logic."""

import argparse
import json
from uuid import uuid4

from harns.application.fx_stock_research import FxStockResearchConfig, run_fx_stock_relationship
from harns.application.research import ResearchRepository, replay_run
from harns.application.snapshots import ArtifactStore
from harns.application.verification import artifact_ref, read_json
from harns.data.bist_calendar import bist_calendar


def run_relationship(
    arguments: argparse.Namespace, artifacts: ArtifactStore, repository: ResearchRepository
) -> int:
    with arguments.macro_report.open("rb") as source:
        payload = source.read(4097)
    if len(payload) > 4096:
        raise ValueError("macro report reference size limit")
    ref = artifact_ref(read_json(payload))
    config = FxStockResearchConfig(
        arguments.start,
        arguments.as_of,
        arguments.currency,
        arguments.minimum_pairs,
        arguments.assumed_full_close_time,
        arguments.assumed_half_close_time,
    )
    run = run_fx_stock_relationship(
        arguments.attempt_id or uuid4(),
        arguments.snapshot,
        ref,
        config,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=arguments.descriptive,
    )
    report = replay_run(run.run_id, artifacts, repository)
    measurements = report["measurements"]
    summary = None
    if isinstance(measurements, dict):
        summary = {
            key: measurements[key]
            for key in (
                "pair_count",
                "mean_stock_return",
                "mean_fx_return",
                "correlation",
                "reason",
                "quadrant_counts",
            )
        }
        summary["excluded_count"] = len(measurements["exclusions"])
    print(
        json.dumps(
            {
                "run": run.to_dict(),
                "analytical_state": report["analytical_state"],
                "blocked_reasons": report["blocked_reasons"],
                "summary": summary,
                "warnings": report["warnings"],
            }
        )
    )
    return 1 if report["analytical_state"] == "ANALYSIS_UNSAFE" else 0
