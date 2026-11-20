"""Disclosure-window close returns over explicit availability and session inputs."""

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import (
    ROUND_HALF_EVEN,
    Context,
    Decimal,
    DivisionByZero,
    InvalidOperation,
    Overflow,
    localcontext,
)
from statistics import median

from harns.analytics.arithmetic import financial_arithmetic
from harns.domain.reference import calendar_date, code, instant, text


def _utc(value: datetime) -> datetime:
    instant(value)
    return value.astimezone(UTC)


@dataclass(frozen=True)
class SessionClose:
    session_date: date
    closed_at: datetime

    def __post_init__(self) -> None:
        calendar_date(self.session_date)
        object.__setattr__(self, "closed_at", _utc(self.closed_at))


@dataclass(frozen=True)
class DisclosureEvent:
    disclosure_id: int
    source_ref: str
    published_at: datetime | None
    known_at: datetime | None
    point_in_time_eligible: bool = False
    assumed_available_at: datetime | None = None

    def __post_init__(self) -> None:
        if type(self.disclosure_id) is not int or self.disclosure_id < 1:
            raise ValueError("disclosure identity must be a positive integer")
        text(self.source_ref, "source_ref")
        if type(self.point_in_time_eligible) is not bool:
            raise ValueError("disclosure eligibility must be explicit boolean")
        for name in ("published_at", "known_at", "assumed_available_at"):
            value = getattr(self, name)
            if value is not None:
                object.__setattr__(self, name, _utc(value))
        if (
            self.published_at is not None
            and self.known_at is not None
            and self.known_at < self.published_at
        ):
            raise ValueError("known time must not precede publication")
        if self.assumed_available_at is not None and any(
            value is not None and self.assumed_available_at < value
            for value in (self.published_at, self.known_at)
        ):
            raise ValueError("availability assumption must not precede source times")


@dataclass(frozen=True)
class DisclosureReactionConfig:
    symbol: str
    benchmark: str
    peers: tuple[str, ...]
    as_of: datetime
    horizons: tuple[int, ...] = (1, 5, 20)

    def __post_init__(self) -> None:
        code(self.symbol, "symbol")
        code(self.benchmark, "benchmark")
        if self.symbol == self.benchmark:
            raise ValueError("benchmark must differ from target")
        if (
            not isinstance(self.peers, tuple)
            or len(self.peers) < 2
            or len(set(self.peers)) != len(self.peers)
            or self.symbol in self.peers
            or self.benchmark in self.peers
        ):
            raise ValueError("at least two distinct peers excluding target and benchmark required")
        for symbol in self.peers:
            code(symbol, "peer")
        object.__setattr__(self, "as_of", _utc(self.as_of))
        if (
            not isinstance(self.horizons, tuple)
            or not self.horizons
            or any(type(value) is not int or value < 1 for value in self.horizons)
            or tuple(sorted(set(self.horizons))) != self.horizons
        ):
            raise ValueError("horizons must be increasing unique positive session counts")


@dataclass(frozen=True)
class ReactionOutcome:
    horizon: int
    end_session: date | None = None
    stock_return: Decimal | None = None
    benchmark_return: Decimal | None = None
    peer_median_return: Decimal | None = None
    benchmark_difference: Decimal | None = None
    sector_difference: Decimal | None = None
    reason: str | None = None
    missing_symbols: tuple[str, ...] = ()


@dataclass(frozen=True)
class DisclosureReaction:
    disclosure_id: int
    source_ref: str
    published_at: datetime | None
    known_at: datetime | None
    point_in_time_eligible: bool
    anchor_session: date | None
    outcomes: tuple[ReactionOutcome, ...]
    reason: str | None = None
    availability_used_at: datetime | None = None
    availability_basis: str | None = None


@dataclass(frozen=True)
class DisclosureReactionResult:
    events: tuple[DisclosureReaction, ...]
    warnings: tuple[str, ...] = (
        "external_price_session_and_disclosure_verification_required",
        "intraday_windows_include_prepublication_same_day_movement",
        "overlapping_disclosures_and_other_events_may_confound_returns",
        "peer_median_is_not_an_investable_portfolio",
        "horizon_return_difference_not_daily_car_or_fitted_market_model",
        "no_significance_causality_or_executable_fill_claim",
    )


