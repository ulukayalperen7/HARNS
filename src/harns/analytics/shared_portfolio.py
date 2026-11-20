"""Offline shared-cash portfolio simulation for close-derived buy candidates."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from harns.analytics.arithmetic import financial_arithmetic
from harns.analytics.backtest import Fill
from harns.analytics.order_risk import (
    BuyDecision,
    PortfolioBuy,
    SharedOrderRiskPolicy,
    assess_buy,
    cash_after_debit,
)
from harns.domain.prices import PriceBar
from harns.domain.reference import calendar_date, identifier
from harns.domain.strategies import DailyBacktestConfig

SHARED_PORTFOLIO_VERSION = "1"


@dataclass(frozen=True)
class BuyExecution:
    order: PortfolioBuy
    session_date: date | None
    status: Literal["filled", "unfilled", "unknown", "pending"]
    reason: str
    fill: Fill | None = None


@dataclass(frozen=True)
class PortfolioClose:
    session_date: date
    cash: Decimal
    position_count: int
    market_value: Decimal
    equity: Decimal


@dataclass(frozen=True)
class SharedPortfolioResult:
    version: str
    config: DailyBacktestConfig
    policy: SharedOrderRiskPolicy
    status: Literal["complete", "incomplete"]
    decisions: tuple[BuyDecision, ...]
    executions: tuple[BuyExecution, ...]
    equity: tuple[PortfolioClose, ...]
    missing_prices: tuple[tuple[date, UUID], ...]
    final_equity: Decimal | None


def run_shared_portfolio(
    bars: Mapping[UUID, Mapping[date, PriceBar]],
    orders: tuple[PortfolioBuy, ...],
    sessions: tuple[date, ...],
    config: DailyBacktestConfig,
    policy: SharedOrderRiskPolicy,
) -> SharedPortfolioResult:
    """Reserve shared cash at close and attempt fixed-size fills at the next open."""
    if not isinstance(config, DailyBacktestConfig) or not isinstance(policy, SharedOrderRiskPolicy):
        raise ValueError("daily backtest configuration and shared order risk policy required")
    if config.stop_loss_fraction is not None:
        raise ValueError("buy-only shared portfolio simulation does not support stops")
    if not 2 <= len(bars) <= 30:
        raise ValueError("two to 30 instruments required")
    for instrument in bars:
        identifier(instrument)
    for day in sessions:
        calendar_date(day)
    if not isinstance(sessions, tuple) or tuple(sorted(set(sessions))) != sessions:
        raise ValueError("sessions must be a sorted unique tuple")
    days = tuple(day for day in sessions if config.start <= day <= config.as_of)
    if not 1 <= len(days) <= 10000:
        raise ValueError("one to 10000 scheduled sessions required in the window")
    grid = frozenset(days)
    for series in bars.values():
        for day in series:
            calendar_date(day)
            if config.start <= day <= config.as_of and day not in grid:
                raise ValueError("bar date must match an independent scheduled session")

    if not isinstance(orders, tuple) or any(
        not isinstance(order, PortfolioBuy) for order in orders
    ):
        raise ValueError("immutable portfolio buy candidates required")
    batches: dict[date, list[PortfolioBuy]] = {}
    for order in orders:
        if config.start <= order.signal_date <= config.as_of:
            if order.signal_date not in grid or order.instrument_id not in bars:
                raise ValueError(
                    "buy candidates require a scheduled session and a declared instrument"
                )
            batches.setdefault(order.signal_date, []).append(order)
    for batch in batches.values():
        batch.sort(key=lambda order: (order.instrument_id, order.quantity))

    with financial_arithmetic():
        return _simulate(bars, batches, days, config, policy)


def _simulate(
    bars: Mapping[UUID, Mapping[date, PriceBar]],
    batches: Mapping[date, list[PortfolioBuy]],
    days: tuple[date, ...],
    config: DailyBacktestConfig,
    policy: SharedOrderRiskPolicy,
) -> SharedPortfolioResult:
    cash = config.initial_cash
    # Validate the arithmetic range without rounding available cash upward.
    _ = +cash
    commission = config.commission_bps / 10000
    buy_multiplier = 1 + config.slippage_bps / 10000
    quantities: dict[UUID, int] = {}
    pending: list[BuyDecision] = []
    decisions: list[BuyDecision] = []
    executions: list[BuyExecution] = []
    equity: list[PortfolioClose] = []
    missing_prices: tuple[tuple[date, UUID], ...] = ()
    instruments = sorted(bars)
    semantics: tuple[str, ...] | None = None
    blocked = False

    for day in days:
        batch = batches.get(day, [])
        if blocked:
            decisions.extend(
                BuyDecision(o, "unknown", "portfolio_state_unavailable") for o in batch
            )
            continue

        current: dict[UUID, PriceBar] = {}
        for instrument in instruments:
            bar = bars[instrument].get(day)
            if bar is not None:
                semantics = _validate_bar(bar, instrument, day, semantics)
                current[instrument] = bar
        missing_prices = tuple(
            (day, instrument) for instrument in instruments if instrument not in current
        )
        if missing_prices:
            executions.extend(
                BuyExecution(d.order, day, "unknown", "missing_session_price") for d in pending
            )
            pending.clear()
            decisions.extend(BuyDecision(o, "unknown", "missing_session_price") for o in batch)
            blocked = True
            continue

        for decision in pending:
            order = decision.order
            assert decision.estimated_debit is not None
            price = current[order.instrument_id].open * buy_multiplier
            value = order.quantity * price
            fee = value * commission
            debit = value + fee
            if debit > decision.estimated_debit:
                executions.append(BuyExecution(order, day, "unfilled", "open_exceeds_reservation"))
                continue
            cash = cash_after_debit(cash, debit)
            quantities[order.instrument_id] = order.quantity
            fill = Fill(day, "buy", order.quantity, price, fee, "signal_entry", order.signal_date)
            executions.append(BuyExecution(order, day, "filled", "within_reservation", fill))
        pending.clear()

        close_marks = {
            instrument: quantity * current[instrument].close
            for instrument, quantity in sorted(quantities.items())
        }
        market_value = sum(close_marks.values(), Decimal(0))
        net_equity = cash + market_value if quantities else cash
        equity.append(PortfolioClose(day, cash, len(quantities), market_value, net_equity))

        if len({order.instrument_id for order in batch}) != len(batch):
            decisions.extend(BuyDecision(o, "unknown", "ambiguous_order_sequence") for o in batch)
            blocked = True
            continue

        available_cash = cash
        for order in batch:
            close = current[order.instrument_id].close
            order_mark = order.quantity * close
            value = order.quantity * (close * buy_multiplier)
            debit = value + value * commission
            decision = assess_buy(order, policy, available_cash, close_marks, order_mark, debit)
            decisions.append(decision)
            if decision.status == "accepted":
                available_cash = cash_after_debit(available_cash, debit)
                close_marks[order.instrument_id] = order_mark
                pending.append(decision)

    executions.extend(BuyExecution(d.order, None, "pending", "terminal_signal") for d in pending)
    return SharedPortfolioResult(
        SHARED_PORTFOLIO_VERSION,
        config,
        policy,
        "incomplete" if blocked else "complete",
        tuple(decisions),
        tuple(executions),
        tuple(equity),
        missing_prices,
        None if blocked else equity[-1].equity,
    )


def _validate_bar(
    bar: PriceBar, instrument: UUID, day: date, semantics: tuple[str, ...] | None
) -> tuple[str, ...]:
    if not isinstance(bar, PriceBar) or bar.instrument_id != instrument or bar.session_date != day:
        raise ValueError("bar identity and date must match the declared instrument and session")
    observed = (bar.currency, bar.timezone, bar.basis, bar.price_unit, bar.volume_unit)
    if (
        any(not isinstance(value, str) or not value.strip() for value in observed)
        or bar.price_unit != "quote-per-share"
        or (semantics is not None and observed != semantics)
    ):
        raise ValueError("compatible share-price, currency, timezone and basis semantics required")
    prices = (bar.open, bar.high, bar.low, bar.close)
    if (
        not all(isinstance(value, Decimal) and value.is_finite() and value > 0 for value in prices)
        or not bar.low <= min(bar.open, bar.close) <= max(bar.open, bar.close) <= bar.high
    ):
        raise ValueError("invalid positive finite OHLC prices")
    return observed
