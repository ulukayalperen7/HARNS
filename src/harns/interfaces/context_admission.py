"""Local context admission diagnostics omit private source claims and exception text."""

import argparse
import json
from dataclasses import asdict

from harns.application.context_admission import audit_context
from harns.application.verification import artifact_ref, read_json
from harns.storage.artifacts import LocalArtifacts


def run_admission(arguments: argparse.Namespace) -> int:
    try:
        with arguments.selection_ref.open("rb") as source:
            payload = source.read(4097)
        if len(payload) > 4096:
            raise ValueError("selection reference size limit")
        selection = artifact_ref(read_json(payload))
        store = LocalArtifacts(arguments.artifacts)
        ref = audit_context(selection, store)
        report = read_json(store.read(ref))
        assert isinstance(report, dict)
        status = report["status"]
        print(
            json.dumps(
                {
                    "publication": asdict(ref),
                    "status": status,
                    "completed_tool_count": sum(r["gate"] != "failed" for r in report["receipts"]),
                    "unexecuted_tools": report["unexecuted_tools"],
                    "analytical_state": "ANALYSIS_UNSAFE",
                    "committed_evidence_count": 0,
                    "strategy_e_eligible": False,
                    "point_in_time_eligible": False,
                }
            )
        )
        return 2 if status == "FAILED" else 1
    except (ValueError, OSError) as error:
        category = "ValueError" if isinstance(error, ValueError) else "OSError"
        print(json.dumps({"error": "context_admission_failed", "category": category}))
        return 2
