"""Retained CPI selection with explicit unverified per-month availability assumptions."""

from calendar import monthrange
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime, tzinfo
from decimal import localcontext
from typing import Any
from zoneinfo import ZoneInfo

from harns.application.inflation import load_cbrt_cpi
from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.application.verification import (
    RetainedArtifacts,
    artifact_ref,
    read_json,
    require_fields,
    require_string,
    retain_verified,
)
from harns.domain.reference import calendar_date, instant

MAX_INDEX_BYTES = 8 * 1024 * 1024
_ZONE = ZoneInfo("Europe/Istanbul")


def _in_zone(value: datetime, zone: tzinfo) -> datetime:
    try:
        return value.astimezone(zone)
    except OverflowError as error:
        raise ValueError("CPI timestamp exceeds supported date range") from error


@dataclass(frozen=True)
class InflationContextConfig:
    start_month: date
    as_of: datetime
    max_age_days: int

    def __post_init__(self) -> None:
        calendar_date(self.start_month)
        instant(self.as_of)
        object.__setattr__(self, "as_of", _in_zone(self.as_of, UTC))
        if self.start_month.day != 1 or self.start_month > _in_zone(self.as_of, _ZONE).date():
            raise ValueError("start_month requires a first-day month at or before cutoff")
        if type(self.max_age_days) is not int or self.max_age_days < 1:
            raise ValueError("max_age_days requires a positive integer")


@dataclass(frozen=True)
class InflationContextPublication:
    report: ArtifactRef
    selected_count: int
    excluded_count: int


def build_inflation_context(
    index: bytes,
    config: InflationContextConfig,
    artifacts: ArtifactStore,
    *,
    descriptive: bool = False,
) -> InflationContextPublication:
    if not index or len(index) > MAX_INDEX_BYTES:
        raise ValueError("CPI index size limit")
    fields = require_fields(read_json(index), {"schema_version", "manifest", "availability"})
    if fields["schema_version"] != "1" or not isinstance(fields["availability"], list):
        raise ValueError("unsupported CPI availability index")
    imported, history = load_cbrt_cpi(
        canonical_json(fields["manifest"]), RetainedArtifacts(artifacts)
    )
    months = {item.observation_month for item in history.observations}
    bindings: dict[date, datetime | None] = {}
    for raw in fields["availability"]:
        item = require_fields(raw, {"observation_month", "assumed_available_at"})
        text = require_string(item["observation_month"])
        month = date.fromisoformat(text)
        if month.isoformat() != text or month not in months or month in bindings:
            raise ValueError("availability requires distinct source observation months")
        assumed = item["assumed_available_at"]
        at = datetime.fromisoformat(require_string(assumed)) if assumed is not None else None
        if at is not None:
            instant(at)
            at = _in_zone(at, UTC)
        bindings[month] = at
    observations: list[dict[str, object]] = []
    excluded = []
    for value in history.observations:
        month = value.observation_month
        at = bindings.get(month)
        end = date(month.year, month.month, monthrange(month.year, month.month)[1])
        reason = None
        if not descriptive:
            reason = "historical_inflation_eligibility_unverified"
        elif month < config.start_month:
            reason = "observation_before_window"
        elif at is None:
            reason = "availability_unknown"
        elif _in_zone(at, _ZONE).date() <= end:
            reason = "observation_month_not_complete_at_assumed_availability"
        elif at > config.as_of:
            reason = "assumed_availability_after_cutoff"
        if reason is not None:
            excluded.append({"observation_month": month.isoformat(), "reason": reason})
        else:
            assert at is not None
            observations.append(
                asdict(value)
                | {
                    "observation_month": month.isoformat(),
                    "assumed_available_at": at.isoformat(),
                    "period_end": end.isoformat(),
                    "availability_basis": "explicit_assumption_unverified",
                }
            )
    active = observations[-1] if observations else None
    blocked = []
    age = None
    if active is None:
        blocked.append("no_available_inflation_observation")
    else:
        age = (
            _in_zone(config.as_of, _ZONE).date()
            - date.fromisoformat(require_string(active["period_end"]))
        ).days
        if age > config.max_age_days:
            blocked.append("latest_available_observation_stale")
            active = None
    source_index = retain_verified(index, artifacts)
    report = {
        "schema_version": "1",
        "workflow": "retained_inflation_context",
        "workflow_version": "1",
        "mode": "descriptive_assumed_latest_vintage" if descriptive else "strict",
        "parameters": {
            "start_month": config.start_month.isoformat(),
            "as_of": config.as_of.isoformat(),
            "max_age_days": config.max_age_days,
        },
        "source_index": asdict(source_index),
        "source_import": imported.to_dict(),
        "publisher": "CBRT",
        "statistical_origin": "TURKSTAT",
        "unit": "percent_change",
        "heading_label": history.heading_label,
        "table_summary_label": history.table_summary_label,
        "base_label_mismatch": history.base_label_mismatch,
        "point_in_time_eligible": False,
        "published_at": None,
        "known_at": None,
        "observations": observations,
        "active": active,
        "latest_observation_age_days": age,
        "excluded": excluded,
        "blocked_reasons": blocked,
        "analytical_state": "ANALYSIS_UNSAFE" if blocked else "INVESTIGATE",
        "warnings": [
            "captured_CPI_vintage_and_source_authenticity_unverified",
            "explicit_assumed_availability_not_evidenced_release_or_known_at",
            "observation_month_and_retrieval_time_do_not_establish_availability",
            "reported_percentage_changes_not_index_levels_or_causal_stock_effects",
        ]
        + (["source_base_label_mismatch"] if history.base_label_mismatch else []),
    }
    with localcontext() as context:
        context.capitals = 1
        ref = retain_verified(canonical_json(report), artifacts)
    return InflationContextPublication(ref, len(observations), len(excluded))


def load_inflation_context(ref: ArtifactRef, artifacts: ArtifactStore) -> dict[str, Any]:
    ref = artifact_ref(asdict(ref))
    if ref.size > 16 * 1024 * 1024:
        raise ValueError("CPI context report size limit")
    report = read_json(artifacts.read(ref))
    if (
        not isinstance(report, dict)
        or report.get("workflow") != "retained_inflation_context"
        or report.get("schema_version") != "1"
        or report.get("workflow_version") != "1"
    ):
        raise ValueError("unsupported CPI context report")
    parameters = require_fields(report.get("parameters"), {"start_month", "as_of", "max_age_days"})
    age = parameters["max_age_days"]
    if type(age) is not int:
        raise ValueError("CPI context age requires an integer")
    config = InflationContextConfig(
        date.fromisoformat(require_string(parameters["start_month"])),
        datetime.fromisoformat(require_string(parameters["as_of"])),
        age,
    )
    mode = require_string(report.get("mode"))
    if mode not in {"strict", "descriptive_assumed_latest_vintage"}:
        raise ValueError("unsupported CPI context mode")
    index_ref = artifact_ref(report.get("source_index"))
    if index_ref.size > MAX_INDEX_BYTES:
        raise ValueError("CPI index size limit")
    result = build_inflation_context(
        artifacts.read(index_ref),
        config,
        RetainedArtifacts(artifacts),
        descriptive=mode == "descriptive_assumed_latest_vintage",
    )
    if result.report != ref:
        raise ValueError("CPI context differs from reproduced sources")
    return report
