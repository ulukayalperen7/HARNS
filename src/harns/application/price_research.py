"""Shared quality policy for pinned single-series daily price research."""

import json
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from uuid import UUID

from harns.application.snapshots import (
    ArtifactRef,
    ArtifactStore,
    SnapshotManifest,
    SnapshotRepository,
    canonical_json,
)
from harns.application.verification import artifact_ref, read_json, require_fields, require_string
from harns.data.validation import Diagnostic, validate
from harns.domain.calendar import (
    CalendarCoverageError,
    CalendarSource,
    MarketCalendar,
    SessionHours,
)
from harns.domain.prices import BASIS, PriceBar, PriceRequest
from harns.domain.reference import DateRange
from harns.storage.prices import decode_prices


@dataclass(frozen=True)
class PriceResearchInput:
    snapshot: SnapshotManifest
    bars: tuple[PriceBar, ...]
    sessions: tuple[date, ...]
    calendar_ref: ArtifactRef
    coverage: dict[str, object]
    source_quality: dict[str, object]
    diagnostics: tuple[Diagnostic, ...]
    blocked: tuple[str, ...]
    warnings: tuple[str, ...]


def read_retained_calendar(artifacts: ArtifactStore, reference: object) -> MarketCalendar:
    ref = artifact_ref(reference)
    if ref.size > 65536:
        raise ValueError("retained calendar size limit")
    payload = artifacts.read(ref)
    calendar = parse_retained_calendar(read_json(payload), ref.digest)
    if len(payload) != ref.size or canonical_json(calendar.to_dict()) != payload:
        raise ValueError("retained calendar differs from pinned artifact")
    return calendar


def parse_retained_calendar(value: object, digest: str) -> MarketCalendar:
    if not isinstance(value, dict):
        raise ValueError("retained calendar object required")

    def dates(key: str) -> frozenset[date]:
        days = value.get(key)
        if not isinstance(days, list):
            raise ValueError("retained calendar dates require a list")
        return frozenset(date.fromisoformat(require_string(day)) for day in days)

    def calendar_source(item: object) -> CalendarSource:
        source = require_fields(item, {"year", "url", "digest"})
        year = source["year"]
        if type(year) is not int:
            raise ValueError("retained calendar source year requires an integer")
        return CalendarSource(year, require_string(source["url"]), require_string(source["digest"]))

    raw_sources = value.get("sources")
    exceptional_sources = value.get("exceptional_sources", [])
    weekdays = value.get("weekdays", list(range(5)))
    if not (
        isinstance(raw_sources, list)
        and isinstance(exceptional_sources, list)
        and isinstance(weekdays, list)
    ):
        raise ValueError("retained calendar rules require lists")
    hours = None
    if "scheduled_session_hours" in value:
        clock = require_fields(
            value["scheduled_session_hours"],
            {"effective_from", "opens", "closes", "half_day_close", "source"},
        )
        hours = SessionHours(
            date.fromisoformat(require_string(clock["effective_from"])),
            time.fromisoformat(require_string(clock["opens"])),
            time.fromisoformat(require_string(clock["closes"])),
            time.fromisoformat(require_string(clock["half_day_close"])),
            calendar_source(clock["source"]),
        )
    calendar = MarketCalendar(
        require_string(value.get("calendar_id")),
        require_string(value.get("venue")),
        require_string(value.get("timezone")),
        DateRange(
            date.fromisoformat(require_string(value.get("start"))),
            date.fromisoformat(require_string(value.get("end_exclusive"))),
        ),
        dates("closed_days"),
        dates("half_days"),
        tuple(map(calendar_source, raw_sources)),
        frozenset(weekdays),
        dates("exceptional_closures") if "exceptional_closures" in value else frozenset(),
        tuple(map(calendar_source, exceptional_sources)),
        hours,
    )
    if calendar.digest != digest or canonical_json(calendar.to_dict()) != canonical_json(value):
        raise ValueError("retained calendar differs from its pinned digest")
    return calendar


def read_snapshot_bars(
    snapshot: SnapshotManifest, artifacts: ArtifactStore
) -> tuple[PriceBar, ...]:
    if snapshot.prices is None:
        return ()
    bars = decode_prices(artifacts.read(snapshot.prices))
    if len(bars) != snapshot.row_count or any(
        bar.instrument_id != snapshot.instrument_id for bar in bars
    ):
        raise ValueError("snapshot price identity/count mismatch")
    if len({bar.session_date for bar in bars}) != len(bars):
        raise ValueError("duplicate snapshot sessions")
    return bars


def load_price_research(
    snapshot_id: UUID,
    start: date,
    as_of: date,
    artifacts: ArtifactStore,
    repository: SnapshotRepository,
    *,
    calendar: MarketCalendar,
    descriptive: bool,
) -> PriceResearchInput:
    snapshot = repository.get_snapshot(snapshot_id)
    details = json.loads(snapshot.details_json)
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
    if not calendar.coverage.contains(start) or not calendar.coverage.contains(as_of):
        raise CalendarCoverageError("study dates outside calendar coverage")
    # Preserve archived warm-up and the prior-week close needed by weekday research.
    warmup = max(calendar.coverage.start, start - timedelta(days=7))
    sessions = calendar.sessions(min(source_start, warmup), as_of + timedelta(days=1))
    calendar_ref = artifacts.put(canonical_json(calendar.to_dict()))
    artifacts.read(calendar_ref)
    expected = frozenset(sessions)
    observed: tuple[PriceBar, ...] = ()
    diagnostics: tuple[Diagnostic, ...] = ()
    if snapshot.prices is not None:
        observed = tuple(
            bar for bar in read_snapshot_bars(snapshot, artifacts) if bar.session_date <= as_of
        )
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
    observed_dates = frozenset(bar.session_date for bar in observed)
    unexpected = sorted(observed_dates - expected)
    if unexpected:
        blocked.append("unexpected_session_labels")
    warnings = [
        "exceptional_closures_unverified",
        "session_close_and_publication_time_unverified",
        "latest_vintage_not_point_in_time",
        "instrument_identity_requires_source_verification",
    ]
    derivation = details.get("derivation")
    if derivation:
        if derivation.get("kind") == "cross_checked_session_supplement":
            artifacts.read(artifact_ref(derivation["primary_capture"]))
            artifacts.read(artifact_ref(derivation["crosscheck_capture"]))
            warnings.append("cross_checked_session_supplement")
        else:
            warnings.append("explicit_missing_ohlc_quarantine")
    coverage: dict[str, object] = {
        "start": sessions[0] if sessions else None,
        "end": sessions[-1] if sessions else None,
        "source_rejected": snapshot.prices is None,
        "missing_sessions": sorted(expected - observed_dates) if snapshot.prices else None,
        "unexpected_sessions": unexpected,
    }
    quality = {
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
    }
    return PriceResearchInput(
        snapshot,
        observed,
        sessions,
        calendar_ref,
        coverage,
        quality,
        diagnostics,
        tuple(blocked),
        tuple(warnings),
    )