@dataclass(frozen=True)
class DisclosureHorizonSummary:
    horizon: int
    event_count: int
    completed: int
    incomplete: int
    exclusions: tuple[tuple[str, int], ...]
    positive_stock_returns: int
    positive_benchmark_differences: int
    positive_sector_differences: int
    mean_stock_return: Decimal | None
    median_stock_return: Decimal | None
    mean_benchmark_difference: Decimal | None
    median_benchmark_difference: Decimal | None
    mean_sector_difference: Decimal | None
    median_sector_difference: Decimal | None


def summarize_disclosure_reactions(
    result: DisclosureReactionResult, horizons: tuple[int, ...]
) -> tuple[DisclosureHorizonSummary, ...]:
    """Describe calculator-produced events; no fundamental or causal grouping is inferred."""
    summaries = []
    with financial_arithmetic():
        for horizon in horizons:
            excluded: Counter[str] = Counter()
            values: list[tuple[Decimal, Decimal, Decimal]] = []
            for event in result.events:
                outcome = next(item for item in event.outcomes if item.horizon == horizon)
                stock, benchmark, sector = (
                    outcome.stock_return,
                    outcome.benchmark_difference,
                    outcome.sector_difference,
                )
                if outcome.reason is not None:
                    excluded[outcome.reason] += 1
                elif stock is None or benchmark is None or sector is None:
                    excluded["unavailable_outcome_values"] += 1
                else:
                    values.append((stock, benchmark, sector))
            stocks = [item[0] for item in values]
            benchmarks = [item[1] for item in values]
            sectors = [item[2] for item in values]
            count = len(values)
            summaries.append(
                DisclosureHorizonSummary(
                    horizon,
                    len(result.events),
                    count,
                    len(result.events) - count,
                    tuple(sorted(excluded.items())),
                    sum(value > 0 for value in stocks),
                    sum(value > 0 for value in benchmarks),
                    sum(value > 0 for value in sectors),
                    sum(stocks, Decimal(0)) / count if count else None,
                    median(stocks) if count else None,
                    sum(benchmarks, Decimal(0)) / count if count else None,
                    median(benchmarks) if count else None,
                    sum(sectors, Decimal(0)) / count if count else None,
                    median(sectors) if count else None,
                )
            )
    return tuple(summaries)


@dataclass(frozen=True)
class DisclosureOverlapSensitivity:
    all_windows: DisclosureHorizonSummary
    nonoverlapping_windows: DisclosureHorizonSummary
    retained_disclosure_ids: tuple[int, ...]
    overlapping_disclosure_ids: tuple[int, ...]


def disclosure_overlap_sensitivity(
    result: DisclosureReactionResult, horizons: tuple[int, ...]
) -> tuple[DisclosureOverlapSensitivity, ...]:
    """Compare complete windows before and after removing intersecting intervals."""
    comparisons = []
    for summary in summarize_disclosure_reactions(result, horizons):
        candidates = []
        for event in result.events:
            outcome = next(item for item in event.outcomes if item.horizon == summary.horizon)
            if outcome.reason is not None or any(
                value is None
                for value in (
                    outcome.stock_return,
                    outcome.benchmark_difference,
                    outcome.sector_difference,
                )
            ):
                continue
            anchor, end = event.anchor_session, outcome.end_session
            if anchor is None or end is None or end <= anchor:
                raise ValueError("completed disclosure outcome requires an ordered window")
            candidates.append((anchor, event.disclosure_id, end, event))
        kept: list[DisclosureReaction] = []
        excluded = []
        previous_end = None
        for anchor, disclosure_id, end, event in sorted(candidates, key=lambda row: row[:2]):
            if previous_end is not None and anchor <= previous_end:
                excluded.append(disclosure_id)
                continue
            kept.append(event)
            previous_end = end
        (nonoverlapping,) = summarize_disclosure_reactions(
            DisclosureReactionResult(tuple(kept)), (summary.horizon,)
        )
        comparisons.append(
            DisclosureOverlapSensitivity(
                summary,
                nonoverlapping,
                tuple(event.disclosure_id for event in kept),
                tuple(excluded),
            )
        )
    return tuple(comparisons)


