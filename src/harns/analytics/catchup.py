"""Price-only sector lag event study; peer medians are not investable portfolios."""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal
from statistics import median

from harns.analytics.arithmetic import financial_arithmetic
from harns.analytics.statistics import WilsonInterval, wilson_interval
from harns.domain.reference import calendar_date


@dataclass(frozen=True)
class CatchUpConfig:
    start: date
    as_of: date
    lookback: int = 20
    horizons: tuple[int, ...] = (5, 10, 20)
    lag_threshold: Decimal = Decimal("0.05")
    sector_strength_min: Decimal = Decimal(0)
    reference: str = "other_peers"

    def __post_init__(self) -> None:
        calendar_date(self.start)
        calendar_date(self.as_of)
        if self.start > self.as_of:
            raise ValueError("start must not follow as_of")
        if type(self.lookback) is not int or self.lookback < 1:
            raise ValueError("lookback must be a positive session count")
        if (
            not isinstance(self.horizons, tuple)
            or not self.horizons
            or any(type(horizon) is not int or horizon < 1 for horizon in self.horizons)
            or tuple(sorted(set(self.horizons))) != self.horizons
        ):
            raise ValueError("horizons must be increasing unique positive session counts")
        if not self.lag_threshold.is_finite() or self.lag_threshold <= 0:
            raise ValueError("lag_threshold must be a positive finite return fraction")
        if not self.sector_strength_min.is_finite():
            raise ValueError("sector_strength_min must be finite")
        if self.reference not in ("other_peers", "selected_group"):
            raise ValueError("reference must be other_peers or selected_group")


@dataclass(frozen=True)
class RelativeRank:
    symbol: str
    stock_return: Decimal
    reference_return: Decimal
    gap: Decimal


@dataclass(frozen=True)
class ForwardOutcome:
    horizon: int
    relative_return: Decimal | None
    gap_closed: bool | None
    reason: str | None = None


@dataclass(frozen=True)
class CatchUpEvent:
    symbol: str
    detected_on: date
    initial_gap: Decimal
    outcomes: tuple[ForwardOutcome, ...]


@dataclass(frozen=True)
class OutcomeSummary:
    symbol: str
    horizon: int
    completed: int
    incomplete: int
    positive: int
    nonpositive: int
    closed_gaps: int
    unclosed_gaps: int
    positive_relative_return_rate: Decimal | None
    gap_closure_rate: Decimal | None
    unclosed_gap_rate: Decimal | None
    mean_relative_return: Decimal | None
    median_relative_return: Decimal | None


@dataclass(frozen=True)
class CatchUpResult:
    latest_session: date | None
    ranking: tuple[RelativeRank, ...]
    events: tuple[CatchUpEvent, ...]
    summaries: tuple[OutcomeSummary, ...]
    suppressed_events: int
    excluded_signal_dates: tuple[date, ...]


@dataclass(frozen=True)
class CatchUpUncertainty:
    symbol: str
    horizon: int
    completed: int
    positive_relative_interval: WilsonInterval
    gap_closure_interval: WilsonInterval


@dataclass(frozen=True)
class CatchUpPeriod:
    period: str
    start: date
    as_of: date
    result: CatchUpResult
    uncertainty: tuple[CatchUpUncertainty, ...]


PARTITION_WARNINGS = (
    "in_sample_outcomes_censored_before_split",
    "selection_suppression_resets_at_split_with_historical_warmup",
    "nominal_intervals_do_not_certify_independent_trials",
    "selected_events_and_common_peers_can_be_dependent",
    "chronological_oos_not_certified_untouched_holdout",
    "no_significance_stability_or_candidate_certification",
)


@dataclass(frozen=True)
class CatchUpPartitions:
    periods: tuple[CatchUpPeriod, ...]
    warnings: tuple[str, ...] = PARTITION_WARNINGS


def analyze_catchup_partitions(
    prices: Mapping[str, Mapping[date, Decimal]],
    sessions: tuple[date, ...],
    config: CatchUpConfig,
    split: date,
) -> CatchUpPartitions:
    calendar_date(split)
    if not config.start < split <= config.as_of:
        raise ValueError("require start < split <= as_of")
    periods = []
    for label, part in (
        ("in_sample", replace(config, as_of=split - timedelta(days=1))),
        ("out_of_sample", replace(config, start=split)),
    ):
        result = analyze_catchup(prices, sessions, part)
        uncertainty = tuple(
            CatchUpUncertainty(
                row.symbol,
                row.horizon,
                row.completed,
                wilson_interval(row.positive, row.completed),
                wilson_interval(row.closed_gaps, row.completed),
            )
            for row in result.summaries
        )
        periods.append(CatchUpPeriod(label, part.start, part.as_of, result, uncertainty))
    return CatchUpPartitions(tuple(periods))


