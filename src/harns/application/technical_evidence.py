"""Versioned evidence and exact interpretation for lower Bollinger touch studies."""

from hashlib import sha256
from typing import Any

from harns.application.lifecycle import HarnessRun
from harns.application.snapshots import canonical_json
from harns.application.technical_analysis import RECIPE
from harns.application.technical_requests import TechnicalRequest
from harns.application.verification import artifact_ref, require_fields

POLICY_ID = "technical_descriptive_measurement"
POLICY_VERSION = "1"
HYPOTHESIS_ID = "bollinger_lower_touch"

_HORIZONS = (1, 3, 5, 10)
_COHORTS = (
    "all",
    "high_volume",
    "confirmed_rsi_trough_high_volume",
    "bearish_supertrend_below_cloud",
)
_OUTCOME_ROLES = {
    "within_window_positive": "supporting",
    "endpoint_nonpositive": "contradicting",
}
_APPROVED_FIELDS = ("completed", "within_window_positive", "endpoint_positive", "incomplete")
_SUMMARIES = {
    "unavailable": "No course horizon has a completed window in the all-events cohort.",
    "within_window_more": (
        "At least one course horizon has more windows containing a positive close than "
        "windows ending with a positive close in the all-events cohort."
    ),
    "equal": (
        "Every course horizon with completed windows has equal within-window and endpoint "
        "positive counts in the all-events cohort."
    ),
}
SYSTEM_PROMPT = (
    "Interpret only this descriptive lower Bollinger touch evidence. Return one JSON object "
    "with exactly three fields: endpoint_vs_window, measurements, caveats. Copy the measurements "
    "object and the caveat index array exactly, with all integers as JSON numbers. For the all "
    "cohort at horizons 1, 3, 5, and 10, set endpoint_vs_window to unavailable if all completed "
    "counts are zero. Otherwise set it to within_window_more if within_window_positive exceeds "
    "endpoint_positive at any of those horizons with completed windows, or equal otherwise. "
    "Return only the JSON object."
)


def _digest(value: object) -> str:
    return sha256(canonical_json(value)).hexdigest()


def build_technical_evidence(view: dict[str, Any]) -> dict[str, Any]:
    """Select full-period lower-touch summaries and retain both sides of the outcome."""
    run = HarnessRun.from_dict(view.get("run"))
    request = TechnicalRequest.from_dict(view.get("request"))
    report = view.get("result")
    if (
        run.policy != RECIPE.policy
        or run.state not in {"HUMAN_REVIEW_PENDING", "CLOSED"}
        or run.assessment != "INCONCLUSIVE"
        or not request.descriptive
        or view.get("point_in_time_eligible") is not False
        or view.get("verification_scope") != RECIPE.verification_scope
        or not isinstance(report, dict)
        or report.get("workflow") != "technical_event_catalog_study"
        or report.get("workflow_version") != "2"
        or report.get("calculation_version") != "2"
        or report.get("mode") != "descriptive_latest_vintage"
        or report.get("point_in_time_eligible") is not False
        or report.get("assessment") != "INCONCLUSIVE"
        or report.get("analytical_state") != "INVESTIGATE"
        or report.get("blocked_reasons") != []
        or report.get("parameters") != request.to_dict()["parameters"]
        or not report.get("calendar_coverage")
        or not report.get("calendar")
    ):
        raise ValueError("technical evidence requires a completed verified descriptive study")
    source = require_fields(
        view.get("source_run"), {"run_id", "attempt_id", "snapshot_ids", "report"}
    )
    ref = artifact_ref(source["report"])
    payload = canonical_json(report)
    if (
        ref.digest != sha256(payload).hexdigest()
        or ref.size != len(payload)
        or source["snapshot_ids"] != [str(request.snapshot_id)]
        or report.get("snapshot_ids") != source["snapshot_ids"]
    ):
        raise ValueError("technical evidence report binding differs")
    measurements = report.get("measurements")
    if not isinstance(measurements, dict) or not isinstance(measurements.get("summaries"), list):
        raise ValueError("technical measurement summaries required")
    selected = [
        (index, row)
        for index, row in enumerate(measurements["summaries"])
        if row["family"] == HYPOTHESIS_ID
        and row["period"] == "full"
        and row["cohort"] in _COHORTS
        and row["horizon"] in _HORIZONS
    ]
    scope = {(cohort, horizon) for cohort in _COHORTS for horizon in _HORIZONS}
    if (
        len(selected) != len(scope)
        or {(row["cohort"], row["horizon"]) for _, row in selected} != scope
    ):
        raise ValueError("technical evidence requires all lower-band cohorts and course horizons")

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
    evidence = []
    for index, summary in selected:
        locator = f"/measurements/summaries/{index}"
        claim = f"{summary['cohort']}:{summary['horizon']}"
        context = {
            "period": summary["period"],
            "sample_count": summary["completed"],
            "source_refs": sources,
        }
        row = {
            **context,
            "claim_id": f"{claim}:summary",
            "value": summary,
            "unit": "technical_summary",
            "role": "context",
            "artifact_locator": locator,
        }
        evidence.append({"evidence_id": _digest({**identity, **row}), **row})
        for field, role in _OUTCOME_ROLES.items():
            row = {
                **context,
                "claim_id": f"{claim}:{field}",
                "value": summary[field],
                "unit": "windows",
                "role": role,
                "artifact_locator": f"{locator}/{field}",
            }
            evidence.append({"evidence_id": _digest({**identity, **row}), **row})
    bundle = {
        **identity,
        "as_of": request.config.as_of.isoformat(),
        "measurement_assumptions": request.to_dict(),
        "point_in_time_eligible": False,
        "assessment": "INCONCLUSIVE",
        "selected_by": "registered_harns_policy",
        "selection_reasons": [
            "Retain all lower-touch cohorts at the four course horizons over the full period.",
            "Retain within-window successes and both endpoint outcomes at every sample size.",
        ],
        "evidence": evidence,
        "required_context": {
            "calendar": report["calendar"],
            "calendar_coverage": report["calendar_coverage"],
            "warnings": report["warnings"],
            "measurement_warnings": measurements["warnings"],
            "unavailable_feature_days": measurements["unavailable_feature_days"],
            "detection_policy": report["detection_policy"],
            "outcome_policy": report["outcome_policy"],
            "return_unit": report["return_unit"],
            "source_quality": report["source_quality"],
        },
    }
    bundle["bundle_id"] = _digest(bundle)
    bundle["proposal"] = _proposal(bundle)
    return bundle


