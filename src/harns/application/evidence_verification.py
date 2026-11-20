"""Registered claim verification for reproduced descriptive FX/stock measurements."""

from copy import deepcopy
from dataclasses import asdict
from datetime import date, datetime
from hashlib import sha256
from typing import Any
from uuid import UUID, uuid5
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from harns.application.fx_stock_analysis import NAMESPACE
from harns.application.fx_stock_analysis import POLICY as STUDY_POLICY
from harns.application.fx_stock_requests import FxStockRequest
from harns.application.lifecycle import HarnessRun
from harns.application.snapshots import canonical_json
from harns.application.verification import (
    artifact_ref,
    require_decimal,
    require_fields,
    require_string,
)

POLICY_ID = "fx_stock_descriptive_measurement"
POLICY_VERSION = "1"
HYPOTHESIS_ID = "positive_contemporaneous_fx_stock_comovement"

_QUADRANTS = (
    ("fx_up_stock_up", "FX up, stock up", "supporting"),
    ("fx_up_stock_down", "FX up, stock down", "contradicting"),
    ("fx_down_stock_up", "FX down, stock up", "contradicting"),
    ("fx_down_stock_down", "FX down, stock down", "supporting"),
    ("zero_pairs", "Pairs with a zero return", "context"),
)
_CAVEATS = (
    ("latest_vintage_not_point_in_time", "The sample uses a latest-vintage source."),
    ("exceptional_closures_unverified", "Exceptional market closures remain unverified."),
    (
        "instrument_identity_requires_source_verification",
        "Historical instrument identity still requires source verification.",
    ),
    (
        "session_close_and_publication_time_unverified",
        "Historical session-close and publication times remain unverified.",
    ),
    (
        "close_clocks_are_explicit_assumptions_not_verified_availability",
        "The pinned full- and half-day close clocks are assumptions.",
    ),
    (
        "fixing_and_stock_close_are_not_synchronous",
        "The FX fixing and stock close occur at different times.",
    ),
    (
        "corporate_actions_and_historical_vintages_unverified",
        "Corporate actions and historical data vintages remain unverified.",
    ),
    (
        "missing_FX_and_stock_levels_not_filled_or_bridged",
        "Missing levels exclude adjacent returns without filling gaps.",
    ),
    (
        "indicative_FX_rates_are_not_executable_returns",
        "The sample uses indicative FX buying rates.",
    ),
    (
        "association_is_not_prediction_causality_or_investment_advice",
        "The reported association describes the measured sample only.",
    ),
    (
        "policy_CPI_and_Fed_context_not_included",
        "This calculation uses the paired series without policy, inflation or Fed controls.",
    ),
)
_CORRELATION_REASONS = {
    "insufficient_sample": "The sample is below the pinned minimum for Pearson correlation.",
    "zero_variance": "At least one return series has zero variance in the sample.",
}
_BINDING_FIELDS = ("bundle_id", "policy_id", "policy_version", "run_id", "hypothesis_id")
_CLAIM_FIELDS = (
    "evidence_id",
    "claim_id",
    "value",
    "unit",
    "period",
    "sample_count",
    "source_refs",
    "artifact_locator",
)


def _digest(value: object) -> str:
    return sha256(canonical_json(value)).hexdigest()


def _object(value: object) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError("FX evidence requires a reproduced report object")
    return value


def _utc_cutoff(value: object) -> datetime:
    result = datetime.fromisoformat(require_string(value))
    if result.utcoffset() is None:
        raise ValueError("FX evidence requires an aware source cutoff")
    return result


def _count(value: object) -> int:
    if type(value) is not int or value < 0:
        raise ValueError("FX evidence requires a nonnegative count")
    return value


def _verified_report(
    view: dict[str, Any], run: HarnessRun, request: FxStockRequest
) -> tuple[dict[str, Any], dict[str, Any]]:
    report = _object(view.get("result"))
    if (
        report.get("workflow") != "fx_stock_descriptive_relationship"
        or report.get("workflow_version") != "1"
        or report.get("calculation_version") != "1"
        or report.get("mode") != "descriptive_assumed_latest_vintage"
        or report.get("assessment") != "INCONCLUSIVE"
        or report.get("analytical_state") != "INVESTIGATE"
        or report.get("blocked_reasons") != []
        or report.get("return_unit") != "fraction"
    ):
        raise ValueError("FX evidence requires the registered descriptive measurement report")
    source = require_fields(
        view.get("source_run"), {"run_id", "attempt_id", "snapshot_ids", "report"}
    )
    financial_run_id = str(UUID(require_string(source["run_id"])))
    snapshot_id = str(request.snapshot_id)
    report_ref = artifact_ref(source["report"])
    payload = canonical_json(report)
    if (
        source["attempt_id"] != str(uuid5(run.run_id, NAMESPACE + ":financial"))
        or source["snapshot_ids"] != [snapshot_id]
        or report.get("snapshot_ids") != [snapshot_id]
        or artifact_ref(report.get("macro_context")) != request.macro_context
        or len(payload) != report_ref.size
        or sha256(payload).hexdigest() != report_ref.digest
    ):
        raise ValueError("FX evidence report differs from the retained financial result")

    parameters = _object(report.get("parameters"))
    report_cutoff = _utc_cutoff(parameters.get("as_of"))
    canonical_parameters = {**parameters, "as_of": report_cutoff.isoformat()}
    if canonical_parameters != request.to_dict()["parameters"]:
        raise ValueError("FX evidence report differs from the pinned request or cutoff")
    calendar = require_fields(report.get("calendar"), {"calendar_id", "digest", "artifact"})
    artifact_ref(calendar["artifact"])
    return report, {
        "report": asdict(report_ref),
        "financial_run_id": financial_run_id,
        "stock_snapshot_id": snapshot_id,
        "macro_context": asdict(request.macro_context),
        "calendar": calendar,
    }


