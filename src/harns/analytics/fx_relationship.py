"""Descriptive paired stock/indicative FX returns on an explicit session grid.

Pearson definition: https://www.itl.nist.gov/div898/handbook/eda/section3/eda35b.htm
FX inputs must already mean TRY per one foreign currency unit.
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


@dataclass(frozen=True)
class FxRelationshipConfig:
    start: date
    as_of: date
    minimum_pairs: int = 20

    def __post_init__(self) -> None:
        if type(self.start) is not date or type(self.as_of) is not date:
            raise ValueError("start and as_of must be dates")
        if self.start > self.as_of:
            raise ValueError("start must not follow as_of")
        if type(self.minimum_pairs) is not int or self.minimum_pairs < 2:
            raise ValueError("minimum_pairs must be an integer at least two")


@dataclass(frozen=True)
class FxReturnPair:
    previous_date: date
    date: date
    stock_return: Decimal
    fx_return: Decimal


@dataclass(frozen=True)
class FxPairExclusion:
    date: date
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class FxQuadrantCounts:
    """Strict positive/negative quadrants; either zero belongs only to zero_pairs."""

    fx_up_stock_up: int
    fx_up_stock_down: int
    fx_down_stock_up: int
    fx_down_stock_down: int
    zero_pairs: int


@dataclass(frozen=True)
class FxRelationshipReport:
    config: FxRelationshipConfig
    pairs: tuple[FxReturnPair, ...]
    exclusions: tuple[FxPairExclusion, ...]
    pair_count: int
    mean_stock_return: Decimal | None
    mean_fx_return: Decimal | None
    correlation: Decimal | None
    reason: str | None
    quadrant_counts: FxQuadrantCounts
    limitations: tuple[str, ...] = (
        "FX levels are indicative TRY per foreign currency unit, not executable quotes",
        "source eligibility, corporate actions and historical availability require caller gates",
        "paired market returns are not certified independent observations",
        "descriptive association does not establish causation or an investment recommendation",
    )


def _levels(
    values: Mapping[date, Decimal], as_of: date, sessions: set[date]
) -> dict[date, Decimal]:
    result: dict[date, Decimal] = {}
    for day, value in values.items():
        if type(day) is not date:
            raise ValueError("level keys must be dates")
        if day > as_of:
            continue
        if day not in sessions:
            raise ValueError("nonfuture level dates must belong to the session grid")
        if not isinstance(value, Decimal) or not value.is_finite() or value <= 0:
            raise ValueError("levels must be finite positive Decimals")
        result[day] = value
    return result


def analyze_fx_relationship(
    prices: Mapping[date, Decimal],
    fx: Mapping[date, Decimal],
    sessions: tuple[date, ...],
    config: FxRelationshipConfig,
) -> FxRelationshipReport:
    """Pair simple returns only across adjacent scheduled dates, without filling gaps.

    The window includes return end dates from start through as_of. One immediately
    preceding scheduled date can supply initial levels. Future levels are ignored
    before value validation; all supplied nonfuture levels must be valid.
    """
    if not isinstance(config, FxRelationshipConfig):
        raise ValueError("config must be an FxRelationshipConfig")
    if any(type(day) is not date for day in sessions):
        raise ValueError("sessions must contain dates")
    if tuple(sorted(set(sessions))) != sessions:
        raise ValueError("sessions must be sorted and unique")
    grid = [day for day in sessions if day <= config.as_of]
    stock = _levels(prices, config.as_of, set(grid))
    rates = _levels(fx, config.as_of, set(grid))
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
            pairs: list[FxReturnPair] = []
            exclusions: list[FxPairExclusion] = []
            for index, day in enumerate(grid):
                if day < config.start:
                    continue
                if index == 0:
                    exclusions.append(FxPairExclusion(day, ("no_previous_session",)))
                    continue
                previous = grid[index - 1]
                reasons = tuple(
                    reason
                    for series, point, reason in (
                        (stock, previous, "missing_stock_previous"),
                        (stock, day, "missing_stock_current"),
                        (rates, previous, "missing_fx_previous"),
                        (rates, day, "missing_fx_current"),
                    )
                    if point not in series
                )
                if reasons:
                    exclusions.append(FxPairExclusion(day, reasons))
                    continue
                pairs.append(
                    FxReturnPair(
                        previous,
                        day,
                        stock[day] / stock[previous] - 1,
                        rates[day] / rates[previous] - 1,
                    )
                )
            count = len(pairs)
            stock_mean = sum((p.stock_return for p in pairs), Decimal(0)) / count if count else None
            fx_mean = sum((p.fx_return for p in pairs), Decimal(0)) / count if count else None
            correlation = None
            reason: str | None = "insufficient_sample"
            if count >= config.minimum_pairs:
                assert stock_mean is not None and fx_mean is not None
                stock_ss = sum(((p.stock_return - stock_mean) ** 2 for p in pairs), Decimal(0))
                fx_ss = sum(((p.fx_return - fx_mean) ** 2 for p in pairs), Decimal(0))
                if stock_ss == 0 or fx_ss == 0:
                    reason = "zero_variance"
                else:
                    covariance = sum(
                        ((p.stock_return - stock_mean) * (p.fx_return - fx_mean) for p in pairs),
                        Decimal(0),
                    )
                    correlation = covariance / (stock_ss.sqrt() * fx_ss.sqrt())
                    correlation = min(Decimal(1), max(Decimal(-1), correlation))
                    reason = None
            quadrants = FxQuadrantCounts(
                sum(p.fx_return > 0 and p.stock_return > 0 for p in pairs),
                sum(p.fx_return > 0 and p.stock_return < 0 for p in pairs),
                sum(p.fx_return < 0 and p.stock_return > 0 for p in pairs),
                sum(p.fx_return < 0 and p.stock_return < 0 for p in pairs),
                sum(p.fx_return == 0 or p.stock_return == 0 for p in pairs),
            )
            return FxRelationshipReport(
                config,
                tuple(pairs),
                tuple(exclusions),
                count,
                stock_mean,
                fx_mean,
                correlation,
                reason,
                quadrants,
            )
    except DecimalException as exc:
        raise ValueError("FX relationship arithmetic exceeds the supported Decimal range") from exc
