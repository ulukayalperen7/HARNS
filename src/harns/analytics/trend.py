"""Causal close-based averages, MACD and strictly confirmed high/low pivots.

EMA seeds with its period's SMA and then uses alpha=2/(period+1). KAMA
seeds with the ER period's SMA; its first adaptive update needs one more close.
ER is absolute net change / summed absolute changes (zero for a flat window).
KAMA alpha is (ER*(fast_alpha-slow_alpha)+slow_alpha)**2. MACD is fast
minus slow EMA; signal is an SMA-seeded EMA of valid MACD observations only.
See StockCharts ChartSchool's moving averages, KAMA and MACD calculation pages.

Pivots require strictly lower lows / higher highs than every left/right neighbor;
ties disqualify. They emit on confirmation only, never on the historical pivot.
These are observed extrema, not assertions that a level will hold in the future.
"""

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
from itertools import pairwise

from harns.domain.prices import PriceBar
from harns.domain.reference import calendar_date


@dataclass(frozen=True)
class TrendConfig:
    sma_periods: tuple[int, ...] = (20, 50, 200)
    ema_periods: tuple[int, ...] = (12, 26)
    kama_period: int = 10
    kama_fast: int = 2
    kama_slow: int = 30
    macd_fast: int = 12
    macd_slow: int = 26
    macd_signal: int = 9
    pivot_left: int = 3
    pivot_right: int = 3

    def __post_init__(self) -> None:
        for periods in (self.sma_periods, self.ema_periods):
            if not isinstance(periods, tuple) or not periods:
                raise ValueError("average periods must be nonempty sorted unique tuples")
            if any(type(period) is not int or period < 1 for period in periods):
                raise ValueError("trend periods must be positive integer session counts")
            if tuple(sorted(set(periods))) != periods:
                raise ValueError("average periods must be sorted and unique")
        for period in (
            self.kama_period,
            self.kama_fast,
            self.kama_slow,
            self.macd_fast,
            self.macd_slow,
            self.macd_signal,
            self.pivot_left,
            self.pivot_right,
        ):
            if type(period) is not int or period < 1:
                raise ValueError("trend periods must be positive integer session counts")
        if self.kama_fast >= self.kama_slow or self.macd_fast >= self.macd_slow:
            raise ValueError("fast periods must be smaller than slow periods")


@dataclass(frozen=True)
class MovingAverage:
    period: int
    value: Decimal | None


@dataclass(frozen=True)
class ConfirmedPivot:
    level: Decimal
    pivot_on: date
    confirmed_on: date


@dataclass(frozen=True)
class TrendPoint:
    session_date: date
    missing_bar: bool = False
    sma: tuple[MovingAverage, ...] = ()
    ema: tuple[MovingAverage, ...] = ()
    kama: Decimal | None = None
    efficiency_ratio: Decimal | None = None
    macd: Decimal | None = None
    macd_signal: Decimal | None = None
    macd_histogram: Decimal | None = None
    support: ConfirmedPivot | None = None
    resistance: ConfirmedPivot | None = None


def calculate_trend_indicators(
    bars: Mapping[date, PriceBar],
    sessions: tuple[date, ...],
    as_of: date,
    config: TrendConfig = TrendConfig(),
) -> tuple[TrendPoint, ...]:
    """Calculate through as_of on an independent grid; any missing bar resets state.

    Fixed 28-digit half-even arithmetic is independent of ambient/default contexts.
    Unsupported decimal arithmetic ranges raise ValueError. Future bar contents and
    semantics are ignored; supplied observed bars must belong to the session grid.
    """
    calendar_date(as_of)
    for day in sessions:
        calendar_date(day)
    if tuple(sorted(set(sessions))) != sessions:
        raise ValueError("sessions must be sorted and unique")
    grid = frozenset(sessions)
    semantics = set()
    for day, bar in bars.items():
        calendar_date(day)
        if day > as_of:
            continue
        if day not in grid or bar.session_date != day:
            raise ValueError("bar date must match an independent scheduled session")
        values = (bar.open, bar.high, bar.low, bar.close)
        if (
            not all(value.is_finite() and value > 0 for value in values)
            or not bar.low <= min(bar.open, bar.close) <= max(bar.open, bar.close) <= bar.high
        ):
            raise ValueError("invalid positive finite OHLC prices")
        if bar.volume is not None and (not bar.volume.is_finite() or bar.volume < 0):
            raise ValueError("volume must be nonnegative finite or unknown")
        semantics.add(
            (
                bar.instrument_id,
                bar.currency,
                bar.timezone,
                bar.basis,
                bar.price_unit,
                bar.volume_unit,
            )
        )
    if len(semantics) > 1:
        raise ValueError("one instrument with compatible price/volume semantics is required")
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
            return _calculate(bars, sessions, as_of, config)
    except (DecimalException, OverflowError) as error:
        raise ValueError("trend inputs exceed supported decimal arithmetic range") from error


