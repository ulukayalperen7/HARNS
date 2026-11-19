"""Lower-band touch cohorts measured from causal, shared close-price anchors."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from statistics import median

from harns.analytics.arithmetic import financial_arithmetic
from harns.analytics.indicators import IndicatorConfig, calculate_indicators
from harns.domain.prices import PriceBar
from harns.domain.reference import calendar_date


@dataclass(frozen=True)
class ReversalConfig:
    start: date
    as_of: date
    indicators: IndicatorConfig = IndicatorConfig()
    horizons: tuple[int, ...] = (1, 3, 5, 10)
    high_volume_ratio: Decimal = Decimal("1.5")
    min_sample: int = 20

    def __post_init__(self) -> None:
        calendar_date(self.start)
        calendar_date(self.as_of)
        if self.start > self.as_of:
            raise ValueError("start must not follow as_of")
        if (
            not isinstance(self.horizons, tuple)
            or not self.horizons
            or any(type(value) is not int or value < 1 for value in self.horizons)
            or tuple(sorted(set(self.horizons))) != self.horizons
        ):
            raise ValueError("horizons must be increasing unique positive session counts")
        if not self.high_volume_ratio.is_finite() or self.high_volume_ratio <= 0:
            raise ValueError("high volume ratio must be positive and finite")
        if type(self.min_sample) is not int or self.min_sample < 1:
            raise ValueError("min_sample must be a positive count")


@dataclass(frozen=True)
class ReversalOutcome:
    horizon: int
    return_fraction: Decimal | None
    reason: str | None = None


@dataclass(frozen=True)
class ReversalEvent:
    detected_on: date
    rsi_pivot_on: date | None
    rsi_volume: bool | None
    bearish_cloud: bool | None
    outcomes: tuple[ReversalOutcome, ...]


@dataclass(frozen=True)
class ReversalSummary:
    cohort: str
    horizon: int
    events: int
    unknown_conditions: int
    completed: int
    incomplete: int
    positive: int
    nonpositive: int
    hit_rate: Decimal | None
    mean_return: Decimal | None
    median_return: Decimal | None
    small_sample: bool


@dataclass(frozen=True)
class ReversalResult:
    events: tuple[ReversalEvent, ...]
    summaries: tuple[ReversalSummary, ...]
    missing_sessions: tuple[date, ...]
    excluded_signal_dates: tuple[date, ...]
    warnings: tuple[str, ...] = (
        "overlapping_events_are_not_independent",
        "multiple_testing_and_sample_uncertainty",
        "close_based_event_study_not_executable_fills",
        "no_significance_or_stability_claim",
        "external_source_and_time_eligibility_required",
    )


def analyze_reversals(
    bars: Mapping[date, PriceBar], sessions: tuple[date, ...], config: ReversalConfig
) -> ReversalResult:
    with financial_arithmetic():
        points = calculate_indicators(bars, sessions, config.as_of, config.indicators)
        events = []
        excluded = []
        for index, point in enumerate(points):
            if point.session_date < config.start:
                continue
            if point.missing_bar or point.bb_lower is None:
                excluded.append(point.session_date)
                continue
            bar = bars[point.session_date]
            if bar.low > point.bb_lower:
                continue
            rsi_volume = None
            if point.rsi_trough_confirmed is not None and point.relative_volume is not None:
                rsi_volume = (
                    point.rsi_trough_confirmed and point.relative_volume >= config.high_volume_ratio
                )
            bearish_cloud = None
            if point.supertrend_direction is not None and point.cloud_lower is not None:
                bearish_cloud = (
                    point.supertrend_direction == "down" and bar.close < point.cloud_lower
                )
            outcomes = []
            for horizon in config.horizons:
                end = index + horizon
                if end >= len(points):
                    outcomes.append(ReversalOutcome(horizon, None, "incomplete_horizon"))
                elif any(item.missing_bar for item in points[index : end + 1]):
                    outcomes.append(ReversalOutcome(horizon, None, "missing_price"))
                else:
                    value = bars[points[end].session_date].close / bar.close - 1
                    outcomes.append(ReversalOutcome(horizon, value))
            events.append(
                ReversalEvent(
                    point.session_date,
                    point.rsi_pivot_on,
                    rsi_volume,
                    bearish_cloud,
                    tuple(outcomes),
                )
            )
        cohorts: dict[str, list[bool | None]] = {
            "all_touches": [True for event in events],
            "confirmed_rsi_trough_high_volume": [event.rsi_volume for event in events],
            "bearish_supertrend_below_cloud": [event.bearish_cloud for event in events],
        }
        summaries = []
        for cohort, flags in cohorts.items():
            selected = [event for event, flag in zip(events, flags, strict=True) if flag is True]
            unknown = sum(flag is None for flag in flags)
            for horizon in config.horizons:
                values = [
                    outcome.return_fraction
                    for event in selected
                    for outcome in event.outcomes
                    if outcome.horizon == horizon and outcome.return_fraction is not None
                ]
                positive = sum(value > 0 for value in values)
                summaries.append(
                    ReversalSummary(
                        cohort,
                        horizon,
                        len(selected),
                        unknown,
                        len(values),
                        len(selected) - len(values),
                        positive,
                        len(values) - positive,
                        Decimal(positive) / len(values) if values else None,
                        sum(values, Decimal(0)) / len(values) if values else None,
                        median(values) if values else None,
                        len(values) < config.min_sample,
                    )
                )
        return ReversalResult(
            tuple(events),
            tuple(summaries),
            tuple(point.session_date for point in points if point.missing_bar),
            tuple(excluded),
        )
