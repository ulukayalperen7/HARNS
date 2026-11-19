"""Retained FX context under explicit unverified source-time assumptions."""

from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime, time
from decimal import (
    ROUND_HALF_EVEN,
    Context,
    Decimal,
    DecimalException,
    DivisionByZero,
    InvalidOperation,
    Overflow,
    Underflow,
    localcontext,
)
from typing import Any
from zoneinfo import ZoneInfo

from harns.application.macro import load_cbrt_fx
from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.application.verification import (
    RetainedArtifacts,
    artifact_ref,
    read_json,
    require_fields,
    require_string,
)
from harns.domain.reference import calendar_date, instant, text

MAX_INDEX_BYTES = 8 * 1024 * 1024
_ZONE = ZoneInfo("Europe/Istanbul")


@dataclass(frozen=True)
class MacroContextConfig:
    start: date
    as_of: datetime
    assumed_fixing_time: time | None = None

    def __post_init__(self) -> None:
        calendar_date(self.start)
        instant(self.as_of)
        object.__setattr__(self, "as_of", self.as_of.astimezone(UTC))
        if self.start > self.as_of.astimezone(_ZONE).date():
            raise ValueError("macro start must not follow cutoff")
        if self.assumed_fixing_time is not None and (
            type(self.assumed_fixing_time) is not time
            or self.assumed_fixing_time.tzinfo is not None
        ):
            raise ValueError("assumed fixing clock must be a naive time")


@dataclass(frozen=True)
class MacroContextPublication:
    report: ArtifactRef
    observation_count: int
    excluded_count: int
    unavailable_count: int


def _date(value: object) -> date:
    label = require_string(value)
    result = date.fromisoformat(label)
    if result.isoformat() != label:
        raise ValueError("macro dates require ISO calendar notation")
    return result


def _assumed_at(day: date, clock: time) -> datetime:
    wall = datetime.combine(day, clock)
    first = wall.replace(tzinfo=_ZONE, fold=0)
    if (
        first.utcoffset() != wall.replace(tzinfo=_ZONE, fold=1).utcoffset()
        or first.astimezone(UTC).astimezone(_ZONE).replace(tzinfo=None) != wall
    ):
        raise ValueError("ambiguous or nonexistent assumed fixing clock")
    return first.astimezone(UTC)


