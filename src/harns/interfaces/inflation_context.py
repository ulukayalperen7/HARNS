"""Bounded local CPI context composition, without historical release inference."""

import argparse
import json
from dataclasses import asdict

from harns.application.inflation_context import (
    MAX_INDEX_BYTES,
    InflationContextConfig,
    build_inflation_context,
)
from harns.storage.artifacts import LocalArtifacts


def run_context(arguments: argparse.Namespace) -> int:
    try:
        with arguments.index.open("rb") as source:
            index = source.read(MAX_INDEX_BYTES + 1)
        artifacts = LocalArtifacts(arguments.artifacts)
        publication = build_inflation_context(
            index,
            InflationContextConfig(arguments.start_month, arguments.as_of, arguments.max_age_days),
            artifacts,
            descriptive=arguments.descriptive,
        )
        report = json.loads(artifacts.read(publication.report))
        print(
            json.dumps(
                {
                    "publication": asdict(publication),
                    "active": report["active"],
                    "latest_observation_age_days": report["latest_observation_age_days"],
                    "analytical_state": report["analytical_state"],
                    "blocked_reasons": report["blocked_reasons"],
                    "warnings": report["warnings"],
                }
            )
        )
        return 1 if report["analytical_state"] == "ANALYSIS_UNSAFE" else 0
    except (ValueError, OSError) as error:
        print(json.dumps({"error": "inflation_context_failed", "category": type(error).__name__}))
        return 2
