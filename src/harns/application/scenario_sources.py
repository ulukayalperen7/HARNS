"""Bounded exact reproduction of retained financial studies without new publications."""

from dataclasses import asdict
from datetime import UTC, date, datetime, time
from hashlib import sha256
from typing import Any
from uuid import UUID

from harns.analytics.catchup import CatchUpConfig
from harns.analytics.disclosure import DisclosureReactionConfig
from harns.analytics.indicators import IndicatorConfig
from harns.analytics.technical_events import TechnicalEventConfig
from harns.analytics.trend import TrendConfig
from harns.analytics.weekday import WeekdayConfig
from harns.application.disclosure_issuer import IssuerEvidenceBinding
from harns.application.disclosure_research import ReactionAssumptions, run_disclosure_reaction
from harns.application.fx_stock_research import FxStockResearchConfig, run_fx_stock_relationship
from harns.application.issuer_transcription import import_issuer_transcription
from harns.application.research import CompletedRun, ResearchRepository, run_catchup
from harns.application.run_verification import ReproducedResearch
from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.application.technical_event_research import run_technical_events
from harns.application.verification import (
    RetainedArtifacts,
    artifact_ref,
    read_json,
    require_decimal,
    require_fields,
    require_string,
)
from harns.application.weekday_research import run_weekday
from harns.domain.calendar import MarketCalendar
from harns.domain.reference import identifier

MAX_SOURCE_BYTES = 16 * 1024 * 1024
SCENARIO_KINDS = ("catch-up", "weekday", "technical-events", "disclosure-reaction", "fx-stock")
_CONTRACTS = {
    "catch-up": (
        "sector_catchup_price_event_study",
        {"5": "3", "6": "4"},
        "descriptive_latest_vintage",
    ),
    "weekday": ("weekday_pattern_event_study", {"2": "2"}, "descriptive_latest_vintage"),
    "technical-events": ("technical_event_catalog_study", {"2": "2"}, "descriptive_latest_vintage"),
    "disclosure-reaction": (
        "disclosure_price_reaction_event_study",
        {"1": "2", "2": "2", "3": "2", "4": "3"},
        "descriptive_assumed_time_latest_vintage",
    ),
    "fx-stock": (
        "fx_stock_descriptive_relationship",
        {"1": "1"},
        "descriptive_assumed_latest_vintage",
    ),
}


def _integer(value: object) -> int:
    if type(value) is not int:
        raise ValueError("scenario parameter requires an integer")
    return value


def _array(value: object) -> list[Any]:
    if not isinstance(value, list):
        raise ValueError("scenario parameter requires an array")
    return value


def _integers(value: object) -> tuple[int, ...]:
    return tuple(_integer(item) for item in _array(value))


def _day(value: object) -> date:
    return date.fromisoformat(require_string(value))


def _instant(value: object) -> datetime:
    result = datetime.fromisoformat(require_string(value))
    if result.tzinfo is None or result.utcoffset() is None:
        raise ValueError("scenario cutoff requires an aware instant")
    return result


def _clock(value: object) -> time | None:
    return time.fromisoformat(require_string(value)) if value is not None else None


def _bounded_ref(value: object) -> ArtifactRef:
    ref = artifact_ref(value)
    if ref.size > MAX_SOURCE_BYTES:
        raise ValueError("scenario source size limit")
    return ref


def _payload(ref: ArtifactRef, artifacts: ArtifactStore) -> bytes:
    ref = _bounded_ref(asdict(ref))
    payload = artifacts.read(ref)
    if len(payload) != ref.size or sha256(payload).hexdigest() != ref.digest:
        raise ValueError("scenario source integrity mismatch")
    return payload


