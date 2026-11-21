"""Offline shared-cash portfolio simulation for close-derived long-only orders."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from harns.analytics.arithmetic import financial_arithmetic
from harns.analytics.backtest import Fill
from harns.analytics.order_risk import (
    OrderDecision,
    PortfolioOrder,
    SharedOrderRiskPolicy,
    assess_buy,
    cash_after_debit,
)
from harns.domain.prices import PriceBar
from harns.domain.reference import calendar_date, identifier
from harns.domain.strategies import DailyBacktestConfig

SHARED_PORTFOLIO_VERSION = "2"


@dataclass(frozen=True)
class OrderExecution:
    order: PortfolioOrder
    session_date: date | None
    status: Literal["filled", "partial", "unfilled", "unknown", "pending"]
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
class RiskBreach:
    session_date: date
    mark: str
    instrument_id: UUID
    fraction: Decimal


@dataclass(frozen=True)
class SharedPortfolioResult:
    version: str
    config: DailyBacktestConfig
    policy: SharedOrderRiskPolicy
    status: Literal["complete", "incomplete"]
    decisions: tuple[OrderDecision, ...]
    executions: tuple[OrderExecution, ...]
    equity: tuple[PortfolioClose, ...]
    missing_prices: tuple[tuple[date, UUID], ...]
    breaches: tuple[RiskBreach, ...]
    final_equity: Decimal | None


def run_shared_portfolio(
    bars: Mapping[UUID, Mapping[date, PriceBar]],
    orders: tuple[PortfolioOrder, ...],
    sessions: tuple[date, ...],
    config: DailyBacktestConfig,
    policy: SharedOrderRiskPolicy,
) -> SharedPortfolioResult:
    """Reserve shared cash at close and attempt fixed-size fills at the next open."""
    if not isinstance(config, DailyBacktestConfig) or not isinstance(policy, SharedOrderRiskPolicy):
        raise ValueError("daily backtest configuration and shared order risk policy required")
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
        not isinstance(order, PortfolioOrder) for order in orders
    ):
        raise ValueError("immutable portfolio orders required")
    batches: dict[date, list[PortfolioOrder]] = {}
    for order in orders:
        if config.start <= order.signal_date <= config.as_of:
            if order.signal_date not in grid or order.instrument_id not in bars:
                raise ValueError("orders require a scheduled session and a declared instrument")
            batches.setdefault(order.signal_date, []).append(order)
    for batch in batches.values():
        batch.sort(key=lambda order: (order.instrument_id, order.side, order.quantity))

    with financial_arithmetic():
        return _simulate(bars, batches, days, config, policy)


def _simulate(
    bars: Mapping[UUID, Mapping[date, PriceBar]],
    batches: Mapping[date, list[PortfolioOrder]],
    days: tuple[date, ...],
    config: DailyBacktestConfig,
    policy: SharedOrderRiskPolicy,
) -> SharedPortfolioResult:
    cash = config.initial_cash
    # Validate the arithmetic range without rounding available cash upward.
    _ = +cash
    commission = config.commission_bps / 10000
    buy_multiplier = 1 + config.slippage_bps / 10000
    sell_multiplier = 1 - config.slippage_bps / 10000
    quantities: dict[UUID, int] = {}
    stops: dict[UUID, Decimal] = {}
    breaches: list[RiskBreach] = []
    pending: list[OrderDecision] = []
    decisions: list[OrderDecision] = []
    executions: list[OrderExecution] = []
    equity: list[PortfolioClose] = []
    missing_prices: tuple[tuple[date, UUID], ...] = ()
    instruments = sorted(bars)
    semantics: tuple[str, ...] | None = None
    blocked = False

    def sell(day: date, order: PortfolioOrder, raw: Decimal, reason: str) -> None:
        nonlocal cash
        instrument = order.instrument_id
        size = min(quantities[instrument], order.quantity)
        price = raw * sell_multiplier
        value = size * price
        fee = value * commission
        cash += value - fee
        quantities[instrument] -= size
        if quantities[instrument] == 0:
            del quantities[instrument]
            stops.pop(instrument, None)
        fill = Fill(
            day,
            "sell",
            size,
            price,
            fee,
            reason,
            order.signal_date if reason == "signal_exit" else None,
        )
        executions.append(
            OrderExecution(
                order, day, "filled" if size == order.quantity else "partial", reason, fill
            )
        )

    for day in days:
        batch = batches.get(day, [])
        if blocked:
            decisions.extend(
                OrderDecision(o, "unknown", "portfolio_state_unavailable") for o in batch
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
                OrderExecution(d.order, day, "unknown", "missing_session_price") for d in pending
            )
            pending.clear()
            decisions.extend(OrderDecision(o, "unknown", "missing_session_price") for o in batch)
            blocked = True
            continue

        # A gap through the protective stop takes precedence over an outstanding signal exit.
        for instrument, stop in sorted(stops.copy().items()):
            if current[instrument].open <= stop:
                sell(
                    day,
                    PortfolioOrder(instrument, day, quantities[instrument], "sell"),
                    current[instrument].open,
                    "stop_gap",
                )
        for decision in pending:
            order = decision.order
            if order.side == "sell":
                if order.instrument_id in quantities:
                    sell(day, order, current[order.instrument_id].open, "signal_exit")
                else:
                    executions.append(
                        OrderExecution(order, day, "unfilled", "position_closed_by_stop")
                    )
        for decision in pending:
            order = decision.order
            if order.side == "sell":
                continue
            assert decision.estimated_debit is not None
            price = current[order.instrument_id].open * buy_multiplier
            size = order.quantity

            def cost(quantity: int, price: Decimal = price) -> Decimal:
                value = quantity * price
                return value + value * commission

            if cost(size) > decision.estimated_debit:
                size = (
                    _affordable(size, decision.estimated_debit, cost) if policy.allow_partial else 0
                )
            if not size:
                executions.append(
                    OrderExecution(order, day, "unfilled", "open_exceeds_reservation")
                )
                continue
            open_marks = {i: q * current[i].open for i, q in quantities.items()}
            risk = assess_buy(
                order,
                policy,
                cash,
                open_marks,
                size * current[order.instrument_id].open,
                cost(size),
            )
            if risk.status != "accepted":
                executions.append(OrderExecution(order, day, "unfilled", risk.reason))
                continue
            cash = cash_after_debit(cash, cost(size))
            quantities[order.instrument_id] = size
            if config.stop_loss_fraction is not None:
                stops[order.instrument_id] = price * (1 - config.stop_loss_fraction)
            fill = Fill(
                day,
                "buy",
                size,
                price,
                size * price * commission,
                "signal_entry",
                order.signal_date,
            )
            executions.append(
                OrderExecution(
                    order,
                    day,
                    "filled" if size == order.quantity else "partial",
                    "within_reservation" if size == order.quantity else "reservation_limited",
                    fill,
                )
            )
        pending.clear()
        open_marks = {i: q * current[i].open for i, q in quantities.items()}
        breaches.extend(_breaches(day, "open", cash, open_marks, policy))
        for instrument, stop in sorted(stops.copy().items()):
            if current[instrument].low <= stop:
                sell(
                    day,
                    PortfolioOrder(instrument, day, quantities[instrument], "sell"),
                    stop,
                    "stop",
                )

        close_marks = {
            instrument: quantity * current[instrument].close
            for instrument, quantity in sorted(quantities.items())
        }
        breaches.extend(_breaches(day, "close", cash, close_marks, policy))
        market_value = sum(close_marks.values(), Decimal(0))
        net_equity = cash + market_value if quantities else cash
        equity.append(PortfolioClose(day, cash, len(quantities), market_value, net_equity))

        if len({order.instrument_id for order in batch}) != len(batch):
            decisions.extend(OrderDecision(o, "unknown", "ambiguous_order_sequence") for o in batch)
            blocked = True
            continue

        available_cash = cash
        for order in batch:
            if order.side == "sell":
                held = quantities.get(order.instrument_id, 0)
                accepted = held > 0 and (held >= order.quantity or policy.allow_partial)
                decision = OrderDecision(
                    order,
                    "accepted" if accepted else "rejected",
                    "position_available" if accepted else "insufficient_position",
                )
                decisions.append(decision)
                if accepted:
                    pending.append(decision)
                continue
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

    executions.extend(OrderExecution(d.order, None, "pending", "terminal_signal") for d in pending)
    return SharedPortfolioResult(
        SHARED_PORTFOLIO_VERSION,
        config,
        policy,
        "incomplete" if blocked else "complete",
        tuple(decisions),
        tuple(executions),
        tuple(equity),
        missing_prices,
        tuple(breaches),
        None if blocked else equity[-1].equity,
    )


def _affordable(requested: int, budget: Decimal, cost: Callable[[int], Decimal]) -> int:
    low, high = 0, requested
    while low < high:
        mid = (low + high + 1) // 2
        if cost(mid) <= budget:
            low = mid
        else:
            high = mid - 1
    return low


def _breaches(
    day: date,
    mark: str,
    cash: Decimal,
    values: Mapping[UUID, Decimal],
    policy: SharedOrderRiskPolicy,
) -> list[RiskBreach]:
    equity = cash + sum(values.values(), Decimal(0))
    return [
        RiskBreach(day, mark, i, value / equity)
        for i, value in sorted(values.items())
        if value / equity > policy.max_position_fraction
    ]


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
