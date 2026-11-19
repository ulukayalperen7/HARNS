"""Causal technical event families with explicit censored and dependent outcome samples."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from statistics import median

from harns.analytics.arithmetic import financial_arithmetic
from harns.analytics.indicators import IndicatorConfig, calculate_indicators
from harns.analytics.statistics import WilsonInterval, wilson_interval
from harns.analytics.trend import ConfirmedPivot, TrendConfig, calculate_trend_indicators
from harns.domain.prices import PriceBar
from harns.domain.reference import calendar_date

FAMILIES = {
    "bollinger_lower_touch": 1,
    "bollinger_upper_touch": -1,
    "bollinger_middle_continuation_up": 1,
    "bollinger_middle_rejection_down": -1,
    "rsi_trough": 1,
    "rsi_peak": -1,
    "kama_cross_up": 1,
    "kama_cross_down": -1,
    "kama_slope_up": 1,
    "kama_slope_down": -1,
    "kama_persistence_up": 1,
    "kama_persistence_down": -1,
    "supertrend_flip_up": 1,
    "supertrend_flip_down": -1,
    "cloud_breakout_up": 1,
    "cloud_breakout_down": -1,
    "cloud_rejection_above": 1,
    "cloud_rejection_below": -1,
    "cloud_return_from_above": 0,
    "cloud_return_from_below": 0,
    "support_touch": 1,
    "resistance_touch": -1,
}


@dataclass(frozen=True)
class TechnicalEventConfig:
    start: date
    split: date
    as_of: date
    indicators: IndicatorConfig = IndicatorConfig()
    trend: TrendConfig = TrendConfig()
    horizons: tuple[int, ...] = (1, 3, 5, 10)
    high_volume_ratio: Decimal = Decimal("1.5")
    min_sample: int = 20
    persistence: int = 3

    def __post_init__(self) -> None:
        for day in (self.start, self.split, self.as_of):
            calendar_date(day)
        if not self.start < self.split <= self.as_of:
            raise ValueError("require start < split <= as_of")
        if not isinstance(self.indicators, IndicatorConfig) or not isinstance(
            self.trend, TrendConfig
        ):
            raise ValueError("typed indicator and trend configurations required")
        if (
            not isinstance(self.horizons, tuple)
            or not 1 <= len(self.horizons) <= 16
            or any(type(h) is not int or not 1 <= h <= 252 for h in self.horizons)
            or tuple(sorted(set(self.horizons))) != self.horizons
        ):
            raise ValueError("one to16 increasing unique horizons in1..252 required")
        if (
            not isinstance(self.high_volume_ratio, Decimal)
            or not self.high_volume_ratio.is_finite()
            or self.high_volume_ratio <= 0
        ):
            raise ValueError("volume ratio must be a positive finite Decimal")
        if type(self.min_sample) is not int or self.min_sample < 1:
            raise ValueError("positive minimum sample required")
        if type(self.persistence) is not int or not 2 <= self.persistence <= 252:
            raise ValueError("persistence requires2..252 consecutive slopes")


@dataclass(frozen=True)
class TechnicalOutcome:
    horizon: int
    end_on: date | None
    return_fraction: Decimal | None = None
    directional_return: Decimal | None = None
    max_favorable_close_return: Decimal | None = None
    max_adverse_close_return: Decimal | None = None
    any_favorable_close: bool | None = None
    reason: str | None = None


@dataclass(frozen=True)
class TechnicalEvent:
    family: str
    detected_on: date
    direction: int
    high_volume: bool | None
    pivot_on: date | None
    level: Decimal | None
    level_confirmed_on: date | None
    outcomes: tuple[TechnicalOutcome, ...]
    rsi_volume: bool | None
    bearish_cloud: bool | None
    rsi_pivot_on: date | None


@dataclass(frozen=True)
class TechnicalSummary:
    family: str
    cohort: str
    period: str
    horizon: int
    events: int
    unknown_conditions: int
    completed: int
    incomplete: int
    unavailable_outcomes: dict[str, int]
    endpoint_positive: int | None
    endpoint_nonpositive: int | None
    within_window_positive: int | None
    mean_return: Decimal | None
    median_return: Decimal | None
    mean_directional_return: Decimal | None
    endpoint_interval: WilsonInterval | None
    nonoverlap_completed: int
    nonoverlap_mean_return: Decimal | None
    nonoverlap_endpoint_interval: WilsonInterval | None
    small_sample: bool


@dataclass(frozen=True)
class TechnicalEventResult:
    events: tuple[TechnicalEvent, ...]
    summaries: tuple[TechnicalSummary, ...]
    missing_sessions: tuple[date, ...]
    unavailable_feature_days: dict[str, int]
    warnings: tuple[str, ...] = (
        "directional_hypotheses_not_investment_advice",
        "close_path_event_study_not_executable_trading_or_short_returns",
        "overlapping_events_are_not_independent",
        "nonoverlap_does_not_establish_independence",
        "wilson_bounds_nominal_independent_bernoulli_reference_only",
        "many_families_cohorts_horizons_and_periods_are_multiple_comparisons",
        "no_pvalues_significance_stability_or_optimized_rules",
        "full_and_partition_summaries_are_not_independent_tests",
        "in_sample_horizons_censored_before_split",
        "feature_unavailability_counts_are_not_trial_denominators",
        "external_source_and_time_eligibility_required",
    )


def analyze_technical_events(
    bars: Mapping[date, PriceBar], sessions: tuple[date, ...], config: TechnicalEventConfig
) -> TechnicalEventResult:
    with financial_arithmetic():
        return _analyze(bars, sessions, config)


def _analyze(
    bars: Mapping[date, PriceBar], sessions: tuple[date, ...], config: TechnicalEventConfig
) -> TechnicalEventResult:
    points = calculate_indicators(bars, sessions, config.as_of, config.indicators)
    trends = calculate_trend_indicators(bars, sessions, config.as_of, config.trend)
    events: list[TechnicalEvent] = []
    support: ConfirmedPivot | None = None
    resistance: ConfirmedPivot | None = None
    prior_slope: Decimal | None = None
    streak = 0
    unavailable = dict.fromkeys(("bollinger", "rsi", "kama", "supertrend", "cloud", "volume"), 0)
    for i, (point, trend) in enumerate(zip(points, trends, strict=True)):
        day = point.session_date
        if point.missing_bar:
            support, resistance, prior_slope, streak = None, None, None, 0
            if day >= config.start:
                for name in unavailable:
                    unavailable[name] += 1
            continue
        bar = bars[day]
        prev = points[i - 1] if i and not points[i - 1].missing_bar else None
        prev_trend = trends[i - 1] if prev is not None else None
        prev_bar = bars[prev.session_date] if prev is not None else None
        signals: dict[str, tuple[date | None, Decimal | None, date | None]] = {}

        def emit(
            family: str,
            pivot: date | None = None,
            level: ConfirmedPivot | None = None,
            *,
            target: dict[str, tuple[date | None, Decimal | None, date | None]] = signals,
        ) -> None:
            target[family] = (
                pivot,
                level.level if level else None,
                level.confirmed_on if level else None,
            )

        if point.bb_lower is not None and bar.low <= point.bb_lower:
            emit("bollinger_lower_touch")
        if point.bb_upper is not None and bar.high >= point.bb_upper:
            emit("bollinger_upper_touch")
        if (
            point.bb_middle is not None
            and prev is not None
            and prev.bb_middle is not None
            and prev_bar is not None
            and bar.low <= point.bb_middle <= bar.high
        ):
            if prev_bar.close > prev.bb_middle and bar.close > point.bb_middle:
                emit("bollinger_middle_continuation_up")
            if prev_bar.close < prev.bb_middle and bar.close < point.bb_middle:
                emit("bollinger_middle_rejection_down")
        if i >= 2:
            left, pivot, right = points[i - 2].rsi, points[i - 1].rsi, point.rsi
            if left is not None and pivot is not None and right is not None:
                if pivot < min(left, right):
                    emit("rsi_trough", points[i - 1].session_date)
                if pivot > max(left, right):
                    emit("rsi_peak", points[i - 1].session_date)
        slope = None
        if (
            trend.kama is not None
            and prev_trend is not None
            and prev_trend.kama is not None
            and prev_bar is not None
        ):
            if prev_bar.close <= prev_trend.kama and bar.close > trend.kama:
                emit("kama_cross_up")
            if prev_bar.close >= prev_trend.kama and bar.close < trend.kama:
                emit("kama_cross_down")
            slope = trend.kama - prev_trend.kama
            if prior_slope is not None:
                if prior_slope < 0 < slope:
                    emit("kama_slope_up")
                if prior_slope > 0 > slope:
                    emit("kama_slope_down")
        if slope is None or slope == 0:
            streak = 0
        elif slope > 0:
            streak = streak + 1 if streak > 0 else 1
        else:
            streak = streak - 1 if streak < 0 else -1
        if streak == config.persistence:
            emit("kama_persistence_up")
        if streak == -config.persistence:
            emit("kama_persistence_down")
        prior_slope = slope
        if (
            prev is not None
            and prev.supertrend_direction is not None
            and point.supertrend_direction is not None
            and prev.supertrend_direction != point.supertrend_direction
        ):
            emit("supertrend_flip_" + point.supertrend_direction)
        if (
            prev is not None
            and prev_bar is not None
            and prev.cloud_lower is not None
            and prev.cloud_upper is not None
            and point.cloud_lower is not None
            and point.cloud_upper is not None
        ):
            low, high = point.cloud_lower, point.cloud_upper
            if prev_bar.close <= prev.cloud_upper and bar.close > high:
                emit("cloud_breakout_up")
            if prev_bar.close >= prev.cloud_lower and bar.close < low:
                emit("cloud_breakout_down")
            if prev_bar.close > prev.cloud_upper:
                if bar.low <= high <= bar.high and bar.close > high:
                    emit("cloud_rejection_above")
                if low <= bar.close <= high:
                    emit("cloud_return_from_above")
            if prev_bar.close < prev.cloud_lower:
                if bar.low <= low <= bar.high and bar.close < low:
                    emit("cloud_rejection_below")
                if low <= bar.close <= high:
                    emit("cloud_return_from_below")
        if support is not None and bar.low <= support.level <= bar.high:
            emit("support_touch", support.pivot_on, support)
        if resistance is not None and bar.low <= resistance.level <= bar.high:
            emit("resistance_touch", resistance.pivot_on, resistance)
        if trend.support is not None:
            support = trend.support
        if trend.resistance is not None:
            resistance = trend.resistance
        if day < config.start:
            continue
        for name, value in (
            ("bollinger", point.bb_middle),
            ("rsi", point.rsi),
            ("kama", trend.kama),
            ("supertrend", point.supertrend_direction),
            ("cloud", point.cloud_lower),
            ("volume", point.relative_volume),
        ):
            unavailable[name] += value is None
        volume = (
            point.relative_volume >= config.high_volume_ratio
            if point.relative_volume is not None
            else None
        )
        rsi_volume = (
            point.rsi_trough_confirmed and volume
            if point.rsi_trough_confirmed is not None and volume is not None
            else None
        )
        bearish_cloud = (
            point.supertrend_direction == "down" and bar.close < point.cloud_lower
            if point.supertrend_direction is not None and point.cloud_lower is not None
            else None
        )
        for family, (pivot_on, level, confirmed_on) in sorted(signals.items()):
            direction = FAMILIES[family]
            outcomes = []
            for horizon in config.horizons:
                end = i + horizon
                if end >= len(points):
                    outcomes.append(TechnicalOutcome(horizon, None, reason="incomplete_horizon"))
                elif any(p.missing_bar for p in points[i : end + 1]):
                    outcomes.append(
                        TechnicalOutcome(horizon, points[end].session_date, reason="missing_price")
                    )
                else:
                    path = [
                        bars[p.session_date].close / bar.close - 1 for p in points[i + 1 : end + 1]
                    ]
                    directed = [direction * value for value in path] if direction else []
                    favorable = max([Decimal(0), *directed]) if direction else None
                    adverse = min([Decimal(0), *directed]) if direction else None
                    outcomes.append(
                        TechnicalOutcome(
                            horizon,
                            points[end].session_date,
                            path[-1],
                            directed[-1] if direction else None,
                            favorable,
                            adverse,
                            favorable > 0 if favorable is not None else None,
                        )
                    )
            events.append(
                TechnicalEvent(
                    family,
                    day,
                    direction,
                    volume,
                    pivot_on,
                    level,
                    confirmed_on,
                    tuple(outcomes),
                    rsi_volume,
                    bearish_cloud,
                    point.rsi_pivot_on,
                )
            )
    summaries = _summarize(events, tuple(p.session_date for p in points), config)
    return TechnicalEventResult(
        tuple(events),
        summaries,
        tuple(p.session_date for p in points if p.missing_bar),
        unavailable,
    )


def _summarize(
    events: list[TechnicalEvent], sessions: tuple[date, ...], config: TechnicalEventConfig
) -> tuple[TechnicalSummary, ...]:
    grid = {day: i for i, day in enumerate(sessions)}
    result = []
    for family, direction in sorted(FAMILIES.items()):
        cohorts: tuple[str, ...] = ("all", "high_volume")
        if family == "bollinger_lower_touch":
            cohorts += ("confirmed_rsi_trough_high_volume", "bearish_supertrend_below_cloud")
        for cohort in cohorts:
            for period in ("full", "in_sample", "out_of_sample"):
                candidates = [
                    e
                    for e in events
                    if e.family == family
                    and (
                        period == "full"
                        or (period == "in_sample" and e.detected_on < config.split)
                        or (period == "out_of_sample" and e.detected_on >= config.split)
                    )
                ]
                if cohort == "all":
                    flags: list[bool | None] = [True for e in candidates]
                elif cohort == "high_volume":
                    flags = [e.high_volume for e in candidates]
                elif cohort == "confirmed_rsi_trough_high_volume":
                    flags = [e.rsi_volume for e in candidates]
                else:
                    flags = [e.bearish_cloud for e in candidates]
                chosen = [e for e, flag in zip(candidates, flags, strict=True) if flag is True]
                unknown = sum(flag is None for flag in flags)
                for horizon in config.horizons:
                    completed = []
                    nonoverlap_windows = []
                    unavailable: dict[str, int] = {}
                    last_end = -1
                    for event in chosen:
                        outcome = next(o for o in event.outcomes if o.horizon == horizon)
                        reason = outcome.reason
                        if period == "in_sample" and (
                            outcome.end_on is None or outcome.end_on >= config.split
                        ):
                            reason = "split_boundary_horizon"
                        if reason is not None:
                            unavailable[reason] = unavailable.get(reason, 0) + 1
                            continue
                        assert outcome.end_on is not None
                        completed.append(outcome)
                        if grid[event.detected_on] > last_end:
                            nonoverlap_windows.append(outcome)
                            last_end = grid[outcome.end_on]
                    values = [o.return_fraction for o in completed if o.return_fraction is not None]
                    directed = [
                        o.directional_return for o in completed if o.directional_return is not None
                    ]
                    positive = sum(v > 0 for v in directed)
                    nonoverlap_positive = sum(
                        o.directional_return is not None and o.directional_return > 0
                        for o in nonoverlap_windows
                    )
                    nonoverlap_values = [
                        o.return_fraction
                        for o in nonoverlap_windows
                        if o.return_fraction is not None
                    ]
                    result.append(
                        TechnicalSummary(
                            family,
                            cohort,
                            period,
                            horizon,
                            len(chosen),
                            unknown,
                            len(values),
                            len(chosen) - len(values),
                            unavailable,
                            positive if direction else None,
                            len(values) - positive if direction else None,
                            sum(o.any_favorable_close is True for o in completed)
                            if direction
                            else None,
                            sum(values, Decimal(0)) / len(values) if values else None,
                            median(values) if values else None,
                            sum(directed, Decimal(0)) / len(directed) if directed else None,
                            wilson_interval(positive, len(values)) if direction else None,
                            len(nonoverlap_windows),
                            sum(nonoverlap_values, Decimal(0)) / len(nonoverlap_values)
                            if nonoverlap_values
                            else None,
                            wilson_interval(nonoverlap_positive, len(nonoverlap_windows))
                            if direction
                            else None,
                            len(values) < config.min_sample,
                        )
                    )
    return tuple(result)