def _sample(
    report: dict[str, Any], request: FxStockRequest
) -> tuple[dict[str, Any], int, dict[str, str]]:
    measurements = _object(report.get("measurements"))
    count = _count(measurements.get("pair_count"))
    pairs = measurements.get("pairs")
    if not isinstance(pairs, list) or not count or len(pairs) != count:
        raise ValueError("FX evidence requires a nonempty measured sample")

    timezone = require_string(_object(report.get("source_quality")).get("timezone"))
    try:
        local_day = request.config.as_of.astimezone(ZoneInfo(timezone)).date()
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise ValueError("FX evidence requires a valid pinned market timezone") from error
    completed = date.fromisoformat(require_string(report.get("last_completed_session")))
    config = require_fields(measurements.get("config"), {"start", "as_of", "minimum_pairs"})
    if completed > local_day or config != {
        "start": request.config.start.isoformat(),
        "as_of": local_day.isoformat(),
        "minimum_pairs": request.config.minimum_pairs,
    }:
        raise ValueError("FX evidence measurement window exceeds or differs from the pinned cutoff")
    dates: list[date] = []
    for pair in pairs:
        parsed = require_fields(pair, {"previous_date", "date", "stock_return", "fx_return"})
        start = date.fromisoformat(require_string(parsed["previous_date"]))
        end = date.fromisoformat(require_string(parsed["date"]))
        if (
            not start < end
            or not request.config.start <= end <= completed
            or (dates and dates[-1] >= end)
        ):
            raise ValueError("FX evidence pair falls outside the pinned sample period")
        dates.append(end)
    return measurements, count, {"start": dates[0].isoformat(), "end": dates[-1].isoformat()}


def _caveats(report: dict[str, Any], reason: str | None) -> list[dict[str, str | None]]:
    warnings = report.get("warnings")
    if not isinstance(warnings, list) or any(code not in warnings for code, _ in _CAVEATS):
        raise ValueError("FX evidence report is missing required measurement caveats")
    result: list[dict[str, str | None]] = [
        {"caveat_id": code, "label": label, "artifact_locator": f"/warnings/{warnings.index(code)}"}
        for code, label in _CAVEATS
    ]
    independence = "paired market returns are not certified independent observations"
    limitations = _object(report.get("measurements")).get("limitations")
    if not isinstance(limitations, list) or independence not in limitations:
        raise ValueError("FX evidence requires the paired-return dependence limitation")
    result.append(
        {
            "caveat_id": "paired_returns_independence_unverified",
            "label": "The paired returns may be statistically dependent.",
            "artifact_locator": f"/measurements/limitations/{limitations.index(independence)}",
        }
    )
    quarantine = "explicit_missing_ohlc_quarantine"
    if quarantine in warnings:
        result.append(
            {
                "caveat_id": quarantine,
                "label": "The stock source explicitly quarantines missing OHLC rows.",
                "artifact_locator": f"/warnings/{warnings.index(quarantine)}",
            }
        )
    if reason is not None:
        result.append(
            {
                "caveat_id": reason,
                "label": _CORRELATION_REASONS[reason],
                "artifact_locator": "/measurements/reason",
            }
        )
    return result


def _proposal(bundle: dict[str, Any]) -> dict[str, Any]:
    return {
        **{key: bundle[key] for key in _BINDING_FIELDS},
        "claims": [
            {key: deepcopy(row[key]) for key in _CLAIM_FIELDS} for row in bundle["evidence"]
        ],
        "caveat_ids": [item["caveat_id"] for item in bundle["caveats"]],
    }