def parse_technical_parameters(value: object) -> TechnicalEventConfig:
    p = require_fields(
        value,
        {
            "start",
            "split",
            "as_of",
            "indicators",
            "trend",
            "horizons",
            "high_volume_ratio",
            "min_sample",
            "persistence",
        },
    )
    indicator_ints = {
        "bb_period",
        "rsi_period",
        "atr_period",
        "volume_period",
        "conversion_period",
        "base_period",
        "span_period",
        "cloud_shift",
    }
    indicator_decimals = {"bb_multiplier", "supertrend_multiplier"}
    raw_indicators = require_fields(p["indicators"], indicator_ints | indicator_decimals)
    indicators: dict[str, Any] = {name: _integer(raw_indicators[name]) for name in indicator_ints}
    indicators.update({name: require_decimal(raw_indicators[name]) for name in indicator_decimals})
    trend_ints = {
        "kama_period",
        "kama_fast",
        "kama_slow",
        "macd_fast",
        "macd_slow",
        "macd_signal",
        "pivot_left",
        "pivot_right",
    }
    raw_trend = require_fields(p["trend"], trend_ints | {"sma_periods", "ema_periods"})
    trend: dict[str, Any] = {name: _integer(raw_trend[name]) for name in trend_ints}
    trend.update(
        sma_periods=_integers(raw_trend["sma_periods"]),
        ema_periods=_integers(raw_trend["ema_periods"]),
    )
    return TechnicalEventConfig(
        _day(p["start"]),
        _day(p["split"]),
        _day(p["as_of"]),
        IndicatorConfig(**indicators),
        TrendConfig(**trend),
        _integers(p["horizons"]),
        require_decimal(p["high_volume_ratio"]),
        _integer(p["min_sample"]),
        _integer(p["persistence"]),
    )


def _disclosure_flags(report: dict[str, Any]) -> tuple[bool, bool, list[Any]]:
    compare = report.get("issuer_period_changes_requested", False)
    summary = report.get("horizon_summaries_requested", False)
    if ("issuer_period_changes_requested" in report and compare is not True) or (
        "horizon_summaries_requested" in report and summary is not True
    ):
        raise ValueError("scenario disclosure feature flag must be true when present")
    bindings = _array(report.get("issuer_evidence", []))
    if "issuer_evidence" in report and not bindings:
        raise ValueError("scenario issuer attachment array must be nonempty")
    if compare and not bindings:
        raise ValueError("scenario issuer comparisons require attachments")
    expected = "4" if summary else "3" if compare else "2" if bindings else "1"
    if report["workflow_version"] != expected:
        raise ValueError("scenario disclosure flags differ from workflow version")
    for raw in bindings:
        required = {
            "disclosure_id",
            "issuer_ref",
            "binding_verified",
            "point_in_time_eligible",
            "assumed_available_at",
            "availability_basis",
            "transcription",
            "metric_report_ref",
            "sources",
            "status",
            "exclusion_reason",
            "report",
        }
        item = require_fields(raw, required | ({"period_changes"} if compare else set()))
        _integer(item["disclosure_id"])
        require_string(item["issuer_ref"])
        _instant(item["assumed_available_at"])
        _bounded_ref(item["transcription"])
        _bounded_ref(item["metric_report_ref"])
    return compare, summary, bindings


def _configuration(kind: str, report: dict[str, Any]) -> Any:
    value = report.get("parameters")
    if kind == "catch-up":
        split = report["workflow_version"] == "6"
        p = require_fields(
            value,
            {
                "start",
                "as_of",
                "lookback",
                "horizons",
                "lag_threshold",
                "sector_strength_min",
                "reference",
            }
            | ({"split"} if split else set()),
        )
        config = CatchUpConfig(
            _day(p["start"]),
            _day(p["as_of"]),
            _integer(p["lookback"]),
            _integers(p["horizons"]),
            require_decimal(p["lag_threshold"]),
            require_decimal(p["sector_strength_min"]),
            require_string(p["reference"]),
        )
        if split and not config.start < _day(p["split"]) <= config.as_of:
            raise ValueError("scenario catch-up split outside study")
        return config
    if kind == "weekday":
        p = require_fields(value, {"start", "split", "as_of", "per_side_cost_bps"})
        return WeekdayConfig(
            _day(p["start"]),
            _day(p["split"]),
            _day(p["as_of"]),
            require_decimal(p["per_side_cost_bps"]),
        )
    if kind == "technical-events":
        if report.get("indicator_version") != "1" or report.get("trend_version") != "1":
            raise ValueError("unsupported scenario indicator or trend version")
        return parse_technical_parameters(value)
    if kind == "disclosure-reaction":
        p = require_fields(value, {"symbol", "benchmark", "peers", "as_of", "horizons"})
        _disclosure_flags(report)
        assumptions = report.get("assumptions")
        if report["mode"] == "strict":
            if assumptions is not None:
                raise ValueError("strict scenario cannot have descriptive assumptions")
        else:
            _assumptions(assumptions)
        refs = _array(report.get("disclosures"))
        if not refs:
            raise ValueError("scenario disclosure sources required")
        for item in refs:
            if not isinstance(item, dict):
                raise ValueError("scenario disclosure source object required")
            _bounded_ref(item.get("evidence"))
        return DisclosureReactionConfig(
            require_string(p["symbol"]),
            require_string(p["benchmark"]),
            tuple(require_string(item) for item in _array(p["peers"])),
            _instant(p["as_of"]),
            _integers(p["horizons"]),
        )
    p = require_fields(
        value,
        {
            "start",
            "as_of",
            "currency",
            "minimum_pairs",
            "assumed_full_close_time",
            "assumed_half_close_time",
        },
    )
    fx_config = FxStockResearchConfig(
        _day(p["start"]),
        _instant(p["as_of"]),
        require_string(p["currency"]),
        _integer(p["minimum_pairs"]),
        _clock(p["assumed_full_close_time"]),
        _clock(p["assumed_half_close_time"]),
    )
    clocks = (fx_config.assumed_full_close_time, fx_config.assumed_half_close_time)
    if (report["mode"] == "strict" and any(c is not None for c in clocks)) or (
        report["mode"] != "strict" and any(c is None for c in clocks)
    ):
        raise ValueError("scenario FX close assumptions differ from mode")
    _bounded_ref(report.get("macro_context"))
    return fx_config


