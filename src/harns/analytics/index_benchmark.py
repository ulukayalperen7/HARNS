"""Pure gross index-price comparison on an independently scheduled session grid."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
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
from uuid import UUID

from harns.domain.prices import PriceBar
from harns.domain.reference import calendar_date, identifier, text


@dataclass(frozen=True)
class IndexBenchmarkConfig:
    start: date
    as_of: date

    def __post_init__(self) -> None:
        calendar_date(self.start)
        calendar_date(self.as_of)
        if self.start > self.as_of:
            raise ValueError("start must not follow as_of")


@dataclass(frozen=True)
class IndexPathPoint:
    session_date: date
    close: Decimal
    wealth: Decimal


@dataclass(frozen=True)
class IndexBenchmarkReport:
    start: date
    as_of: date
    scheduled_sessions: tuple[date, ...]
    instrument_id: UUID | None
    currency: str | None
    basis: str | None
    timezone: str | None
    price_unit: str | None
    missing_sessions: tuple[date, ...]
    endpoint_return: Decimal | None
    endpoint_reason: str | None
    path: tuple[IndexPathPoint, ...] | None
    max_drawdown: Decimal | None
    path_reason: str | None
    warnings: tuple[str, ...] = (
        "Gross index-price return is descriptive, not an executable investment or ETF return.",
        "Dividend-inclusive total return and corporate-action treatment are not certified.",
        "Source, historical eligibility and point-in-time availability are caller gates.",
    )


def analyze_index_benchmark(
    bars: Mapping[date, PriceBar],
    sessions: tuple[date, ...],
    config: IndexBenchmarkConfig,
) -> IndexBenchmarkReport:
    """Compare final scheduled close to first scheduled open without filling missing bars."""
    if not isinstance(sessions, tuple):
        raise ValueError("sessions must be a sorted unique tuple")
    for day in sessions:
        calendar_date(day)
    if tuple(sorted(set(sessions))) != sessions:
        raise ValueError("sessions must be a sorted unique tuple")
    grid = frozenset(sessions)
    observed: list[PriceBar] = []
    semantics = set()
    for day, bar in bars.items():
        calendar_date(day)
        if day > config.as_of:
            continue
        if day not in grid or bar.session_date != day:
            raise ValueError("bar date must match an independent scheduled session")
        prices = (bar.open, bar.high, bar.low, bar.close)
        if (
            not all(
                isinstance(value, Decimal) and value.is_finite() and value > 0 for value in prices
            )
            or not bar.low <= min(bar.open, bar.close) <= max(bar.open, bar.close) <= bar.high
        ):
            raise ValueError("invalid positive finite OHLC prices")
        if (bar.price_unit, bar.volume_unit) != ("index-points", "provider-index-activity"):
            raise ValueError("explicit index-points and provider-index-activity units required")
        identifier(bar.instrument_id)
        for field in ("currency", "basis", "timezone"):
            text(getattr(bar, field), field)
        semantics.add((bar.instrument_id, bar.currency, bar.basis, bar.timezone))
        observed.append(bar)
    if len(semantics) > 1:
        raise ValueError("one index identity with compatible currency, basis and timezone required")
    days = tuple(day for day in sessions if config.start <= day <= config.as_of)
    context = Context(
        prec=28,
        rounding=ROUND_HALF_EVEN,
        Emin=-999999,
        Emax=999999,
        capitals=1,
        clamp=0,
        flags=[],
        traps=[InvalidOperation, DivisionByZero, Overflow, Underflow],
    )
    try:
        with localcontext(context):
            for bar in observed:
                for value in (bar.open, bar.high, bar.low, bar.close):
                    _ = +value
            return _measure(bars, days, config)
    except (DecimalException, OverflowError) as error:
        raise ValueError(
            "index benchmark inputs exceed supported decimal arithmetic range"
        ) from error


def _measure(
    bars: Mapping[date, PriceBar], days: tuple[date, ...], config: IndexBenchmarkConfig
) -> IndexBenchmarkReport:
    metadata = next((bars[day] for day in days if day in bars), None)
    missing = tuple(day for day in days if day not in bars)
    endpoint: Decimal | None = None
    endpoint_reason: str | None = None
    path: tuple[IndexPathPoint, ...] | None = None
    drawdown: Decimal | None = None
    path_reason: str | None = None
    if not days:
        endpoint_reason = path_reason = "no_scheduled_sessions"
    else:
        if days[0] not in bars or days[-1] not in bars:
            endpoint_reason = "missing_endpoints"
        else:
            endpoint = bars[days[-1]].close / bars[days[0]].open - 1
        if missing:
            path_reason = "missing_sessions"
        else:
            anchor = bars[days[0]].open
            path = tuple(
                IndexPathPoint(day, bars[day].close, bars[day].close / anchor) for day in days
            )
            peak = Decimal(1)
            drawdown = Decimal(0)
            for point in path:
                peak = max(peak, point.wealth)
                drawdown = max(drawdown, (peak - point.wealth) / peak)
    return IndexBenchmarkReport(
        start=config.start,
        as_of=config.as_of,
        scheduled_sessions=days,
        instrument_id=metadata.instrument_id if metadata else None,
        currency=metadata.currency if metadata else None,
        basis=metadata.basis if metadata else None,
        timezone=metadata.timezone if metadata else None,
        price_unit=metadata.price_unit if metadata else None,
        missing_sessions=missing,
        endpoint_return=endpoint,
        endpoint_reason=endpoint_reason,
        path=path,
        max_drawdown=drawdown,
        path_reason=path_reason,
    )
