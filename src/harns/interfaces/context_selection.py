"""Bounded observed-context selection summaries, separate from source claim text."""

import argparse
import json
from dataclasses import asdict

from harns.application.context_selection import (
    MAX_INDEX_BYTES,
    ContextSelectionConfig,
    build_context_selection,
)
from harns.storage.artifacts import LocalArtifacts


def run_selection(arguments: argparse.Namespace) -> int:
    try:
        with arguments.index.open("rb") as source:
            payload = source.read(MAX_INDEX_BYTES + 1)
        store = LocalArtifacts(arguments.artifacts)
        result = build_context_selection(
            payload,
            ContextSelectionConfig(
                arguments.as_of,
                tuple(arguments.term),
                arguments.max_items,
                arguments.max_text_bytes,
            ),
            store,
            descriptive_observed=arguments.descriptive_observed,
        )
        report = json.loads(store.read(result.report))
        print(
            json.dumps(
                {
                    "publication": asdict(result),
                    "analytical_state": report["analytical_state"],
                    "status": report["status"],
                    "selected_text_bytes": report["selected_text_bytes"],
                    "committed_evidence_count": 0,
                    "strategy_e_eligible": False,
                    "point_in_time_eligible": False,
                    "blocked_reasons": report["blocked_reasons"],
                    "pending_requirements": report["pending_requirements"],
                    "warnings": report["warnings"],
                }
            )
        )
        return 0 if result.selected_count else 1
    except (ValueError, OSError) as error:
        print(json.dumps({"error": "context_selection_failed", "category": type(error).__name__}))
        return 2