def _assumptions(value: object) -> ReactionAssumptions:
    p = require_fields(value, {"publication_timezone", "full_close", "half_close"})
    full, half = _clock(p["full_close"]), _clock(p["half_close"])
    if full is None or half is None:
        raise ValueError("scenario disclosure close assumptions required")
    return ReactionAssumptions(require_string(p["publication_timezone"]), full, half)


def read_scenario_source(
    kind: str,
    source_run_id: UUID,
    as_of: date | datetime,
    descriptive: bool,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    *,
    calendar: MarketCalendar,
) -> tuple[CompletedRun, dict[str, Any]]:
    if kind not in SCENARIO_KINDS or type(descriptive) is not bool:
        raise ValueError("unsupported scenario kind or mode")
    identifier(source_run_id)
    daily = kind in {"catch-up", "weekday", "technical-events"}
    if daily and type(as_of) is not date:
        raise ValueError("daily scenario requires an exact date cutoff")
    if not daily and (
        not isinstance(as_of, datetime) or as_of.tzinfo is None or as_of.utcoffset() is None
    ):
        raise ValueError("scenario requires an exact aware instant cutoff")
    source = repository.get_run(source_run_id)
    if (
        source.run_id != source_run_id
        or not 1 <= len(source.snapshot_ids) <= 64
        or len(set(source.snapshot_ids)) != len(source.snapshot_ids)
    ):
        raise ValueError("scenario source identity or snapshots differ")
    for identity in source.snapshot_ids:
        identifier(identity)
        snapshot = repository.get_snapshot(identity)
        if snapshot.snapshot_id != identity:
            raise ValueError("scenario source snapshot identity mismatch")
        _bounded_ref(asdict(snapshot.capture))
        if snapshot.prices is not None:
            _bounded_ref(asdict(snapshot.prices))
    if kind in {"weekday", "technical-events", "fx-stock"} and len(source.snapshot_ids) != 1:
        raise ValueError("single-stock scenario requires exactly one snapshot")
    value = read_json(_payload(source.report, artifacts))
    if not isinstance(value, dict):
        raise ValueError("scenario source report object required")
    report: dict[str, Any] = value
    workflow, versions, mode = _CONTRACTS[kind]
    if (
        report.get("workflow") != workflow
        or not isinstance(report.get("workflow_version"), str)
        or versions.get(report["workflow_version"]) != report.get("calculation_version")
    ):
        raise ValueError("unsupported scenario workflow or version")
    if report.get("snapshot_ids") != list(map(str, source.snapshot_ids)):
        raise ValueError("scenario source snapshot mismatch")
    if report.get("mode") != (mode if descriptive else "strict"):
        raise ValueError("scenario source mode mismatch")
    config = _configuration(kind, report)
    cutoff = config.as_of
    if daily:
        if cutoff != as_of:
            raise ValueError("scenario source cutoff mismatch")
    else:
        assert isinstance(as_of, datetime)
        if cutoff.astimezone(UTC) != as_of.astimezone(UTC):
            raise ValueError("scenario source cutoff mismatch")
    _scenario_calendar(calendar, report)
    return source, report


