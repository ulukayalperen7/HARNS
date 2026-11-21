"""Verify the exact project-selected course sources and reproduce their admission outcomes."""

import argparse
import json
import shutil
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from harns.application.context_readiness import inspect_context_readiness
from harns.application.context_selection import (
    COURSE_CONTEXT_USES,
    ContextSelectionConfig,
    build_context_selection,
    load_context_selection,
)
from harns.storage.artifacts import LocalArtifacts


def verify(index: bytes, directory: Path) -> dict:
    artifacts = LocalArtifacts(directory, create=False)
    config = ContextSelectionConfig(
        datetime.fromisoformat("2026-09-10T18:10:00+03:00"), ("committee",), 20, 65536
    )
    results = {}
    for name, observed in (("strict", False), ("observed", True)):
        saved = build_context_selection(index, config, artifacts, descriptive_observed=observed)
        report = load_context_selection(saved.report, artifacts)
        if (
            report["strategy_e_eligible"]
            or report["point_in_time_eligible"]
            or report["committed_evidence"]
        ):
            raise ValueError("Context admission exceeds the course scope")
        if len(report["selected"]) != int(observed):
            raise ValueError("Unexpected number of selected excerpts")
        readiness = inspect_context_readiness(saved.report, artifacts)
        uses = {
            source["manifest_ref"]["digest"]: source["project_use"]
            for source in readiness["sources"]
        }
        if uses != COURSE_CONTEXT_USES:
            raise ValueError("Expected both project-selected source manifests")
        if (
            observed
            and uses[report["selected"][0]["manifest_ref"]["digest"]] != "descriptive_statement"
        ):
            raise ValueError("Only the written statement is eligible for observed text")
        results[name] = {
            "report": saved.report.digest,
            "selected": saved.selected_count,
            "strategy_e_eligible": report["strategy_e_eligible"],
        }
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=Path)
    parser.add_argument("artifacts", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as temporary:
        copied = Path(temporary) / "artifacts"
        shutil.copytree(args.artifacts, copied)
        print(json.dumps(verify(args.index.read_bytes(), copied), indent=2))
