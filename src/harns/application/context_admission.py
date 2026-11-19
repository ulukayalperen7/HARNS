"""Exercise controlled tools against retained context without inventing source approval."""

from dataclasses import asdict
from typing import Any

from harns.application.context_selection import load_context_selection
from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.application.verification import (
    RetainedArtifacts,
    artifact_ref,
    read_json,
    require_fields,
    retain_verified,
)
from harns.application.workflows import StepReceipt, ToolOutcome, WorkflowController, WorkflowStep

MAX_TRANSCRIPT_BYTES = 4 * 1024 * 1024


def audit_context(selection: ArtifactRef, artifacts: ArtifactStore) -> ArtifactRef:
    """Only the trusted application supplies handlers; source claims cannot approve themselves."""
    selection = artifact_ref(asdict(selection))
    parameters = canonical_json({"selection": asdict(selection)})

    def reproduce(payload: bytes, prior: tuple[StepReceipt, ...]) -> ToolOutcome:
        report = load_context_selection(selection, RetainedArtifacts(artifacts))
        summary = {
            "selection": asdict(selection),
            "as_of": report["parameters"]["as_of"],
            "mode": report["mode"],
            "selected_count": len(report["selected"]),
            "source_count": len(report["sources"]),
            "verification_scope": "retained_selection_and_source_bytes_not_financial_truth",
        }
        ref = retain_verified(canonical_json(summary), artifacts)
        return ToolOutcome(ref, "pass", "selection_reproduced")

    def admission(payload: bytes, prior: tuple[StepReceipt, ...]) -> ToolOutcome:
        report = load_context_selection(selection, RetainedArtifacts(artifacts))
        assert prior[0].artifact is not None
        blocked = list(report["pending_requirements"])
        if not report["selected"]:
            blocked.insert(0, "no_selected_claims")
        diagnostic = {
            "selection": asdict(selection),
            "reproduction": asdict(prior[0].artifact),
            "selected_count": len(report["selected"]),
            "blocked_reasons": blocked,
            "analytical_state": "ANALYSIS_UNSAFE",
            "committed_evidence": [],
            "strategy_e_eligible": False,
            "point_in_time_eligible": False,
            "warnings": [
                "source_quotes_do_not_verify_financial_claim_truth",
                "observed_time_assumptions_do_not_grant_historical_eligibility",
                "approval_and_harness_evidence_commitment_remain_unverified",
            ],
        }
        ref = retain_verified(canonical_json(diagnostic), artifacts)
        return ToolOutcome(ref, "blocked", "context_admission_unverified")

    run = WorkflowController(
        (
            WorkflowStep("reproduce_context_selection", "1", parameters),
            WorkflowStep("check_context_admission", "1", parameters),
        ),
        {"reproduce_context_selection": reproduce, "check_context_admission": admission},
        artifacts,
    )
    run.execute("reproduce_context_selection", parameters)
    if run.status == "RUNNING":
        run.execute("check_context_admission", parameters)
    return run.publish()


def load_context_admission(ref: ArtifactRef, artifacts: ArtifactStore) -> dict[str, Any]:
    ref = artifact_ref(asdict(ref))
    if ref.size > MAX_TRANSCRIPT_BYTES:
        raise ValueError("context workflow transcript size limit")
    payload = artifacts.read(ref)
    if retain_verified(payload, RetainedArtifacts(artifacts)) != ref:
        raise ValueError("context workflow transcript integrity mismatch")
    report = read_json(payload)
    if (
        not isinstance(report, dict)
        or report.get("workflow") != "controlled_sequential_tools"
        or report.get("schema_version") != "1"
        or report.get("workflow_version") != "1"
    ):
        raise ValueError("unsupported context workflow transcript")
    steps = report.get("steps")
    if not isinstance(steps, list) or len(steps) != 2:
        raise ValueError("context workflow requires its fixed two steps")
    first = require_fields(steps[0], {"tool", "version", "parameters"})
    params = require_fields(first["parameters"], {"selection"})
    selection = artifact_ref(params["selection"])
    reproduced = audit_context(selection, RetainedArtifacts(artifacts))
    if reproduced != ref:
        raise ValueError("context workflow differs from reproduced tools")
    return report
