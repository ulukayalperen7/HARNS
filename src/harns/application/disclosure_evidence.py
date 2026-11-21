"""Versioned evidence for reproduced descriptive disclosure price reactions."""

from hashlib import sha256
from typing import Any

from harns.application.disclosure_analysis import POLICY
from harns.application.disclosure_requests import DisclosureReactionRequest
from harns.application.lifecycle import HarnessRun
from harns.application.snapshots import canonical_json
from harns.application.verification import artifact_ref, require_fields

POLICY_ID = "disclosure_reaction_descriptive_measurement"
POLICY_VERSION = "1"
HYPOTHESIS_ID = "positive_return_and_reference_differences_after_disclosure_availability"
HORIZONS = [1, 5, 20]
MEASURES = (
    ("stock_return", "positive_stock_returns", "mean_stock_return", "median_stock_return"),
    (
        "benchmark_difference",
        "positive_benchmark_differences",
        "mean_benchmark_difference",
        "median_benchmark_difference",
    ),
    (
        "sector_difference",
        "positive_sector_differences",
        "mean_sector_difference",
        "median_sector_difference",
    ),
)
COUNT_UNIT = "events"


def _digest(value: object) -> str:
    return sha256(canonical_json(value)).hexdigest()


def _count(value: object) -> int:
    if type(value) is not int or value < 0:
        raise ValueError("disclosure summary counts must be non-negative integers")
    return value


def _verified_report(
    view: dict[str, Any],
) -> tuple[HarnessRun, DisclosureReactionRequest, dict[str, Any]]:
    run = HarnessRun.from_dict(view.get("run"))
    request = DisclosureReactionRequest.from_dict(view.get("request"))
    report = view.get("result")
    if (
        run.policy != POLICY
        or run.state not in {"HUMAN_REVIEW_PENDING", "CLOSED"}
        or run.assessment != "INCONCLUSIVE"
        or not request.descriptive
        or request.assumptions is None
        or view.get("point_in_time_eligible") is not False
        or view.get("verification_scope") != "reproduced_disclosure_reaction_and_lifecycle"
        or not isinstance(report, dict)
        or report.get("workflow") != "disclosure_price_reaction_event_study"
        or report.get("workflow_version") != "4"
        or report.get("calculation_version") != "3"
        or report.get("mode") != "descriptive_assumed_time_latest_vintage"
        or report.get("assessment") != "INCONCLUSIVE"
        or report.get("analytical_state") != "INVESTIGATE"
        or report.get("blocked_reasons") != []
        or report.get("assumptions") != request.assumptions.to_dict()
        or report.get("return_unit") != "fraction"
        or not isinstance(report.get("parameters"), dict)
        or report["parameters"].get("horizons") != HORIZONS
        or not isinstance(report.get("measurements"), dict)
        or not isinstance(report.get("horizon_summaries"), list)
    ):
        raise ValueError("disclosure evidence requires a completed verified descriptive study")
    return run, request, report


def _summary_rows(
    index: int, summary: dict[str, Any], sources: dict[str, Any]
) -> list[dict[str, Any]]:
    horizon = summary.get("horizon")
    events, completed = _count(summary.get("event_count")), _count(summary.get("completed"))
    incomplete = _count(summary.get("incomplete"))
    exclusions = summary.get("exclusions")
    if (
        completed + incomplete != events
        or not isinstance(exclusions, list)
        or any(not isinstance(item, list) or len(item) != 2 for item in exclusions)
        or sum(_count(count) for _, count in exclusions) != incomplete
    ):
        raise ValueError("disclosure summary counts are inconsistent")
    locator = f"/horizon_summaries/{index}"
    rows: list[tuple[str, object, int, str, str, str | None]] = [
        ("event_count", events, events, "context", f"{locator}/event_count", None),
        ("completed", completed, events, "context", f"{locator}/completed", None),
        # Incomplete and excluded windows are censored context, never nonpositive outcomes.
        ("incomplete", incomplete, events, "context", f"{locator}/incomplete", None),
    ]
    for position, (reason, count) in enumerate(exclusions):
        rows.append(
            (
                f"excluded:{reason}",
                count,
                events,
                "context",
                f"{locator}/exclusions/{position}/1",
                None,
            )
        )
    for measure, positive_field, mean_field, median_field in MEASURES:
        positive = _count(summary.get(positive_field))
        if positive > completed:
            raise ValueError("disclosure positive count exceeds completed windows")
        nonpositive = completed - positive
        rows += [
            (
                f"{measure}:positive",
                positive,
                completed,
                "supporting" if positive else "context",
                f"{locator}/{positive_field}",
                None,
            ),
            (
                f"{measure}:nonpositive",
                nonpositive,
                completed,
                "contradicting" if nonpositive else "context",
                locator,
                f"completed - {positive_field}",
            ),
        ]
        for statistic, field in (("mean", mean_field), ("median", median_field)):
            value = summary.get(field)
            if (value is None) != (completed == 0) or (
                value is not None and not isinstance(value, str)
            ):
                raise ValueError("disclosure summary statistics differ from completed windows")
            rows.append(
                (f"{measure}:{statistic}", value, completed, "context", f"{locator}/{field}", None)
            )
    return [
        {
            "claim_id": f"h{horizon}:{claim}",
            "value": value,
            "unit": "fraction" if claim.endswith((":mean", ":median")) else COUNT_UNIT,
            "horizon": horizon,
            "sample_count": sample,
            "role": role,
            "source_refs": sources,
            "artifact_locator": pointer,
            "derivation": derivation,
        }
        for claim, value, sample, role, pointer, derivation in rows
    ]


