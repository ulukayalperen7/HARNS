"""Causal daily indicators with explicit seeds and scheduled-gap state resets."""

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
class IndicatorConfig:
    bb_period: int = 20
    bb_multiplier: Decimal = Decimal(2)
    rsi_period: int = 14
    atr_period: int = 10
    supertrend_multiplier: Decimal = Decimal(3)
    volume_period: int = 20
    conversion_period: int = 9
    base_period: int = 26
    span_period: int = 52
    cloud_shift: int = 26

    def __post_init__(self) -> None:
        for period in (
            self.bb_period,
            self.rsi_period,
            self.atr_period,
            self.volume_period,
            self.conversion_period,
            self.base_period,
            self.span_period,
            self.cloud_shift,
        ):
            if type(period) is not int or period < 1:
                raise ValueError("indicator periods must be positive integer session counts")
        if self.bb_period < 2:
            raise ValueError("Bollinger period must be at least two")
        for value in (self.bb_multiplier, self.supertrend_multiplier):
            if not value.is_finite() or value <= 0:
                raise ValueError("indicator multipliers must be positive finite decimals")


@dataclass(frozen=True)
class IndicatorPoint:
    session_date: date
    missing_bar: bool = False
    bb_middle: Decimal | None = None
    bb_lower: Decimal | None = None
    bb_upper: Decimal | None = None
    rsi: Decimal | None = None
    rsi_trough_confirmed: bool | None = None
    rsi_pivot_on: date | None = None
    atr: Decimal | None = None
    supertrend: Decimal | None = None
    supertrend_direction: str | None = None
    relative_volume: Decimal | None = None
    conversion: Decimal | None = None
    base: Decimal | None = None
    cloud_a: Decimal | None = None
    cloud_b: Decimal | None = None
    cloud_lower: Decimal | None = None
    cloud_upper: Decimal | None = None


def calculate_indicators(
    bars: Mapping[date, PriceBar],
    sessions: tuple[date, ...],
    as_of: date,
    config: IndicatorConfig = IndicatorConfig(),
) -> tuple[IndicatorPoint, ...]:
    calendar_date(as_of)
    if tuple(sorted(set(sessions))) != sessions:
        raise ValueError("sessions must be sorted and unique")
    for day in sessions:
        calendar_date(day)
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
        raise ValueError("indicator inputs exceed supported decimal arithmetic range") from error