def analyze_disclosure_reactions(
    prices: Mapping[str, Mapping[date, Decimal]],
    sessions: tuple[SessionClose, ...],
    disclosures: tuple[DisclosureEvent, ...],
    config: DisclosureReactionConfig,
    *,
    descriptive: bool = False,
) -> DisclosureReactionResult:
    if any(
        earlier.session_date >= later.session_date or earlier.closed_at >= later.closed_at
        for earlier, later in zip(sessions, sessions[1:], strict=False)
    ):
        raise ValueError("session dates and close instants must be strictly increasing")
    if len({item.disclosure_id for item in disclosures}) != len(disclosures):
        raise ValueError("duplicate disclosure identity")
    visible = tuple(item for item in sessions if item.closed_at <= config.as_of)
    selected = (config.symbol, config.benchmark, *config.peers)
    for symbol in selected:
        series = prices.get(symbol, {})
        for session in visible:
            if session.session_date not in series:
                continue
            value = series[session.session_date]
            if not isinstance(value, Decimal) or not value.is_finite() or value <= 0:
                raise ValueError("prices must be positive finite decimals")
    with localcontext(
        Context(
            prec=28,
            rounding=ROUND_HALF_EVEN,
            Emin=-999999,
            Emax=999999,
            capitals=1,
            clamp=0,
            flags=[],
            traps=[InvalidOperation, DivisionByZero, Overflow],
        )
    ):
        events = []
        for disclosure in disclosures:
            reason = None
            anchor = None
            available = None
            basis = None
            if (
                disclosure.published_at is not None
                and disclosure.known_at is not None
                and disclosure.point_in_time_eligible
            ):
                available, basis = disclosure.known_at, "verified_known_time"
            elif descriptive and disclosure.assumed_available_at is not None:
                available, basis = disclosure.assumed_available_at, "assumed_reported_time"
            elif disclosure.published_at is None or disclosure.known_at is None:
                reason = "unknown_disclosure_time"
            else:
                reason = "ineligible_disclosure"
            if available is not None and available > config.as_of:
                reason = "disclosure_after_cutoff"
            elif available is not None:
                anchor = next(
                    (
                        index
                        for index in range(len(visible) - 1, -1, -1)
                        if visible[index].closed_at <= available
                    ),
                    None,
                )
                if anchor is None:
                    reason = "missing_anchor_session"
            if reason is not None:
                outcomes = tuple(ReactionOutcome(h, reason=reason) for h in config.horizons)
            else:
                assert anchor is not None
                outcomes = tuple(
                    _outcome(prices, visible, selected, anchor, horizon)
                    for horizon in config.horizons
                )
            events.append(
                DisclosureReaction(
                    disclosure.disclosure_id,
                    disclosure.source_ref,
                    disclosure.published_at,
                    disclosure.known_at,
                    disclosure.point_in_time_eligible,
                    visible[anchor].session_date if anchor is not None else None,
                    outcomes,
                    reason,
                    available,
                    basis,
                )
            )
    return DisclosureReactionResult(tuple(events))


def _outcome(
    prices: Mapping[str, Mapping[date, Decimal]],
    sessions: tuple[SessionClose, ...],
    selected: tuple[str, ...],
    anchor: int,
    horizon: int,
) -> ReactionOutcome:
    endpoint = anchor + horizon
    if endpoint >= len(sessions):
        return ReactionOutcome(horizon, reason="incomplete_horizon")
    start, end = sessions[anchor].session_date, sessions[endpoint].session_date
    missing = tuple(
        sorted(
            symbol
            for symbol in selected
            if any(
                session.session_date not in prices.get(symbol, {})
                for session in sessions[anchor : endpoint + 1]
            )
        )
    )
    if missing:
        return ReactionOutcome(horizon, end, reason="missing_price", missing_symbols=missing)
    returns = tuple(prices[symbol][end] / prices[symbol][start] - 1 for symbol in selected)
    stock, benchmark = returns[:2]
    sector = median(returns[2:])
    return ReactionOutcome(
        horizon, end, stock, benchmark, sector, stock - benchmark, stock - sector
    )
