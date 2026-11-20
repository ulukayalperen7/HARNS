"""Registered summary evidence for reproduced descriptive catch-up studies."""

from copy import deepcopy
from hashlib import sha256
from typing import Any

from harns.application.catchup_analysis import POLICY
from harns.application.catchup_requests import CatchUpRequest
from harns.application.lifecycle import HarnessRun
from harns.application.snapshots import canonical_json
from harns.application.verification import artifact_ref, require_fields

POLICY_ID = "catchup_descriptive_measurement"
POLICY_VERSION = "1"
HYPOTHESIS_ID = "relative_return_and_full_gap_closure_after_lag"

_REFERENCE_DEFINITIONS = {
    "selected_group": "explicit_group_including_target",
    "other_peers": "explicit_group_excluding_target",
}
_SUMMARY_ROLES = {
    "completed": "context",
    "incomplete": "context",
    "positive": "supporting",
    "nonpositive": "contradicting",
    "closed_gaps": "supporting",
    "unclosed_gaps": "contradicting",
}


def _digest(value: object) -> str:
    return sha256(canonical_json(value)).hexdigest()


def _period_rows(
    measurements: dict[str, Any], period: str, locator: str, lookback: int
) -> list[dict[str, Any]]:
    rows = []
    for index, rank in enumerate(measurements["ranking"]):
        rows.append(
            {
                "claim_id": f"{period}:{rank['symbol']}:gap",
                "value": rank["gap"],
                "unit": "fraction",
                "symbol": rank["symbol"],
                "period": period,
                "lookback": lookback,
                "sample_count": 1,
                "role": "context",
                "artifact_locator": f"{locator}/ranking/{index}/gap",
            }
        )
    for index, summary in enumerate(measurements["summaries"]):
        symbol, horizon = summary["symbol"], summary["horizon"]
        for field, role in _SUMMARY_ROLES.items():
            value = summary[field]
            rows.append(
                {
                    "claim_id": f"{period}:{symbol}:{horizon}:{field}",
                    "value": value,
                    "unit": "event_windows",
                    "symbol": symbol,
                    "period": period,
                    "horizon": horizon,
                    "sample_count": (
                        summary["completed"] + summary["incomplete"]
                        if field in {"completed", "incomplete"}
                        else summary["completed"]
                    ),
                    "role": role if value else "context",
                    "artifact_locator": f"{locator}/summaries/{index}/{field}",
                }
            )
    return rows


def build_catchup_evidence(view: dict[str, Any]) -> dict[str, Any]:
    """Bind the reference and both outcome categories to the reproduced report."""
    run = HarnessRun.from_dict(view.get("run"))
    request = CatchUpRequest.from_dict(view.get("request"))
    report = view.get("result")
    versions = ("5", "3") if request.split is None else ("6", "4")
    reference_definition = _REFERENCE_DEFINITIONS[request.config.reference]
    if (
        run.policy != POLICY
        or run.state not in {"HUMAN_REVIEW_PENDING", "CLOSED"}
        or run.assessment != "INCONCLUSIVE"
        or not request.descriptive
        or view.get("point_in_time_eligible") is not False
        or view.get("verification_scope") != "reproduced_catchup_and_lifecycle"
        or not isinstance(report, dict)
        or report.get("workflow") != "sector_catchup_price_event_study"
        or (report.get("workflow_version"), report.get("calculation_version")) != versions
        or report.get("mode") != "descriptive_latest_vintage"
        or report.get("assessment") != "INCONCLUSIVE"
        or report.get("blocked_reasons") != []
        or report.get("parameters") != request.report_parameters()
        or report.get("reference_definition") != reference_definition
        or report.get("return_unit") != "fraction"
    ):
        raise ValueError("catch-up evidence requires a completed verified descriptive study")
    source = require_fields(
        view.get("source_run"), {"run_id", "attempt_id", "snapshot_ids", "report"}
    )
    ref = artifact_ref(source["report"])
    payload = canonical_json(report)
    if (
        ref.digest != sha256(payload).hexdigest()
        or ref.size != len(payload)
        or source["snapshot_ids"] != list(map(str, request.snapshot_ids))
        or report.get("snapshot_ids") != source["snapshot_ids"]
    ):
        raise ValueError("catch-up evidence report binding differs")
    measurements = report.get("measurements")
    if not isinstance(measurements, dict):
        raise ValueError("catch-up measurements required")

    identity = {
        "policy_id": POLICY_ID,
        "policy_version": POLICY_VERSION,
        "run_id": str(run.run_id),
        "hypothesis_id": HYPOTHESIS_ID,
    }
    sources = {
        "financial_run_id": source["run_id"],
        "report": source["report"],
        "snapshot_ids": source["snapshot_ids"],
    }
    rows = []
    if request.split is None:
        rows = _period_rows(measurements, "full_sample", "/measurements", request.config.lookback)
    else:
        for index, period in enumerate(measurements["periods"]):
            rows.extend(
                _period_rows(
                    period["result"],
                    period["period"],
                    f"/measurements/periods/{index}/result",
                    request.config.lookback,
                )
            )
    evidence = []
    for row in rows:
        bound = {**row, "source_refs": deepcopy(sources)}
        evidence.append({"evidence_id": _digest({**identity, **bound}), **bound})
    bundle = {
        **identity,
        "as_of": request.config.as_of.isoformat(),
        "measurement_assumptions": report["parameters"],
        "reference_definition": reference_definition,
        "point_in_time_eligible": False,
        "assessment": "INCONCLUSIVE",
        "selected_by": "registered_harns_policy",
        "selection_reasons": [
            "Retain the latest ranking gaps and both outcome counts for each period.",
            "Positive forward relative return can leave the original gap open.",
            "Nonclosure describes completed selected events and supplies no population "
            "false-positive rate.",
        ],
        "evidence": evidence,
        "required_context": {
            "calendar": report["calendar"],
            "warnings": report["warnings"],
            "measurement_warnings": measurements.get("warnings", []),
            "missing_evidence": view["adjudication"]["missing_evidence"],
        },
    }
    bundle["bundle_id"] = _digest(bundle)
    bundle["proposal"] = _proposal(bundle)
    return bundle


def _proposal(bundle: dict[str, Any]) -> dict[str, Any]:
    # The bundle ID binds row roles, provenance and locators without repeating them.
    return {
        "bundle_id": bundle["bundle_id"],
        "reference_definition": bundle["reference_definition"],
        "required_context": deepcopy(bundle["required_context"]),
        "measurements": {row["claim_id"]: row["value"] for row in bundle["evidence"]},
    }


def verify_catchup_claims(bundle: dict[str, Any], proposal: object) -> dict[str, Any]:
    """Require the exact reference, outcome counts, provenance and caveats."""
    core = {key: value for key, value in bundle.items() if key not in {"bundle_id", "proposal"}}
    if (
        core.get("policy_id") != POLICY_ID
        or core.get("policy_version") != POLICY_VERSION
        or core.get("hypothesis_id") != HYPOTHESIS_ID
        or bundle.get("bundle_id") != _digest(core)
    ):
        raise ValueError("catch-up evidence policy or digest differs")
    if canonical_json(proposal) != canonical_json(_proposal(bundle)):
        raise ValueError("catch-up claims require exact measurements, reference and context")
    return {"bundle_id": bundle["bundle_id"], "run_id": bundle["run_id"], "verified": True}
