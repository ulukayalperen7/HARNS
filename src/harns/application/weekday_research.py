"""Quality-gated weekday measurement over one immutable snapshot, without providers."""

import json
from dataclasses import asdict
from datetime import date, datetime, timedelta
from uuid import UUID, uuid4

from harns.analytics.weekday import WeekdayConfig, analyze_weekday
from harns.application.research import CompletedRun, ResearchRepository
from harns.application.snapshots import ArtifactStore, canonical_json
from harns.data.validation import Diagnostic, validate
from harns.domain.calendar import CalendarCoverageError, MarketCalendar
from harns.domain.prices import BASIS, PriceRequest
from harns.storage.prices import decode_prices


def run_weekday(
    attempt_id: UUID,
    snapshot_id: UUID,
    config: WeekdayConfig,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    *,
    calendar: MarketCalendar,
    descriptive: bool = False,
) -> CompletedRun:
    snapshot = repository.get_snapshot(snapshot_id)
    details = json.loads(snapshot.details_json)
    stages = ["QUESTION_VALIDATED", "SNAPSHOTS_LOADED", "DATA_QUALITY_CHECKED"]
    blocked = []
    if snapshot.prices is None:
        blocked.append("rejected_price_snapshot")
    if not descriptive and not snapshot.point_in_time_eligible:
        blocked.append("point_in_time_eligibility_unverified")
    if details.get("venue") != calendar.venue or details.get("timezone") != calendar.timezone:
        blocked.append("calendar_venue_or_timezone_mismatch")
    if (
        details.get("dataset_type") != "daily_prices"
        or details.get("interval") != "1d"
        or details.get("basis") != BASIS
        or details.get("price_unit") not in {"quote-per-share", "index-points"}
        or not details.get("currency")
        or details.get("quote_asset") != details.get("currency")
    ):
        blocked.append("incompatible_price_semantics")

    source_start = date.fromisoformat(details["start"])
    if not calendar.coverage.contains(config.start) or not calendar.coverage.contains(config.as_of):
        raise CalendarCoverageError("study dates outside calendar coverage")
    warmup = max(calendar.coverage.start, config.start - timedelta(days=7))
    sessions = calendar.sessions(min(source_start, warmup), config.as_of + timedelta(days=1))
    calendar_ref = artifacts.put(canonical_json(calendar.to_dict()))
    artifacts.read(calendar_ref)
    expected = frozenset(sessions)
    prices = {}
    diagnostics: tuple[Diagnostic, ...] = ()
    if snapshot.prices is not None:
        bars = decode_prices(artifacts.read(snapshot.prices))
        if len(bars) != snapshot.row_count or any(
            bar.instrument_id != snapshot.instrument_id for bar in bars
        ):
            raise ValueError("snapshot price identity/count mismatch")
        if len({bar.session_date for bar in bars}) != len(bars):
            raise ValueError("duplicate snapshot sessions")
        observed = tuple(bar for bar in bars if bar.session_date <= config.as_of)
        if any(
            (bar.timezone, bar.currency, bar.basis, bar.price_unit)
            != (details["timezone"], details["currency"], details["basis"], details["price_unit"])
            for bar in observed
        ):
            blocked.append("bar_manifest_semantics_mismatch")
        request = PriceRequest(
            snapshot.instrument_id,
            source_start,
            date.fromisoformat(details["end_exclusive"]),
            details["interval"],
            details["basis"],
        )
        diagnostics = validate(
            observed,
            request,
            details["currency"],
            datetime.fromisoformat(details["fetched_at"]),
            expected,
        )
        if any(item.severity == "error" for item in diagnostics):
            blocked.append("invalid_price_data")
        prices = {bar.session_date: bar.close for bar in observed}
    observed_dates = frozenset(prices)
    unexpected = sorted(observed_dates - expected)
    if unexpected:
        blocked.append("unexpected_session_labels")
    measurements = None
    warnings = [
        "exceptional_closures_unverified",
        "session_close_and_publication_time_unverified",
        "latest_vintage_not_point_in_time",
        "instrument_identity_requires_source_verification",
    ]
    if details.get("derivation"):
        warnings.append("explicit_missing_ohlc_quarantine")
    if not blocked:
        result = analyze_weekday(prices, sessions, config)
        measurements = asdict(result)
        warnings.extend(result.warnings)
        stages.extend(("ANALYSIS_EXECUTED", "HISTORICAL_EVALUATION_EXECUTED"))
    stages.extend(("EVIDENCE_ASSEMBLED", "RISK_REVIEWED", "CLOSED"))
    report = {
        "workflow": "weekday_pattern_event_study",
        "workflow_version": "1",
        "calculation_version": "1",
        "decimal_precision": 28,
        "mode": "descriptive_latest_vintage" if descriptive else "strict",
        "snapshot_ids": [str(snapshot_id)],
        "symbol": snapshot.symbol,
        "parameters": asdict(config),
        "return_unit": "fraction",
        "selection": "strict_negative_Mon_Tue_Wed_close_returns",
        "outcome": "Friday_close_over_Wednesday_close_minus_one",
        "cost_policy": "hypothetical_per_side_proportional_close_cost_sensitivity",
        "session_policy": "official_annual_scheduled_sessions",
        "calendar": {
            "calendar_id": calendar.calendar_id,
            "digest": calendar.digest,
            "artifact": asdict(calendar_ref),
        },
        "calendar_coverage": {
            "start": sessions[0] if sessions else None,
            "end": sessions[-1] if sessions else None,
            "source_rejected": snapshot.prices is None,
            "missing_sessions": sorted(expected - observed_dates) if snapshot.prices else None,
            "unexpected_sessions": unexpected,
        },
        "assessment": "BLOCKED_BY_DATA_QUALITY" if blocked else "INCONCLUSIVE",
        "analytical_state": "ANALYSIS_UNSAFE" if blocked else "INVESTIGATE",
        "blocked_reasons": blocked,
        "quality_diagnostics": [asdict(item) for item in diagnostics],
        "stages": stages,
        "measurements": measurements,
        "warnings": warnings,
        "source_quality": {
            key: details.get(key)
            for key in (
                "provider",
                "source",
                "venue",
                "quote_asset",
                "currency",
                "basis",
                "timezone",
                "price_unit",
                "interval",
                "adapter_version",
                "library_version",
                "normalization_version",
                "validation_version",
                "start",
                "end_exclusive",
                "derivation",
                "point_in_time_eligible",
            )
        },
        "skipped_stages": {
            "AI_EXPLANATION": "deterministic_slice",
            "HUMAN_REVIEW": "not_implemented",
        },
    }
    ref = artifacts.put(canonical_json(report))
    artifacts.read(ref)
    return repository.save_run(CompletedRun(uuid4(), attempt_id, (snapshot_id,), ref))
