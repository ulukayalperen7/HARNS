"""Read and align retained daily prices for the local asset chart."""

from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal

from harns.analytics.arithmetic import financial_arithmetic
from harns.analytics.indicators import calculate_indicators
from harns.application.price_research import parse_retained_calendar, read_snapshot_bars
from harns.application.snapshots import ArtifactStore, SnapshotManifest
from harns.application.verification import artifact_ref, read_json, require_fields, require_string
from harns.data.listings import bist_directory
from harns.data.validation import validate
from harns.domain.calendar import MarketCalendar
from harns.domain.prices import BASIS, UNADJUSTED_BASIS, PriceBar, PriceRequest

_MAX_PRICE_ARTIFACT = 16 * 1024 * 1024
_MAX_CAPTURE_DAYS = 5 * 366


class AssetHistoryError(ValueError):
    """A safe diagnostic for a chart request that cannot be served."""


@dataclass(frozen=True)
class RetainedSeries:
    calendar: MarketCalendar
    calendar_origin: str
    currency: str
    price_unit: str
    volume_unit: str
    basis: str
    sessions: tuple[date, ...]
    bars: dict[date, PriceBar]

    @property
    def semantics(self) -> tuple[str, ...]:
        return (
            self.calendar.digest,
            self.calendar.venue,
            self.calendar.timezone,
            self.currency,
            self.price_unit,
            self.volume_unit,
            self.basis,
        )


def read_retained_series(
    snapshot: SnapshotManifest,
    start: date,
    as_of: date,
    artifacts: ArtifactStore,
    default_calendar: MarketCalendar,
) -> RetainedSeries:
    listing = bist_directory().resolve(snapshot.symbol)
    if snapshot.symbol not in listing.stored_symbols:
        raise AssetHistoryError("Select a retained BIST equity capture for this chart.")
    if snapshot.prices is None:
        raise AssetHistoryError("This capture has no accepted price rows.")
    if len(snapshot.details_json.encode()) > 65536:
        raise AssetHistoryError("The retained source metadata exceeds the chart limit.")
    details = read_json(snapshot.details_json.encode())
    if not isinstance(details, dict):
        raise ValueError("snapshot metadata object required")
    source_start = date.fromisoformat(require_string(details.get("start")))
    source_end = date.fromisoformat(require_string(details.get("end_exclusive")))
    if not source_start <= start <= as_of < source_end:
        raise AssetHistoryError("Choose an inclusive date range within each retained capture.")
    if (source_end - source_start).days > _MAX_CAPTURE_DAYS:
        raise AssetHistoryError("The retained capture exceeds the chart's five-year size limit.")
    currency = require_string(details.get("currency"))
    price_unit = require_string(details.get("price_unit"))
    volume_unit = require_string(details.get("volume_unit"))
    basis = require_string(details.get("basis"))
    if (
        details.get("dataset_type") != "daily_prices"
        or details.get("interval") != "1d"
        or details.get("venue") != "XIST"
        or details.get("timezone") != default_calendar.timezone
        or not currency
        or details.get("quote_asset") != currency
        or basis not in {BASIS, UNADJUSTED_BASIS}
        or price_unit != "quote-per-share"
        or volume_unit != "shares"
    ):
        raise AssetHistoryError("This chart requires compatible BIST daily equity prices.")
    pinned = details.get("calendar")
    calendar = default_calendar
    if pinned is not None:
        envelope = require_fields(pinned, {"document", "digest"})
        calendar = parse_retained_calendar(envelope["document"], require_string(envelope["digest"]))
    if (calendar.venue, calendar.timezone) != (details["venue"], details["timezone"]):
        raise AssetHistoryError("The retained calendar does not match the capture's venue.")
    # Sessions before the display start seed the causal Bollinger observation.
    sessions = calendar.sessions(source_start, as_of + timedelta(days=1))
    for reference in (snapshot.capture, snapshot.prices):
        if artifact_ref(asdict(reference)).size > _MAX_PRICE_ARTIFACT:
            raise AssetHistoryError("The retained price artifact exceeds the chart limit.")
    artifacts.read(snapshot.capture)
    observed = tuple(
        bar for bar in read_snapshot_bars(snapshot, artifacts) if bar.session_date <= as_of
    )
    if any(
        (bar.timezone, bar.price_unit, bar.volume_unit)
        != (calendar.timezone, price_unit, volume_unit)
        for bar in observed
    ):
        raise AssetHistoryError("The retained bars do not match the capture's stated units.")
    if observed:
        diagnostics = validate(
            observed,
            PriceRequest(snapshot.instrument_id, source_start, source_end, basis=basis),
            currency,
            datetime.fromisoformat(require_string(details.get("fetched_at"))),
            frozenset(sessions),
        )
        if any(item.severity == "error" for item in diagnostics):
            raise AssetHistoryError("The retained bars failed the daily price quality checks.")
    return RetainedSeries(
        calendar,
        "retained" if pinned is not None else "installed",
        currency,
        price_unit,
        volume_unit,
        basis,
        sessions,
        {bar.session_date: bar for bar in observed},
    )