def _ema(values: list[Decimal], period: int, previous: Decimal | None) -> Decimal | None:
    if len(values) < period:
        return None
    if previous is None:
        return sum(values[-period:], Decimal(0)) / period
    return previous + (Decimal(2) / (period + 1)) * (values[-1] - previous)


def _calculate(
    bars: Mapping[date, PriceBar],
    sessions: tuple[date, ...],
    as_of: date,
    config: TrendConfig,
) -> tuple[TrendPoint, ...]:
    history: list[PriceBar] = []
    closes: list[Decimal] = []
    macd_history: list[Decimal] = []
    periods = set(config.ema_periods) | {config.macd_fast, config.macd_slow}
    emas: dict[int, Decimal | None] = dict.fromkeys(periods)
    kama: Decimal | None = None
    signal: Decimal | None = None
    points: list[TrendPoint] = []
    for day in sessions:
        if day > as_of:
            break
        bar = bars.get(day)
        if bar is None:
            history, closes, macd_history = [], [], []
            emas = dict.fromkeys(periods)
            kama, signal = None, None
            points.append(
                TrendPoint(
                    day,
                    missing_bar=True,
                    sma=tuple(MovingAverage(period, None) for period in config.sma_periods),
                    ema=tuple(MovingAverage(period, None) for period in config.ema_periods),
                )
            )
            continue
        history.append(bar)
        closes.append(bar.close)
        for period in periods:
            emas[period] = _ema(closes, period, emas[period])
        efficiency_ratio = None
        if len(closes) == config.kama_period:
            kama = sum(closes, Decimal(0)) / config.kama_period
        elif len(closes) > config.kama_period:
            window = closes[-config.kama_period - 1 :]
            volatility = sum((abs(right - left) for left, right in pairwise(window)), Decimal(0))
            efficiency_ratio = (
                abs(window[-1] - window[0]) / volatility if volatility else Decimal(0)
            )
            fast, slow = Decimal(2) / (config.kama_fast + 1), Decimal(2) / (config.kama_slow + 1)
            smoothing = (efficiency_ratio * (fast - slow) + slow) ** 2
            assert kama is not None
            kama += smoothing * (bar.close - kama)
        fast_ema, slow_ema = emas[config.macd_fast], emas[config.macd_slow]
        macd, histogram = None, None
        if fast_ema is not None and slow_ema is not None:
            macd = fast_ema - slow_ema
            macd_history.append(macd)
            signal = _ema(macd_history, config.macd_signal, signal)
            if signal is not None:
                histogram = macd - signal
        support, resistance = None, None
        width = config.pivot_left + config.pivot_right + 1
        if len(history) >= width:
            pivot_window = history[-width:]
            center = pivot_window[config.pivot_left]
            neighbors = pivot_window[: config.pivot_left] + pivot_window[config.pivot_left + 1 :]
            if all(center.low < item.low for item in neighbors):
                support = ConfirmedPivot(center.low, center.session_date, day)
            if all(center.high > item.high for item in neighbors):
                resistance = ConfirmedPivot(center.high, center.session_date, day)
        points.append(
            TrendPoint(
                day,
                sma=tuple(
                    MovingAverage(
                        period,
                        sum(closes[-period:], Decimal(0)) / period
                        if len(closes) >= period
                        else None,
                    )
                    for period in config.sma_periods
                ),
                ema=tuple(MovingAverage(period, emas[period]) for period in config.ema_periods),
                kama=kama,
                efficiency_ratio=efficiency_ratio,
                macd=macd,
                macd_signal=signal,
                macd_histogram=histogram,
                support=support,
                resistance=resistance,
            )
        )
    return tuple(points)