def approved_technical_measurements(bundle: dict[str, Any]) -> dict[str, Any]:
    measured: dict[str, int] = {}
    for row in bundle["evidence"]:
        if row["role"] != "context":
            continue
        summary = row["value"]
        cohort, horizon = summary["cohort"], summary["horizon"]
        for field in _APPROVED_FIELDS:
            measured[f"{cohort}:{horizon}:{field}"] = summary[field]
        if cohort != "all" and horizon == 1:
            measured[f"{cohort}:unknown_conditions"] = summary["unknown_conditions"]
    context = bundle["required_context"]
    warnings = dict.fromkeys([*context["warnings"], *context["measurement_warnings"]])
    return {"measurements": measured, "caveats": list(range(len(warnings)))}


def _proposal(bundle: dict[str, Any]) -> dict[str, Any]:
    return {
        "bundle_id": bundle["bundle_id"],
        "evidence_ids": [row["evidence_id"] for row in bundle["evidence"]],
        **approved_technical_measurements(bundle),
    }


def verify_technical_claims(bundle: dict[str, Any], proposal: object) -> dict[str, Any]:
    """Require the complete row identities, exact approved counts and warning indexes."""
    core = {key: value for key, value in bundle.items() if key not in {"bundle_id", "proposal"}}
    if (
        core.get("policy_id") != POLICY_ID
        or core.get("policy_version") != POLICY_VERSION
        or core.get("hypothesis_id") != HYPOTHESIS_ID
        or bundle.get("bundle_id") != _digest(core)
    ):
        raise ValueError("technical evidence policy or digest differs")
    if canonical_json(proposal) != canonical_json(_proposal(bundle)):
        raise ValueError(
            "technical claims require exact measurements, opposing evidence and caveats"
        )
    return {"bundle_id": bundle["bundle_id"], "run_id": bundle["run_id"], "verified": True}


def check_technical_interpretation(
    answer: dict[str, Any], bundle: dict[str, Any]
) -> tuple[str, str | None, dict[str, Any] | None]:
    try:
        verification = verify_technical_claims(
            bundle,
            {
                **bundle["proposal"],
                "measurements": answer["measurements"],
                "caveats": answer["caveats"],
            },
        )
    except ValueError:
        return "rejected", "claims_differ_from_evidence", None
    measured = answer["measurements"]
    completed = [horizon for horizon in _HORIZONS if measured[f"all:{horizon}:completed"]]
    if not completed:
        conclusion = "unavailable"
    elif any(
        measured[f"all:{horizon}:within_window_positive"]
        > measured[f"all:{horizon}:endpoint_positive"]
        for horizon in completed
    ):
        conclusion = "within_window_more"
    else:
        conclusion = "equal"
    if answer["endpoint_vs_window"] != conclusion:
        return "rejected", "endpoint_vs_window_differs_from_evidence", None
    return (
        "verified",
        None,
        {
            "endpoint_vs_window": conclusion,
            "summary": _SUMMARIES[conclusion],
            "verification": verification,
        },
    )