def inspect_asset_history(
    snapshot: SnapshotManifest,
    start: date,
    as_of: date,
    comparison: SnapshotManifest | None,
    artifacts: ArtifactStore,
    *,
    calendar: MarketCalendar,
) -> dict[str, object]:
    primary = read_retained_series(snapshot, start, as_of, artifacts, calendar)
    secondary = None
    if comparison is not None:
        if (
            comparison.symbol == snapshot.symbol
            or comparison.instrument_id == snapshot.instrument_id
        ):
            raise AssetHistoryError("Choose a different asset for the comparison.")
        secondary = read_retained_series(comparison, start, as_of, artifacts, calendar)
        if primary.semantics != secondary.semantics:
            raise AssetHistoryError(
                "Compare captures with matching calendars, price basis and units."
            )

    rows = []
    missing = comparison_missing = 0
    for point in calculate_indicators(primary.bars, primary.sessions, as_of):
        day = point.session_date
        if day < start:
            continue
        bar = primary.bars.get(day)
        comparison_bar = secondary.bars.get(day) if secondary is not None else None
        missing += bar is None
        comparison_missing += comparison_bar is None
        values = {
            "open": bar.open if bar else None,
            "high": bar.high if bar else None,
            "low": bar.low if bar else None,
            "close": bar.close if bar else None,
            "volume": bar.volume if bar else None,
            "bb_lower": point.bb_lower,
            "bb_middle": point.bb_middle,
            "bb_upper": point.bb_upper,
            "comparison_close": comparison_bar.close if comparison_bar else None,
        }
        row: dict[str, str | None] = {
            key: None if value is None else str(value) for key, value in values.items()
        }
        row["date"] = day.isoformat()
        rows.append(row)
    return {
        "start": start.isoformat(),
        "as_of": as_of.isoformat(),
        "currency": primary.currency,
        "price_unit": primary.price_unit,
        "volume_unit": primary.volume_unit,
        "basis": primary.basis,
        "calendar_id": primary.calendar.calendar_id,
        "calendar_digest": primary.calendar.digest,
        "calendar_origin": primary.calendar_origin,
        "comparison_calendar_origin": secondary.calendar_origin if secondary is not None else None,
        "study_calendar_matches": study_calendar_matches(primary, calendar, start, as_of),
        "point_in_time_eligible": False,
        "rows": rows,
        "missing_sessions": missing,
        "comparison_missing_sessions": comparison_missing if secondary is not None else None,
    }


def study_calendar_matches(
    series: RetainedSeries, installed: MarketCalendar, start: date, as_of: date
) -> bool:
    if series.basis != BASIS:
        return False
    pinned = series.calendar
    try:
        installed.recorded_version({"calendar_id": pinned.calendar_id, "digest": pinned.digest})
        return installed.sessions(start, as_of + timedelta(days=1)) == pinned.sessions(
            start, as_of + timedelta(days=1)
        )
    except ValueError:
        return False


def value_retained_holding(
    snapshot: SnapshotManifest,
    symbol: str,
    quantity: Decimal,
    session: date,
    artifacts: ArtifactStore,
    *,
    calendar: MarketCalendar,
) -> tuple[PriceBar, Decimal]:
    if snapshot.symbol not in bist_directory().resolve(symbol).stored_symbols:
        raise AssetHistoryError("Select a retained price source for this holding's instrument.")
    series = read_retained_series(snapshot, session, session, artifacts, calendar)
    if series.currency != "TRY" or series.basis != BASIS:
        raise AssetHistoryError("This holding requires a price quoted in TRY per share.")
    bar = series.bars.get(session)
    if bar is None:
        raise AssetHistoryError("No retained closing price is available for that session.")
    with financial_arithmetic():
        return bar, quantity * bar.close