def build_disclosure_evidence(view: dict[str, Any]) -> dict[str, Any]:
    """Select horizon summaries, both outcome sides and censoring from a verified view."""
    run, request, report = _verified_report(view)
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
        raise ValueError("disclosure evidence report binding differs")
    summaries = report["horizon_summaries"]
    if [item.get("horizon") if isinstance(item, dict) else None for item in summaries] != HORIZONS:
        raise ValueError("disclosure evidence requires every registered horizon summary")
    measurements = report["measurements"]
    events = measurements.get("events")
    if not isinstance(events, list) or not isinstance(measurements.get("warnings"), list):
        raise ValueError("disclosure measurements required")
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
        "disclosure_refs_digest": _digest(request.to_dict()["disclosure_refs"]),
    }
    evidence = [
        {"evidence_id": _digest({**identity, **row}), **row}
        for index, summary in enumerate(summaries)
        for row in _summary_rows(index, summary, sources)
    ]
    assumptions = report["assumptions"]
    attached = report.get("issuer_evidence", [])
    bundle = {
        **identity,
        "as_of": request.as_of.isoformat(),
        "measurement_assumptions": request.to_dict(),
        "point_in_time_eligible": False,
        "assessment": "INCONCLUSIVE",
        "selected_by": "registered_harns_policy",
        "selection_reasons": [
            "Retain every 1, 5 and 20-session summary with positive and nonpositive counts.",
            "Anchor windows at disclosure availability time, not at the reporting period end.",
            "Incomplete and excluded windows remain censored context, not failures.",
            "Issuer financial metrics are outside this price-reaction policy.",
        ],
        "evidence": evidence,
        "caveats": list(
            dict.fromkeys(
                [
                    *report["warnings"],
                    *measurements["warnings"],
                    *(f"assumed_{key}={value}" for key, value in assumptions.items()),
                ]
            )
        ),
        "required_context": {
            "assumptions": assumptions,
            "assumed_market_timezone": report.get("assumed_market_timezone"),
            "availability": [
                {
                    "disclosure_id": event.get("disclosure_id"),
                    "availability_basis": event.get("availability_basis"),
                    "availability_used_at": event.get("availability_used_at"),
                    "anchor_session": event.get("anchor_session"),
                    "reason": event.get("reason"),
                }
                for event in events
            ],
            "parameters": report["parameters"],
            "outcome": report.get("outcome"),
            "return_unit": report["return_unit"],
            "peer_definition": report.get("peer_definition"),
            "session_policy": report.get("session_policy"),
            "price_validation_through": report.get("price_validation_through"),
            "decimal_precision": report.get("decimal_precision"),
            "calendar": report.get("calendar"),
            "quality_diagnostics": report.get("quality_diagnostics"),
            "issuer_metrics": {
                "included": False,
                "omitted_metrics": ["ebitda_margin", "leverage"],
                "attachments": len(attached),
                "reason": "issuer_evidence_bindings_unverified"
                if attached
                else "no_issuer_evidence_attached",
            },
        },
    }
    bundle["bundle_id"] = _digest(bundle)
    return bundle


def verify_disclosure_claims(bundle: dict[str, Any], proposal: object) -> dict[str, Any]:
    """Require the complete committed bundle; the bundle itself is the exact proposal."""
    core = {key: value for key, value in bundle.items() if key != "bundle_id"}
    if (
        core.get("policy_id") != POLICY_ID
        or core.get("policy_version") != POLICY_VERSION
        or core.get("hypothesis_id") != HYPOTHESIS_ID
        or bundle.get("bundle_id") != _digest(core)
    ):
        raise ValueError("disclosure evidence policy or digest differs")
    if canonical_json(proposal) != canonical_json(bundle):
        raise ValueError(
            "disclosure claims require exact measurements, opposing outcomes and context"
        )
    return {"bundle_id": bundle["bundle_id"], "run_id": bundle["run_id"], "verified": True}