def build_macro_context(
    index: bytes,
    config: MacroContextConfig,
    artifacts: ArtifactStore,
    *,
    descriptive: bool = False,
) -> MacroContextPublication:
    if descriptive != (config.assumed_fixing_time is not None):
        raise ValueError("descriptive context requires an explicit assumed fixing clock")
    if not index or len(index) > MAX_INDEX_BYTES:
        raise ValueError("macro index size limit")
    document = require_fields(read_json(index), {"schema_version", "manifests", "unavailable"})
    manifests, unavailable = document["manifests"], document["unavailable"]
    if (
        document["schema_version"] != "1"
        or not isinstance(manifests, list)
        or not isinstance(unavailable, list)
    ):
        raise ValueError("unsupported macro index")
    entries = [load_cbrt_fx(canonical_json(item), artifacts) for item in manifests]
    entries.sort(key=lambda entry: entry[0].observation_date)
    dates = {entry[0].observation_date for entry in entries}
    if len(dates) != len(entries):
        raise ValueError("select one explicit FX vintage per date")
    missing: list[dict[str, str]] = []
    seen = set(dates)
    for raw in unavailable:
        item = require_fields(raw, {"date", "reason"})
        day = _date(item["date"])
        unavailable_reason = require_string(item["reason"])
        text(unavailable_reason, "unavailable_reason")
        if day in seen:
            raise ValueError("duplicate or contradictory macro date")
        seen.add(day)
        if config.start <= day <= config.as_of.astimezone(_ZONE).date():
            missing.append({"date": day.isoformat(), "reason": unavailable_reason})
    observations: list[dict[str, object]] = []
    excluded: list[dict[str, object]] = []
    summary: dict[str, dict[str, object]] = {}
    with localcontext(
        Context(
            prec=28,
            rounding=ROUND_HALF_EVEN,
            Emin=-999999,
            Emax=999999,
            capitals=1,
            clamp=0,
            flags=[],
            traps=[
                InvalidOperation,
                DivisionByZero,
                Overflow,
                Underflow,
            ],
        )
    ):
        for imported, dataset in entries:
            record: dict[str, object] = {
                "observation_date": dataset.observation_date.isoformat(),
                "source_url": imported.source_url,
                "capture": asdict(imported.capture),
                "source_report": asdict(imported.report),
                "retrieved_at": imported.retrieved_at,
                "point_in_time_eligible": False,
            }
            reason: str | None = None
            assumed = None
            if dataset.observation_date < config.start:
                reason = "outside_requested_window"
            elif not descriptive:
                reason = "historical_fx_eligibility_unverified"
            else:
                assert config.assumed_fixing_time is not None
                assumed = _assumed_at(dataset.observation_date, config.assumed_fixing_time)
                if assumed > config.as_of:
                    reason = "assumed_source_after_cutoff"
            quotes: list[dict[str, object]] = []
            if reason is None:
                try:
                    quotes = [
                        {
                            **asdict(quote),
                            "buying_per_unit": quote.forex_buying / quote.unit,
                            "selling_per_unit": quote.forex_selling / quote.unit,
                        }
                        for quote in dataset.quotes
                    ]
                except DecimalException:
                    reason = "numeric_range_exceeded"
            record["assumed_available_at"] = assumed.isoformat() if assumed is not None else None
            if reason is not None:
                excluded.append(record | {"reason": reason})
                continue
            observations.append(record | {"quotes": quotes})
            for quote in quotes:
                currency = str(quote["currency"])
                if currency not in summary:
                    summary[currency] = {
                        "first_date": dataset.observation_date.isoformat(),
                        "first_forex_buying": quote["buying_per_unit"],
                        "first_forex_selling": quote["selling_per_unit"],
                        "observation_count": 0,
                    }
                row = summary[currency]
                row["last_date"] = dataset.observation_date.isoformat()
                row["last_forex_buying"] = quote["buying_per_unit"]
                row["last_forex_selling"] = quote["selling_per_unit"]
                count = row["observation_count"]
                assert isinstance(count, int)
                row["observation_count"] = count + 1
        for row in summary.values():
            row["change_reason"] = None
            for side in ("buying", "selling"):
                first, last = row[f"first_forex_{side}"], row[f"last_forex_{side}"]
                assert isinstance(first, Decimal) and isinstance(last, Decimal)
                if row["observation_count"] == 1:
                    row[f"forex_{side}_change"] = None
                    row["change_reason"] = "insufficient_observations"
                    continue
                try:
                    row[f"forex_{side}_change"] = last / first - 1
                except DecimalException:
                    row[f"forex_{side}_change"] = None
                    row["change_reason"] = "numeric_range_exceeded"
        source_index = artifacts.put(index)
        artifacts.read(source_index)
        report = {
            "schema_version": "1",
            "workflow": "retained_cbrt_fx_context",
            "workflow_version": "1",
            "mode": "descriptive_assumed_latest_vintage" if descriptive else "strict",
            "parameters": {
                "start": config.start.isoformat(),
                "as_of": config.as_of.isoformat(),
                "assumed_fixing_time": config.assumed_fixing_time.isoformat()
                if config.assumed_fixing_time
                else None,
            },
            "assumed_source_timezone": "Europe/Istanbul" if descriptive else None,
            "point_in_time_eligible": False,
            "source_index": asdict(source_index),
            "analytical_state": "INVESTIGATE" if observations else "ANALYSIS_UNSAFE",
            "observations": observations,
            "excluded_sources": excluded,
            "unavailable": sorted(missing, key=lambda item: item["date"]),
            "summary": summary,
            "warnings": [
                "latest_captured_fx_vintage_not_verified_historical_availability",
                "source_clock_is_an_explicit_assumption_not_known_at",
                "TRY_per_one_foreign_currency_after_explicit_unit_normalization",
                "indicative_rates_not_executable_investment_returns",
                "unavailable_requests_not_classified_as_holidays_or_filled",
                "policy_cpi_fed_and_stock_return_relationship_not_included",
            ],
        }
        payload = canonical_json(report)
    ref = artifacts.put(payload)
    artifacts.read(ref)
    return MacroContextPublication(ref, len(observations), len(excluded), len(missing))


def load_macro_context(ref: ArtifactRef, artifacts: ArtifactStore) -> dict[str, Any]:
    ref = artifact_ref(asdict(ref))
    if ref.size > 16 * 1024 * 1024:
        raise ValueError("macro context report size limit")
    report = read_json(artifacts.read(ref))
    if (
        not isinstance(report, dict)
        or report.get("schema_version") != "1"
        or report.get("workflow_version") != "1"
    ):
        raise ValueError("unsupported macro context report")
    fields = require_fields(report.get("parameters"), {"start", "as_of", "assumed_fixing_time"})
    clock = fields["assumed_fixing_time"]
    config = MacroContextConfig(
        _date(fields["start"]),
        datetime.fromisoformat(require_string(fields["as_of"])),
        time.fromisoformat(require_string(clock)) if clock is not None else None,
    )
    mode = require_string(report.get("mode"))
    if mode not in {"strict", "descriptive_assumed_latest_vintage"}:
        raise ValueError("unsupported macro context mode")
    index_ref = artifact_ref(report.get("source_index"))
    if index_ref.size > MAX_INDEX_BYTES:
        raise ValueError("macro index size limit")
    index = artifacts.read(index_ref)
    reproduced = build_macro_context(
        index,
        config,
        RetainedArtifacts(artifacts),
        descriptive=mode == "descriptive_assumed_latest_vintage",
    )
    if reproduced.report != ref:
        raise ValueError("macro report differs from reproduced retained sources")
    return report
