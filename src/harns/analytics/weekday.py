"""Fixed weekday event study with Wednesday-only selection and separate outcomes."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from itertools import pairwise
from statistics import median

from harns.analytics.arithmetic import financial_arithmetic
from harns.domain.reference import calendar_date


@dataclass(frozen=True)
class WeekdayConfig:
    start: date
    split: date
    as_of: date
    per_side_cost_bps: Decimal

    def __post_init__(self) -> None:
        for day in (self.start, self.split, self.as_of):
            calendar_date(day)
        if self.start > self.as_of or self.split <= self.start:
            raise ValueError("require start <= as_of and split > start")
        if not self.per_side_cost_bps.is_finite() or not 0 <= self.per_side_cost_bps < 10000:
            raise ValueError("per-side cost must be finite basis points in [0, 10000)")


@dataclass(frozen=True)
class WeekdayEvent:
    detected_on: date
    period: str
    gross_return: Decimal | None
    cost_sensitivity_return: Decimal | None
    full_pattern_match: bool | None
    reason: str | None


@dataclass(frozen=True)
class ExcludedWeek:
    week_start: date
    reason: str


@dataclass(frozen=True)
class WeekdaySummary:
    period: str
    eligible_weeks: int
    selected: int
    completed: int
    incomplete: int
    full_pattern_matches: int
    positive: int
    nonpositive: int
    positive_endpoint_rate: Decimal | None
    full_pattern_failures: int
    full_pattern_match_rate: Decimal | None
    mean_return: Decimal | None
    median_return: Decimal | None
    mean_cost_sensitivity_return: Decimal | None
    median_cost_sensitivity_return: Decimal | None
    unconditional_completed: int
    unconditional_mean_return: Decimal | None
    unconditional_median_return: Decimal | None


@dataclass(frozen=True)
class WeekdayResult:
    events: tuple[WeekdayEvent, ...]
    summaries: tuple[WeekdaySummary, ...]
    exclusions: tuple[ExcludedWeek, ...]
    warnings: tuple[str, ...] = (
        "multiple_testing_and_sample_uncertainty",
        "no_significance_or_stability_claim",
        "hypothetical_close_cost_sensitivity_not_trading_backtest",
        "source_point_in_time_eligibility_requires_external_verification",
    )


def analyze_weekday(
    prices: Mapping[date, Decimal],
    sessions: tuple[date, ...],
    config: WeekdayConfig,
) -> WeekdayResult:
    with financial_arithmetic():
        return _measure(prices, sessions, config)


def _measure(
    prices: Mapping[date, Decimal], sessions: tuple[date, ...], config: WeekdayConfig
) -> WeekdayResult:
    if tuple(sorted(set(sessions))) != sessions:
        raise ValueError("sessions must be sorted and unique")
    for day in sessions:
        calendar_date(day)
        if day.weekday() >= 5:
            raise ValueError("weekday study requires a Monday–Friday market schedule")
    grid = {day: index for index, day in enumerate(sessions)}
    for day, price in prices.items():
        calendar_date(day)
        if day > config.as_of:
            continue
        if day not in grid:
            raise ValueError("non-session price label")
        if not price.is_finite() or price <= 0:
            raise ValueError("prices must be positive finite decimals")

    events: list[WeekdayEvent] = []
    excluded: list[ExcludedWeek] = []
    eligible = {"in_sample": 0, "out_of_sample": 0}
    baseline: dict[str, list[Decimal]] = {key: [] for key in eligible}
    monday = config.start - timedelta(days=config.start.weekday())
    cost = config.per_side_cost_bps / 10000
    while monday <= config.as_of:
        week = tuple(monday + timedelta(days=index) for index in range(5))
        wednesday, friday = week[2], week[4]
        reason = None
        if monday < config.start:
            reason = "partial_start_week"
        elif monday < config.split <= friday:
            reason = "split_boundary_week"
        elif wednesday > config.as_of:
            reason = "incomplete_condition_window"
        elif any(day not in grid for day in week if day <= config.as_of):
            reason = "non_five_session_week"
        if reason is not None:
            excluded.append(ExcludedWeek(monday, reason))
            monday += timedelta(days=7)
            continue
        period = "in_sample" if wednesday < config.split else "out_of_sample"
        index = grid[monday]
        condition_days = (sessions[index - 1], *week[:3]) if index else ()
        if not condition_days or any(day not in prices for day in condition_days):
            excluded.append(ExcludedWeek(monday, "missing_condition_price"))
            monday += timedelta(days=7)
            continue
        selected = all(
            prices[later] < prices[earlier] for earlier, later in pairwise(condition_days)
        )
        eligible[period] += 1
        gross, net, matched = None, None, None
        if friday > config.as_of:
            reason = "incomplete_outcome_window"
        elif any(day not in prices for day in week[3:]):
            reason = "missing_outcome_price"
        else:
            gross = prices[friday] / prices[wednesday] - 1
            net = (1 + gross) * (1 - cost) / (1 + cost) - 1
            matched = prices[week[3]] > prices[wednesday] and prices[friday] > prices[week[3]]
            baseline[period].append(gross)
        if selected:
            events.append(WeekdayEvent(wednesday, period, gross, net, matched, reason))
        monday += timedelta(days=7)

    def mean(values: list[Decimal]) -> Decimal | None:
        return sum(values, Decimal(0)) / len(values) if values else None

    summaries = []
    for period in eligible:
        chosen = [event for event in events if event.period == period]
        values = [event.gross_return for event in chosen if event.gross_return is not None]
        costs = [
            event.cost_sensitivity_return
            for event in chosen
            if event.cost_sensitivity_return is not None
        ]
        positive = sum(value > 0 for value in values)
        matches = sum(event.full_pattern_match is True for event in chosen)
        unconditional = baseline[period]
        summaries.append(
            WeekdaySummary(
                period,
                eligible[period],
                len(chosen),
                len(values),
                len(chosen) - len(values),
                matches,
                positive,
                len(values) - positive,
                Decimal(positive) / len(values) if values else None,
                len(values) - matches,
                Decimal(matches) / len(values) if values else None,
                mean(values),
                median(values) if values else None,
                mean(costs),
                median(costs) if costs else None,
                len(unconditional),
                mean(unconditional),
                median(unconditional) if unconditional else None,
            )
        )
    return WeekdayResult(tuple(events), tuple(summaries), tuple(excluded))
