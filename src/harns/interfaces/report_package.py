"""Stored-view package publication/export summaries without printing financial contents."""

import argparse
import json
from uuid import uuid4

from harns.application.report_package import (
    MAX_INDEX_BYTES,
    build_report_package,
    export_report_package,
)
from harns.application.research import ResearchRepository
from harns.application.snapshots import ArtifactStore
from harns.application.verification import read_json


def run_package(
    arguments: argparse.Namespace, artifacts: ArtifactStore, repository: ResearchRepository
) -> int:
    with arguments.index.open("rb") as source:
        index = source.read(MAX_INDEX_BYTES + 1)
    run = build_report_package(arguments.attempt_id or uuid4(), index, artifacts, repository)
    if arguments.output_dir is not None:
        export_report_package(run.run_id, artifacts, repository, arguments.output_dir)
    report = read_json(artifacts.read(run.report))
    assert isinstance(report, dict)
    print(
        json.dumps(
            {
                "run": run.to_dict(),
                "all_required_scenarios_present": report["all_required_scenarios_present"],
                "missing_scenarios": report["missing_scenarios"],
                "coverage": report["coverage"],
                "course_complete": False,
                "point_in_time_eligible": False,
                "exported": arguments.output_dir is not None,
                "verification_scope": report["verification_scope"],
            }
        )
    )
    return 0
