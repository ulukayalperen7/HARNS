"""Same-cutoff macro evidence composition, separate from strategy rules and causality."""

from dataclasses import asdict, dataclass
from datetime import date, datetime
from decimal import localcontext
from typing import Any
from zoneinfo import ZoneInfo

from harns.application.inflation_context import load_inflation_context
from harns.application.macro_context import load_macro_context
from harns.application.policy_context import load_policy_context
from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.application.verification import (
    RetainedArtifacts,
    artifact_ref,
    read_json,
    require_fields,
    retain_verified,
)


@dataclass(frozen=True)
class MacroBundlePublication:
    report: ArtifactRef
    available_count: int
    unavailable_count: int


def build_macro_bundle(
    fx_ref: ArtifactRef,
    policy_ref: ArtifactRef,
    inflation_ref: ArtifactRef,
    max_fx_age_days: int,
    artifacts: ArtifactStore,
) -> MacroBundlePublication:
    if type(max_fx_age_days) is not int or max_fx_age_days < 1:
        raise ValueError("max_fx_age_days requires a positive integer")
    for ref in (fx_ref, policy_ref, inflation_ref):
        artifact_ref(asdict(ref))
        if ref.size > 16 * 1024 * 1024:
            raise ValueError("macro context size limit")
    try:
        return _build(fx_ref, policy_ref, inflation_ref, max_fx_age_days, artifacts)
    except OverflowError as error:
        raise ValueError("macro context timestamp exceeds supported date range") from error


def _build(
    fx_ref: ArtifactRef,
    policy_ref: ArtifactRef,
    inflation_ref: ArtifactRef,
    max_fx_age_days: int,
    artifacts: ArtifactStore,
) -> MacroBundlePublication:
    retained = RetainedArtifacts(artifacts)
    fx = load_macro_context(fx_ref, retained)
    policy = load_policy_context(policy_ref, retained)
    inflation = load_inflation_context(inflation_ref, retained)
    if len({item["mode"] for item in (fx, policy, inflation)}) != 1:
        raise ValueError("macro context modes must match")
    if len({item["parameters"]["as_of"] for item in (fx, policy, inflation)}) != 1:
        raise ValueError("macro context cutoffs must match")
    if (
        fx["parameters"]["start"] != policy["parameters"]["start"]
        or fx["parameters"]["start"] != inflation["parameters"]["start_month"]
    ):
        raise ValueError("macro context start windows must match")
    cutoff = (
        datetime.fromisoformat(fx["parameters"]["as_of"])
        .astimezone(ZoneInfo("Europe/Istanbul"))
        .date()
    )
    strict = fx["mode"] == "strict"
    components: dict[str, dict[str, Any]] = {}
    for currency in ("USD", "EUR"):
        row = fx["summary"].get(currency)
        value = None
        reason: str | None = "fx_observation_unavailable"
        if row is not None and not strict:
            age = (cutoff - date.fromisoformat(row["last_date"])).days
            if age < 0:
                raise ValueError("FX observation follows the shared cutoff")
            if age > max_fx_age_days:
                reason = "fx_observation_stale"
            else:
                value = {
                    "observation_date": row["last_date"],
                    "age_days": age,
                    "buying_per_unit": row["last_forex_buying"],
                    "selling_per_unit": row["last_forex_selling"],
                }
                reason = None
        components[currency + "_TRY"] = {
            "status": "available" if value is not None else "unavailable",
            "reason": reason,
            "value": value,
            "unit": "TRY_per_one_" + currency,
            "source_context": asdict(fx_ref),
        }
    for name in ("cbrt_one_week_repo", "fed_target_range"):
        row = policy["series"].get(name)
        value = row.get("active") if row is not None and not strict else None
        components[name] = {
            "status": "available" if value is not None else "unavailable",
            "reason": None if value is not None else "policy_effective_state_unavailable",
            "value": value,
            "unit": "annual_percent",
            "source_context": asdict(policy_ref),
            "seed_missing": row["seed_missing"] if row is not None else True,
        }
    value = inflation["active"] if not strict else None
    components["CPI"] = {
        "status": "available" if value is not None else "unavailable",
        "reason": None if value is not None else "inflation_observation_unavailable",
        "source_reasons": inflation["blocked_reasons"],
        "value": value,
        "unit": "percent_change",
        "source_context": asdict(inflation_ref),
    }
    available = sum(item["status"] == "available" for item in components.values())
    report = {
        "schema_version": "1",
        "workflow": "retained_macro_evidence_bundle",
        "workflow_version": "1",
        "mode": fx["mode"],
        "parameters": {
            "start": fx["parameters"]["start"],
            "as_of": fx["parameters"]["as_of"],
            "max_fx_age_days": max_fx_age_days,
        },
        "source_contexts": {
            "fx": asdict(fx_ref),
            "policy": asdict(policy_ref),
            "inflation": asdict(inflation_ref),
        },
        "required_components": [
            "USD_TRY",
            "EUR_TRY",
            "cbrt_one_week_repo",
            "fed_target_range",
            "CPI",
        ],
        "components": components,
        "available_count": available,
        "unavailable_count": 5 - available,
        "point_in_time_eligible": False,
        "analytical_state": "INVESTIGATE" if available == 5 else "ANALYSIS_UNSAFE",
        "blocked_reasons": [
            name + ":" + item["reason"]
            for name, item in components.items()
            if item["status"] == "unavailable"
        ],
        "source_warnings": {
            "fx": fx["warnings"],
            "policy": policy["warnings"],
            "inflation": inflation["warnings"],
        },
        "warnings": [
            "source_availability_and_vintages_unverified",
            "current_context_not_full_historical_coverage_or_strategy_d",
            "policy_effective_state_persistence_not_daily_interpolation",
            "no_causal_stock_effect_or_investment_advice",
        ],
    }
    with localcontext() as context:
        context.capitals = 1
        ref = retain_verified(canonical_json(report), artifacts)
    return MacroBundlePublication(ref, available, 5 - available)


def load_macro_bundle(ref: ArtifactRef, artifacts: ArtifactStore) -> dict[str, Any]:
    ref = artifact_ref(asdict(ref))
    if ref.size > 16 * 1024 * 1024:
        raise ValueError("macro bundle size limit")
    report = read_json(artifacts.read(ref))
    if (
        not isinstance(report, dict)
        or report.get("workflow") != "retained_macro_evidence_bundle"
        or report.get("schema_version") != "1"
        or report.get("workflow_version") != "1"
    ):
        raise ValueError("unsupported macro bundle report")
    refs = require_fields(report.get("source_contexts"), {"fx", "policy", "inflation"})
    parameters = require_fields(report.get("parameters"), {"start", "as_of", "max_fx_age_days"})
    age = parameters["max_fx_age_days"]
    if type(age) is not int:
        raise ValueError("macro FX age requires an integer")
    result = build_macro_bundle(
        artifact_ref(refs["fx"]),
        artifact_ref(refs["policy"]),
        artifact_ref(refs["inflation"]),
        age,
        RetainedArtifacts(artifacts),
    )
    if result.report != ref:
        raise ValueError("macro bundle differs from reproduced source contexts")
    return report