def analyze_catchup(
    prices: Mapping[str, Mapping[date, Decimal]],
    sessions: tuple[date, ...],
    config: CatchUpConfig,
) -> CatchUpResult:
    with financial_arithmetic():
        return _measure_catchup(prices, sessions, config)


def _measure_catchup(
    prices: Mapping[str, Mapping[date, Decimal]],
    sessions: tuple[date, ...],
    config: CatchUpConfig,
) -> CatchUpResult:
    if len(prices) < 2:
        raise ValueError("at least two explicitly selected peers are required")
    if tuple(sorted(set(sessions))) != sessions:
        raise ValueError("sessions must be sorted and unique")
    for day in sessions:
        calendar_date(day)
    days = tuple(day for day in sessions if day <= config.as_of)
    for series in prices.values():
        for day, value in series.items():
            if day <= config.as_of and (not value.is_finite() or value <= 0):
                raise ValueError("prices must be positive finite decimals")
    symbols = tuple(sorted(prices))

    def complete(start: int, end: int) -> bool:
        return all(day in prices[symbol] for symbol in symbols for day in days[start : end + 1])

    def ranks(start: int, end: int) -> tuple[RelativeRank, ...]:
        returns = {
            symbol: prices[symbol][days[end]] / prices[symbol][days[start]] - 1
            for symbol in symbols
        }
        result = []
        for symbol in symbols:
            reference_return = median(
                [
                    value
                    for peer, value in returns.items()
                    if config.reference == "selected_group" or peer != symbol
                ]
            )
            result.append(
                RelativeRank(
                    symbol, returns[symbol], reference_return, returns[symbol] - reference_return
                )
            )
        return tuple(sorted(result, key=lambda item: (item.gap, item.symbol)))

    events = []
    suppressed, excluded = 0, []
    blocked_through = dict.fromkeys(symbols, -1)
    ranking: tuple[RelativeRank, ...] = ()
    for index in range(config.lookback, len(days)):
        if not complete(index - config.lookback, index):
            if days[index] >= config.start:
                excluded.append(days[index])
            continue
        current = ranks(index - config.lookback, index)
        if index == len(days) - 1:
            ranking = current
        if days[index] < config.start:
            continue
        for rank in current:
            if (
                rank.gap > -config.lag_threshold
                or rank.reference_return <= config.sector_strength_min
            ):
                continue
            if index <= blocked_through[rank.symbol]:
                suppressed += 1
                continue
            outcomes = []
            for horizon in config.horizons:
                end = index + horizon
                if end >= len(days):
                    outcomes.append(ForwardOutcome(horizon, None, None, "incomplete_horizon"))
                elif not complete(index, end):
                    outcomes.append(ForwardOutcome(horizon, None, None, "missing_price"))
                else:
                    forward = next(item for item in ranks(index, end) if item.symbol == rank.symbol)
                    extended = next(
                        item
                        for item in ranks(index - config.lookback, end)
                        if item.symbol == rank.symbol
                    )
                    outcomes.append(ForwardOutcome(horizon, forward.gap, extended.gap >= 0))
            events.append(CatchUpEvent(rank.symbol, days[index], rank.gap, tuple(outcomes)))
            blocked_through[rank.symbol] = index + max(config.horizons)
    summaries = []
    for symbol in symbols:
        selected = [event for event in events if event.symbol == symbol]
        for horizon in config.horizons:
            outcomes = [
                outcome
                for event in selected
                for outcome in event.outcomes
                if outcome.horizon == horizon
            ]
            values = [
                outcome.relative_return
                for outcome in outcomes
                if outcome.relative_return is not None
            ]
            positive = sum(value > 0 for value in values)
            closed = sum(outcome.gap_closed is True for outcome in outcomes)
            summaries.append(
                OutcomeSummary(
                    symbol,
                    horizon,
                    len(values),
                    len(outcomes) - len(values),
                    positive,
                    len(values) - positive,
                    closed,
                    len(values) - closed,
                    Decimal(positive) / len(values) if values else None,
                    Decimal(closed) / len(values) if values else None,
                    Decimal(len(values) - closed) / len(values) if values else None,
                    sum(values, Decimal(0)) / len(values) if values else None,
                    median(values) if values else None,
                )
            )
    return CatchUpResult(
        days[-1] if days else None,
        ranking,
        tuple(events),
        tuple(summaries),
        suppressed,
        tuple(excluded),
    )
