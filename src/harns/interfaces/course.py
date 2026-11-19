"""Offline publication and exact peer lookup for the declared course selection."""

import argparse
import json
from dataclasses import asdict

from harns.application.course_cohort import publish_course_cohort
from harns.domain.course_cohort import course_cohort
from harns.storage.artifacts import LocalArtifacts


def run_course(arguments: argparse.Namespace) -> int:
    try:
        cohort = course_cohort(arguments.start, arguments.as_of, arguments.frozen_at)
        lookup = None
        if arguments.symbol is not None:
            lookup = {
                "symbol": arguments.symbol,
                "sector_label": cohort.sector_label(arguments.symbol),
                "peer_codes": cohort.peer_codes(arguments.symbol),
            }
        ref = publish_course_cohort(cohort, LocalArtifacts(arguments.artifacts))
        print(
            json.dumps(
                {
                    "publication": asdict(ref),
                    "member_count": len(cohort.members),
                    "source_reference": cohort.source_reference,
                    "selection_semantics": cohort.selection_semantics,
                    "point_in_time_eligible": False,
                    "lookup": lookup,
                }
            )
        )
        return 0
    except (ValueError, OSError) as error:
        print(json.dumps({"error": "course_cohort_failed", "category": type(error).__name__}))
        return 2