def build_fx_evidence(view: dict[str, Any]) -> dict[str, Any]:
    """Derive evidence from an internally reproduced lifecycle and its exact report."""
    run = HarnessRun.from_dict(view.get("run"))
    if (
        run.policy != STUDY_POLICY
        or run.state not in {"HUMAN_REVIEW_PENDING", "CLOSED"}
        or run.assessment != "INCONCLUSIVE"
        or run.last_event_at is None
        or view.get("verification_scope") != "reproduced_fx_stock_and_lifecycle"
        or view.get("point_in_time_eligible") is not False
    ):
        raise ValueError("FX evidence requires a verified, completed descriptive lifecycle")
    request = FxStockRequest.from_dict(view.get("request"))
    if not request.descriptive:
        raise ValueError("FX evidence policy requires a pinned descriptive request")

    report, sources = _verified_report(view, run, request)
    measurements, count, period = _sample(report, request)
    quadrants = require_fields(
        measurements.get("quadrant_counts"), {key for key, _, _ in _QUADRANTS}
    )
    if sum(map(_count, quadrants.values())) != count:
        raise ValueError("FX evidence quadrant counts must account for the measured sample")

    metadata = {
        "policy_id": POLICY_ID,
        "policy_version": POLICY_VERSION,
        "run_id": str(run.run_id),
        "hypothesis_id": HYPOTHESIS_ID,
    }

    def row(
        claim_id: str, label: str, value: int | str, unit: str, locator: str, role: str
    ) -> dict[str, Any]:
        item = {
            "claim_id": claim_id,
            "label": label,
            "value": value,
            "unit": unit,
            "period": period.copy(),
            "sample_count": count,
            "source_refs": deepcopy(sources),
            "artifact_locator": locator,
            "role": role,
        }
        return {"evidence_id": _digest({**metadata, **item}), **item}

    evidence = [
        row("pair_count", "Paired returns", count, "pairs", "/measurements/pair_count", "context")
    ]
    for key, label, role in _QUADRANTS:
        value = _count(quadrants[key])
        evidence.append(
            row(
                key,
                label,
                value,
                "pairs",
                f"/measurements/quadrant_counts/{key}",
                role if value else "context",
            )
        )
    correlation, reason = measurements.get("correlation"), measurements.get("reason")
    if correlation is not None:
        coefficient = require_decimal(correlation)
        if not -1 <= coefficient <= 1 or reason is not None or count < request.config.minimum_pairs:
            raise ValueError("FX evidence report has an inconsistent Pearson correlation")
        role = (
            "supporting" if coefficient > 0 else "contradicting" if coefficient < 0 else "context"
        )
        evidence.append(
            row(
                "pearson_correlation",
                "Pearson correlation",
                require_string(correlation),
                "dimensionless",
                "/measurements/correlation",
                role,
            )
        )
    elif reason != (
        "insufficient_sample" if count < request.config.minimum_pairs else "zero_variance"
    ):
        raise ValueError("FX evidence report lacks a consistent correlation limitation")

    bundle = {
        **metadata,
        "as_of": request.config.as_of.isoformat(),
        "measurement_assumptions": request.to_dict()["parameters"],
        "point_in_time_eligible": False,
        "selected_by": "registered_harns_policy",
        "lifecycle_created_at": run.created_at.isoformat(),
        "selection_reasons": [
            "The policy retains both same-direction and opposite-direction observations.",
            "Macro bundles and observed text are outside this descriptive measurement policy.",
        ],
        "evidence": evidence,
        "caveats": _caveats(report, reason),
    }
    bundle["bundle_id"] = _digest(bundle)
    bundle["proposal"] = _proposal(bundle)
    return bundle


def _same_json(provided: object, expected: object) -> bool:
    if type(provided) is not type(expected):
        return False
    if isinstance(provided, dict) and isinstance(expected, dict):
        return provided.keys() == expected.keys() and all(
            _same_json(provided[key], value) for key, value in expected.items()
        )
    return provided == expected


def verify_fx_claims(bundle: dict[str, Any], proposal: object) -> dict[str, Any]:
    """Check JSON claim fields against the bundle constructed by the harness."""
    if (
        bundle.get("policy_id") != POLICY_ID
        or bundle.get("policy_version") != POLICY_VERSION
        or bundle.get("hypothesis_id") != HYPOTHESIS_ID
        or bundle.get("bundle_id")
        != _digest(
            {key: value for key, value in bundle.items() if key not in {"bundle_id", "proposal"}}
        )
    ):
        raise ValueError("FX evidence bundle identity or policy differs")
    submitted = require_fields(proposal, {*_BINDING_FIELDS, "claims", "caveat_ids"})
    if any(submitted[key] != bundle[key] for key in _BINDING_FIELDS):
        raise ValueError("FX claims must bind to the committed run and policy")

    expected = _proposal(bundle)
    proposals = submitted["claims"]
    if not isinstance(proposals, list) or len(proposals) != len(expected["claims"]):
        raise ValueError("FX claims require all registered measurements and opposing observations")
    remaining = {item["evidence_id"]: item for item in expected["claims"]}
    for claim in proposals:
        fields = require_fields(claim, set(_CLAIM_FIELDS))
        match = remaining.pop(require_string(fields["evidence_id"]), None)
        if match is None or not _same_json(fields, match):
            raise ValueError("FX claim differs from its committed measurement or source")

    caveats = submitted["caveat_ids"]
    if (
        not isinstance(caveats, list)
        or len(caveats) != len(expected["caveat_ids"])
        or sorted(map(require_string, caveats)) != sorted(expected["caveat_ids"])
    ):
        raise ValueError("FX claims must include every required caveat")
    return {
        **{key: bundle[key] for key in _BINDING_FIELDS},
        "claims": deepcopy(bundle["evidence"]),
        "caveat_ids": expected["caveat_ids"],
    }
