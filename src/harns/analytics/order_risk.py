"""Close-time admission policy for fixed-size, long-only portfolio buys."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_DOWN, Decimal, localcontext
from typing import Literal
from uuid import UUID

from harns.analytics.arithmetic import financial_arithmetic
from harns.domain.reference import calendar_date, identifier


@dataclass(frozen=True)
class SharedOrderRiskPolicy:
    max_open_positions: int
    max_position_fraction: Decimal

    allow_partial: bool = False

    def __post_init__(self) -> None:
        if type(self.allow_partial) is not bool:
            raise ValueError("partial fill policy must be boolean")
        if type(self.max_open_positions) is not int or not 0 <= self.max_open_positions <= 30:
            raise ValueError("open position limit must be an integer in 0..30")
        fraction = self.max_position_fraction
        if not isinstance(fraction, Decimal) or not fraction.is_finite() or not 0 <= fraction <= 1:
            raise ValueError("position fraction limit must be a finite Decimal in 0..1")


@dataclass(frozen=True)
class PortfolioOrder:
    instrument_id: UUID
    signal_date: date
    quantity: int
    side: Literal["buy", "sell"] = "buy"

    def __post_init__(self) -> None:
        if self.side not in ("buy", "sell"):
            raise ValueError("unsupported order side")
        identifier(self.instrument_id)
        calendar_date(self.signal_date)
        if type(self.quantity) is not int or self.quantity < 1:
            raise ValueError("order quantity must be a positive integer")


@dataclass(frozen=True)
class PortfolioBuy(PortfolioOrder):
    side: Literal["buy", "sell"] = field(default="buy", init=False)


@dataclass(frozen=True)
class OrderDecision:
    order: PortfolioOrder
    status: Literal["accepted", "rejected", "unknown"]
    reason: str
    available_cash: Decimal | None = None
    estimated_debit: Decimal | None = None
    projected_position_count: int | None = None
    projected_largest_fraction: Decimal | None = None


def cash_after_debit(cash: Decimal, debit: Decimal) -> Decimal:
    """Subtract an affordable debit in the active context without creating buying power."""
    with localcontext() as context:
        context.rounding = ROUND_DOWN
        return cash - debit


def assess_buy(
    order: PortfolioOrder,
    policy: SharedOrderRiskPolicy,
    available_cash: Decimal,
    close_marks: Mapping[UUID, Decimal],
    order_mark: Decimal,
    estimated_debit: Decimal,
) -> OrderDecision:
    """Assess projected holdings from trusted close marks and the all-in order debit."""
    if order.instrument_id in close_marks:
        return OrderDecision(order, "rejected", "position_open", available_cash, estimated_debit)

    count = len(close_marks) + 1
    if estimated_debit > available_cash:
        return OrderDecision(
            order, "rejected", "insufficient_cash", available_cash, estimated_debit, count
        )
    if count > policy.max_open_positions:
        return OrderDecision(
            order, "rejected", "max_open_positions", available_cash, estimated_debit, count
        )

    with financial_arithmetic():
        holdings = sum(close_marks.values(), order_mark)
        equity = cash_after_debit(available_cash, estimated_debit) + holdings
        largest = max(order_mark, max(close_marks.values(), default=Decimal(0)))
        fraction = largest / equity
    if fraction > policy.max_position_fraction:
        return OrderDecision(
            order,
            "rejected",
            "max_position_fraction",
            available_cash,
            estimated_debit,
            count,
            fraction,
        )
    return OrderDecision(
        order, "accepted", "within_limits", available_cash, estimated_debit, count, fraction
    )
