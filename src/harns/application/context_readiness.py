"""Read-only source coverage diagnostics, separate from evidence admission."""

from dataclasses import asdict
from typing import Any

from harns.application.context_selection import load_context_selection
from harns.application.snapshots import ArtifactRef, ArtifactStore
from harns.application.verification import RetainedArtifacts

# Each manifest digest binds the official item URL, capture, import clock and report.
COURSE_CONTEXT_USES = {
    "aea3b83a34033381fd0208f86d979d429a26dc5fc7f4caea0ade6ddfcae2f6c7": "descriptive_statement",
    "6b0a84da40ce268fc09bf85e5f586910502f9769bdbff87b9233b20179decca5": "caption_provenance_only",
}


def inspect_context_readiness(selection: ArtifactRef, artifacts: ArtifactStore) -> dict[str, Any]:
    """Reproduce pinned inputs before reporting blockers without private claim text."""
    report = load_context_selection(selection, RetainedArtifacts(artifacts))
    sources = []
    excluded_items: dict[str, int] = {}
    for source in report["sources"]:
        for reason, count in source["excluded_counts"].items():
            excluded_items[reason] = excluded_items.get(reason, 0) + count
        sources.append(
            {
                "manifest_ref": source["manifest_ref"],
                "source_report_ref": source["source_report_ref"],
                "raw_capture_ref": source["raw_capture_ref"],
                "kind": source["kind"],
                "item_count": source["item_count"],
                "matched_count": source["matched_count"],
                "selected_count": source["selected_count"],
                "selection_exclusion_reasons": source["exclusion_reasons"],
                "item_exclusion_counts": source["excluded_counts"],
                "availability_status": (
                    "unknown" if source["assumed_available_at"] is None else "assumed_unverified"
                ),
                "approval_status": source["approval_status"],
                "project_use": COURSE_CONTEXT_USES.get(
                    source["manifest_ref"]["digest"], "outside_course_selection"
                ),
                "point_in_time_eligible": False,
            }
        )
    pending = [
        item for item in report["pending_requirements"] if item != "instructor_source_approval"
    ]
    if any(source["project_use"] == "outside_course_selection" for source in sources):
        pending.append("outside_course_source_selection")
    return {
        "schema_version": "1",
        "selection": asdict(selection),
        "as_of": report["parameters"]["as_of"],
        "mode": report["mode"],
        "verification_scope": "retained_selection_and_source_bytes_not_financial_truth",
        "source_count": len(sources),
        "selected_count": len(report["selected"]),
        "observed_selectable_source_count": report["eligible_source_count"],
        "excluded_source_count": report["excluded_source_count"],
        "unknown_availability_source_count": sum(
            source["availability_status"] == "unknown" for source in sources
        ),
        "item_exclusion_counts": dict(sorted(excluded_items.items())),
        "sources": sources,
        "pending_requirements": pending,
        "analytical_state": "ANALYSIS_UNSAFE",
        "committed_evidence_count": 0,
        "strategy_e_eligible": False,
        "point_in_time_eligible": False,
    }