def _calculate(
    bars: Mapping[date, PriceBar], sessions: tuple[date, ...], as_of: date, config: IndicatorConfig
) -> tuple[IndicatorPoint, ...]:
    history: list[PriceBar] = []
    ranges: list[Decimal] = []
    rsi_history: list[Decimal | None] = []
    atr: Decimal | None = None
    gain: Decimal | None = None
    loss: Decimal | None = None
    upper: Decimal | None = None
    lower: Decimal | None = None
    direction: str | None = None
    points = []
    for day in sessions:
        if day > as_of:
            break
        bar = bars.get(day)
        if bar is None:
            history, ranges, rsi_history = [], [], []
            atr, gain, loss, upper, lower, direction = None, None, None, None, None, None
            points.append(IndicatorPoint(day, missing_bar=True))
            continue
        previous_close = history[-1].close if history else None
        true_range = bar.high - bar.low
        if previous_close is not None:
            true_range = max(
                true_range, abs(bar.high - previous_close), abs(bar.low - previous_close)
            )
        history.append(bar)
        ranges.append(true_range)
        if len(ranges) == config.atr_period:
            atr = sum(ranges, Decimal(0)) / config.atr_period
        elif atr is not None:
            atr = (atr * (config.atr_period - 1) + true_range) / config.atr_period
        supertrend = None
        if atr is not None:
            midpoint = (bar.high + bar.low) / 2
            basic_upper = midpoint + config.supertrend_multiplier * atr
            basic_lower = midpoint - config.supertrend_multiplier * atr
            if upper is None or lower is None:
                upper, lower, direction = basic_upper, basic_lower, "down"
            else:
                assert previous_close is not None
                upper = basic_upper if basic_upper < upper or previous_close > upper else upper
                lower = basic_lower if basic_lower > lower or previous_close < lower else lower
                if direction == "down":
                    direction = "up" if bar.close > upper else "down"
                else:
                    direction = "down" if bar.close < lower else "up"
            supertrend = lower if direction == "up" else upper
        middle, bb_lower, bb_upper = None, None, None
        if len(history) >= config.bb_period:
            closes = [item.close for item in history[-config.bb_period :]]
            middle = sum(closes, Decimal(0)) / config.bb_period
            variance = (
                sum(((value - middle) ** 2 for value in closes), Decimal(0)) / config.bb_period
            )
            offset = config.bb_multiplier * variance.sqrt()
            bb_lower, bb_upper = middle - offset, middle + offset
        rsi = None
        if len(history) == config.rsi_period + 1:
            changes = [right.close - left.close for left, right in pairwise(history)]
            gain = (
                sum((max(change, Decimal(0)) for change in changes), Decimal(0)) / config.rsi_period
            )
            loss = (
                sum((max(-change, Decimal(0)) for change in changes), Decimal(0))
                / config.rsi_period
            )
        elif gain is not None and loss is not None:
            assert previous_close is not None
            change = bar.close - previous_close
            gain = (gain * (config.rsi_period - 1) + max(change, Decimal(0))) / config.rsi_period
            loss = (loss * (config.rsi_period - 1) + max(-change, Decimal(0))) / config.rsi_period
        if gain is not None and loss is not None:
            rsi = Decimal(50) if gain == loss == 0 else Decimal(100) * gain / (gain + loss)
        rsi_history.append(rsi)
        trough, pivot = None, None
        if len(rsi_history) >= 3:
            left, center, right = rsi_history[-3:]
            if left is not None and center is not None and right is not None:
                trough = left > center < right
                pivot = history[-2].session_date if trough else None
        relative_volume = None
        if len(history) > config.volume_period and bar.volume is not None:
            prior_volumes = [item.volume for item in history[-config.volume_period - 1 : -1]]
            known = [value for value in prior_volumes if value is not None]
            if len(known) == config.volume_period and sum(known) > 0:
                relative_volume = bar.volume / (sum(known, Decimal(0)) / config.volume_period)

        end = len(history) - 1
        conversion, base = (
            _midpoint(history, config.conversion_period, end),
            _midpoint(history, config.base_period, end),
        )
        origin = end - config.cloud_shift
        shifted_conversion = _midpoint(history, config.conversion_period, origin)
        shifted_base = _midpoint(history, config.base_period, origin)
        cloud_a = (
            (shifted_conversion + shifted_base) / 2
            if shifted_conversion is not None and shifted_base is not None
            else None
        )
        cloud_b = _midpoint(history, config.span_period, origin)
        cloud_lower, cloud_upper = None, None
        if cloud_a is not None and cloud_b is not None:
            cloud_lower, cloud_upper = min(cloud_a, cloud_b), max(cloud_a, cloud_b)
        points.append(
            IndicatorPoint(
                day,
                bb_middle=middle,
                bb_lower=bb_lower,
                bb_upper=bb_upper,
                rsi=rsi,
                rsi_trough_confirmed=trough,
                rsi_pivot_on=pivot,
                atr=atr,
                supertrend=supertrend,
                supertrend_direction=direction,
                relative_volume=relative_volume,
                conversion=conversion,
                base=base,
                cloud_a=cloud_a,
                cloud_b=cloud_b,
                cloud_lower=cloud_lower,
                cloud_upper=cloud_upper,
            )
        )
    return tuple(points)


def _midpoint(history: list[PriceBar], period: int, end: int) -> Decimal | None:
    if end + 1 < period:
        return None
    window = history[end - period + 1 : end + 1]
    return (max(item.high for item in window) + min(item.low for item in window)) / 2
