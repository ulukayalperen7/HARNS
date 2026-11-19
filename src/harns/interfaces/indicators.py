"""Bounded stored technical indicator summaries."""

import argparse
import json
from uuid import uuid4

from harns.application.indicator_research import IndicatorResearchConfig, run_indicator_study
from harns.application.research import ResearchRepository, replay_run
from harns.application.snapshots import ArtifactStore
from harns.data.bist_calendar import bist_calendar


def run_indicators(
    arguments: argparse.Namespace, artifacts: ArtifactStore, repository: ResearchRepository
) -> int:
    run = run_indicator_study(
        arguments.attempt_id or uuid4(),
        arguments.snapshot,
        IndicatorResearchConfig(arguments.start, arguments.as_of),
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=arguments.descriptive,
    )
    report = replay_run(run.run_id, artifacts, repository)
    measurements = report["measurements"]
    summary = None
    if isinstance(measurements, dict):
        indicators, trend = measurements["indicator_points"], measurements["trend_points"]
        summary = {
            "point_count": measurements["point_count"],
            "latest_indicators": indicators[-1] if indicators else None,
            "latest_trend": trend[-1] if trend else None,
        }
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
