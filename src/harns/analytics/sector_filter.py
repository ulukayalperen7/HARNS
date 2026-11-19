"""Causal course-peer entry evidence; no source eligibility or profitability certification."""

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
from statistics import median
from typing import Literal

from harns.domain.reference import calendar_date


@dataclass(frozen=True)
class SectorEntryConfig:
    lookback: int
    minimum_lag: Decimal

    def __post_init__(self) -> None:
        if type(self.lookback) is not int or self.lookback < 1:
            raise ValueError("lookback must be a positive integer session count")
        if (
            not isinstance(self.minimum_lag, Decimal)
            or not self.minimum_lag.is_finite()
            or self.minimum_lag < 0
        ):
            raise ValueError("minimum_lag must be a nonnegative finite Decimal return fraction")


@dataclass(frozen=True)
class PeerCoverage:
    peer_id: str
    return_fraction: Decimal | None
    expected_session_count: int
    observed_session_count: int
    missing_sessions: tuple[date, ...]
    complete: bool


@dataclass(frozen=True)
class SectorEntryDecision:
    session_date: date
    status: Literal["pass", "fail", "unknown"]
    reason: str
    selected_peer_count: int
    target_return: Decimal | None
    peers: tuple[PeerCoverage, ...]
    peer_median_return: Decimal | None
    lag_gap: Decimal | None
    window_start: date | None
    window_end: date
    window_sessions: tuple[date, ...]
    expected_session_count: int
    target_observed_session_count: int
    target_missing_sessions: tuple[date, ...]
    warnings: tuple[str, ...]


def evaluate_sector_entries(
    target: Mapping[date, Decimal],
    peers: Mapping[str, Mapping[date, Decimal]],
    sessions: tuple[date, ...],
    decision_days: tuple[date, ...],
    as_of: date,
    config: SectorEntryConfig,
) -> tuple[SectorEntryDecision, ...]:
    """Require a complete trailing grid for the target and every explicitly selected peer.

    Lookback counts return intervals, so each window requires lookback+1 closes.
    Decisions are returned chronologically; future level contents are never inspected.
    """
    calendar_date(as_of)
    for day in sessions:
        calendar_date(day)
    if not isinstance(sessions, tuple) or tuple(sorted(set(sessions))) != sessions:
        raise ValueError("sessions must be a sorted unique tuple")
    grid = frozenset(sessions)
    for day in decision_days:
        calendar_date(day)
        if day not in grid:
            raise ValueError("decision dates must belong to the independent session grid")
    if not isinstance(decision_days, tuple) or len(set(decision_days)) != len(decision_days):
        raise ValueError("decision dates must be a unique tuple")
    if any(not isinstance(peer_id, str) or not peer_id for peer_id in peers):
        raise ValueError("selected peer identifiers must be nonempty strings")
    for levels in (target, *peers.values()):
        for day, value in levels.items():
            calendar_date(day)
            if day > as_of:
                continue
            if day not in grid:
                raise ValueError("nonfuture levels must belong to the independent session grid")
            if not isinstance(value, Decimal) or not value.is_finite() or value <= 0:
                raise ValueError("nonfuture levels must be finite positive Decimal values")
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
            return _evaluate(target, peers, sessions, decision_days, as_of, config)
    except (DecimalException, OverflowError) as error:
        raise ValueError("sector entry inputs exceed supported decimal arithmetic range") from error


def _evaluate(
    target: Mapping[date, Decimal],
    peers: Mapping[str, Mapping[date, Decimal]],
    sessions: tuple[date, ...],
    decision_days: tuple[date, ...],
    as_of: date,
    config: SectorEntryConfig,
) -> tuple[SectorEntryDecision, ...]:
    positions = {day: index for index, day in enumerate(sessions)}
    peer_ids = tuple(sorted(peers))
    warnings: tuple[str, ...] = (
        "source_eligibility_and_historical_classification_not_certified",
        "selected_cohort_peer_price_returns_not_profitability_or_sector_wide_confirmation",
    )
    if len(peer_ids) == 1:
        warnings += ("single_observed_peer_not_sector_wide_confirmation",)
    decisions = []
    for day in sorted(day for day in decision_days if day <= as_of):
        index = positions[day]
        ready = index >= config.lookback
        window = sessions[max(0, index - config.lookback) : index + 1]
        target_missing = tuple(session for session in window if session not in target)
        target_return = (
            target[day] / target[window[0]] - 1 if ready and not target_missing else None
        )
        coverage = []
        for peer_id in peer_ids:
            levels = peers[peer_id]
            missing = tuple(session for session in window if session not in levels)
            complete = ready and not missing
            coverage.append(
                PeerCoverage(
                    peer_id,
                    levels[day] / levels[window[0]] - 1 if complete else None,
                    config.lookback + 1,
                    len(window) - len(missing),
                    missing,
                    complete,
                )
            )
        peer_returns = [
            peer.return_fraction for peer in coverage if peer.return_fraction is not None
        ]
        peer_median = (
            median(peer_returns) if peer_ids and len(peer_returns) == len(peer_ids) else None
        )
        gap = (
            target_return - peer_median
            if target_return is not None and peer_median is not None
            else None
        )
        status: Literal["pass", "fail", "unknown"] = "unknown"
        if not peer_ids:
            reason = "no_within_cohort_peer"
        elif not ready:
            reason = "insufficient_history"
        elif target_missing:
            reason = "missing_target_history"
        elif any(not peer.complete for peer in coverage):
            reason = "missing_peer_history"
        else:
            assert peer_median is not None and gap is not None
            if peer_median <= 0:
                status, reason = "fail", "nonpositive_peer_median"
            elif gap > -config.minimum_lag:
                status, reason = "fail", "insufficient_lag"
            else:
                status, reason = "pass", "lag_with_positive_peer_strength"
        decisions.append(
            SectorEntryDecision(
                day,
                status,
                reason,
                len(peer_ids),
                target_return,
                tuple(coverage),
                peer_median,
                gap,
                window[0] if ready else None,
                day,
                window,
                config.lookback + 1,
                len(window) - len(target_missing),
                target_missing,
                warnings,
            )
        )
    return tuple(decisions)