def _issuer_bindings(
    report: dict[str, Any], artifacts: ArtifactStore
) -> tuple[IssuerEvidenceBinding, ...]:
    _, _, raw_bindings = _disclosure_flags(report)
    result = []
    for raw in raw_bindings:
        transcription = artifact_ref(raw["transcription"])
        metrics = artifact_ref(raw["metric_report_ref"])
        packet = read_json(_payload(metrics, artifacts))
        if not isinstance(packet, dict):
            raise ValueError("scenario issuer metric packet required")
        source_refs = tuple(
            artifact_ref(require_fields(item, {"url", "artifact"})["artifact"])
            for item in _array(packet.get("sources"))
        )
        imported = import_issuer_transcription(
            _payload(transcription, artifacts),
            tuple(_payload(ref, artifacts) for ref in source_refs),
            RetainedArtifacts(artifacts),
        )
        if imported.transcription != transcription or imported.publication.report != metrics:
            raise ValueError("scenario issuer transcription reproduction mismatch")
        result.append(
            IssuerEvidenceBinding(
                _integer(raw["disclosure_id"]),
                require_string(raw["issuer_ref"]),
                _instant(raw["assumed_available_at"]),
                canonical_json(imported.to_dict()),
            )
        )
    return tuple(result)


def _scenario_calendar(calendar: MarketCalendar, report: dict[str, Any]) -> MarketCalendar:
    stored = report.get("calendar")
    if not isinstance(stored, dict):
        raise ValueError("scenario source calendar mismatch")
    try:
        return calendar.recorded_version(
            {key: stored.get(key) for key in ("calendar_id", "digest")}
        )
    except ValueError:
        raise ValueError("scenario source calendar mismatch") from None


def reproduce_scenario_source(
    kind: str,
    source_run_id: UUID,
    as_of: date | datetime,
    descriptive: bool,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    *,
    calendar: MarketCalendar,
) -> tuple[CompletedRun, dict[str, Any]]:
    source, report = read_scenario_source(
        kind, source_run_id, as_of, descriptive, artifacts, repository, calendar=calendar
    )
    calendar = _scenario_calendar(calendar, report)
    config = _configuration(kind, report)
    for identity in source.snapshot_ids:
        snapshot = repository.get_snapshot(identity)
        _payload(snapshot.capture, artifacts)
        if snapshot.prices is not None:
            _payload(snapshot.prices, artifacts)
    guard = ReproducedResearch(repository, source)
    retained = RetainedArtifacts(artifacts)
    if kind == "catch-up":
        split = _day(report["parameters"]["split"]) if report["workflow_version"] == "6" else None
        run_catchup(
            source.attempt_id,
            source.snapshot_ids,
            config,
            retained,
            guard,
            calendar=calendar,
            descriptive=descriptive,
            split=split,
        )
    elif kind == "weekday":
        run_weekday(
            source.attempt_id,
            source.snapshot_ids[0],
            config,
            retained,
            guard,
            calendar=calendar,
            descriptive=descriptive,
        )
    elif kind == "technical-events":
        run_technical_events(
            source.attempt_id,
            source.snapshot_ids[0],
            config,
            retained,
            guard,
            calendar=calendar,
            descriptive=descriptive,
        )
    elif kind == "disclosure-reaction":
        compare, summary, _ = _disclosure_flags(report)
        refs = tuple(artifact_ref(item["evidence"]) for item in report["disclosures"])
        run_disclosure_reaction(
            source.attempt_id,
            source.snapshot_ids,
            refs,
            config,
            retained,
            guard,
            calendar=calendar,
            descriptive=descriptive,
            assumptions=_assumptions(report["assumptions"]) if descriptive else None,
            issuer_evidence=_issuer_bindings(report, artifacts),
            compare_issuer_periods=compare,
            include_summary=summary,
        )
    else:
        run_fx_stock_relationship(
            source.attempt_id,
            source.snapshot_ids[0],
            artifact_ref(report["macro_context"]),
            config,
            retained,
            guard,
            calendar=calendar,
            descriptive=descriptive,
        )
    if not guard.verified:
        raise ValueError("scenario reproduction was not verified")
    return source, report
