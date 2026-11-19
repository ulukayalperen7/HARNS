"""Pure daily long-only next-open simulation; normalized price units, not verified shares."""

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
from typing import Literal

from harns.domain.prices import PriceBar
from harns.domain.reference import calendar_date
from harns.domain.strategies import CloseSignal, DailyBacktestConfig


@dataclass(frozen=True)
class Fill:
    session_date: date
    side: Literal["buy", "sell"]
    quantity: int
    price: Decimal
    commission: Decimal
    reason: str
    signal_date: date | None


@dataclass(frozen=True)
class ClosedTrade:
    entry: Fill
    exit: Fill
    pnl: Decimal
    return_fraction: Decimal


@dataclass(frozen=True)
class EquityPoint:
    session_date: date
    cash: Decimal
    quantity: int
    close: Decimal
    equity: Decimal


@dataclass(frozen=True)
class SkippedOrder:
    session_date: date
    signal_date: date | None
    reason: str


@dataclass(frozen=True)
class DailyBacktestResult:
    status: Literal["complete", "incomplete"]
    missing_sessions: tuple[date, ...]
    fills: tuple[Fill, ...] | None
    trades: tuple[ClosedTrade, ...] | None
    equity: tuple[EquityPoint, ...] | None
    skipped_orders: tuple[SkippedOrder, ...] | None
    cash: Decimal | None
    final_quantity: int | None
    final_equity: Decimal | None
    total_return: Decimal | None
    max_drawdown: Decimal | None
    realized_pnl: Decimal | None
    unrealized_pnl: Decimal | None
    closed_trade_count: int | None
    win_rate: Decimal | None
    pending_terminal_signal: CloseSignal | None
    warnings: tuple[str, ...] = (
        "Price-only returns exclude dividend cash credits.",
        "Normalized price units are not verified historical shares.",
        "Historical eligibility, actual tradability and corporate actions are caller gates.",
        "Sharpe ratio is unavailable without a separately frozen convention.",
    )


def run_daily_backtest(
    bars: Mapping[date, PriceBar],
    signals: Mapping[date, CloseSignal],
    sessions: tuple[date, ...],
    config: DailyBacktestConfig,
) -> DailyBacktestResult:
    """Evaluate explicit close signals on an independent inclusive session window."""
    return _run(bars, signals, sessions, config, buy_and_hold=False)


def run_buy_and_hold(
    bars: Mapping[date, PriceBar],
    sessions: tuple[date, ...],
    config: DailyBacktestConfig,
) -> DailyBacktestResult:
    """Precommit entry at the first scheduled open, then hold without strategy stops."""
    return _run(bars, {}, sessions, config, buy_and_hold=True)


def _run(
    bars: Mapping[date, PriceBar],
    signals: Mapping[date, CloseSignal],
    sessions: tuple[date, ...],
    config: DailyBacktestConfig,
    *,
    buy_and_hold: bool,
) -> DailyBacktestResult:
    for day in sessions:
        calendar_date(day)
    if not isinstance(sessions, tuple) or tuple(sorted(set(sessions))) != sessions:
        raise ValueError("sessions must be a sorted unique tuple")
    days = tuple(day for day in sessions if config.start <= day <= config.as_of)
    if not days:
        raise ValueError("requested window must contain scheduled sessions")
    grid = frozenset(days)
    semantics = set()
    for day, bar in bars.items():
        calendar_date(day)
        if not config.start <= day <= config.as_of:
            continue
        if day not in grid or bar.session_date != day:
            raise ValueError("bar date must match an independent scheduled session")
        prices = (bar.open, bar.high, bar.low, bar.close)
        if (
            not all(
                isinstance(value, Decimal) and value.is_finite() and value > 0 for value in prices
            )
            or not bar.low <= min(bar.open, bar.close) <= max(bar.open, bar.close) <= bar.high
        ):
            raise ValueError("invalid positive finite OHLC prices")
        if bar.volume is not None and (not bar.volume.is_finite() or bar.volume < 0):
            raise ValueError("volume must be nonnegative finite or unknown")
        semantics.add(
            (
                bar.instrument_id,
                bar.currency,
                bar.timezone,
                bar.basis,
                bar.price_unit,
                bar.volume_unit,
            )
        )
    if len(semantics) > 1:
        raise ValueError("one instrument with compatible price/volume semantics is required")
    for day, signal in signals.items():
        calendar_date(day)
        if not config.start <= day <= config.as_of:
            continue
        if day not in grid or not isinstance(signal, CloseSignal):
            raise ValueError("signals require scheduled dates and CloseSignal values")
    missing = tuple(day for day in days if day not in bars)
    if missing:
        return DailyBacktestResult(
            "incomplete",
            missing,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
        )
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
            return _simulate(bars, signals, days, config, buy_and_hold=buy_and_hold)
    except (DecimalException, OverflowError) as error:
        raise ValueError("backtest inputs exceed supported decimal arithmetic range") from error


def _simulate(
    bars: Mapping[date, PriceBar],
    signals: Mapping[date, CloseSignal],
    days: tuple[date, ...],
    config: DailyBacktestConfig,
    *,
    buy_and_hold: bool,
) -> DailyBacktestResult:
    cash = config.initial_cash
    # Check representability without rounding the available funding upward.
    _ = +cash
    commission = config.commission_bps / 10000
    slippage = config.slippage_bps / 10000
    quantity = 0
    entry: Fill | None = None
    stop: Decimal | None = None
    pending: CloseSignal | None = None
    pending_day: date | None = None
    fills: list[Fill] = []
    trades: list[ClosedTrade] = []
    equity: list[EquityPoint] = []
    skips: list[SkippedOrder] = []
    peak = cash
    drawdown = Decimal(0)
    for index, day in enumerate(days):
        bar = bars[day]
        exit_price: Decimal | None = None
        exit_reason = "signal_exit"
        if quantity and stop is not None and bar.open <= stop:
            exit_price, exit_reason = bar.open, "stop_gap"
        elif quantity and pending is not None and pending.exit:
            exit_price = bar.open
        if exit_price is not None:
            assert entry is not None
            price = exit_price * (1 - slippage)
            value = quantity * price
            fee = value * commission
            fill = Fill(
                day,
                "sell",
                quantity,
                price,
                fee,
                exit_reason,
                pending_day if exit_reason == "signal_exit" else None,
            )
            cash += value - fee
            cost = entry.quantity * entry.price + entry.commission
            pnl = value - fee - cost
            trades.append(ClosedTrade(entry, fill, pnl, pnl / cost))
            fills.append(fill)
            quantity, entry, stop = 0, None, None
        elif pending is not None and pending.exit and not quantity:
            skips.append(SkippedOrder(day, pending_day, "flat_exit"))
        if (buy_and_hold and index == 0) or (pending is not None and pending.enter):
            if quantity:
                skips.append(SkippedOrder(day, pending_day, "position_open"))
            elif exit_price is None:
                price = bar.open * (1 + slippage)
                unit_cost = price * (1 + commission)
                quantity = int(cash // unit_cost)
                value = quantity * price
                fee = value * commission
                while value + fee > cash:
                    quantity -= 1
                    value = quantity * price
                    fee = value * commission
                while True:
                    next_value = (quantity + 1) * price
                    next_fee = next_value * commission
                    if next_value + next_fee > cash:
                        break
                    quantity += 1
                    value, fee = next_value, next_fee
                if quantity:
                    cash -= value + fee
                    entry = Fill(
                        day,
                        "buy",
                        quantity,
                        price,
                        fee,
                        "benchmark_entry" if buy_and_hold else "signal_entry",
                        pending_day,
                    )
                    fills.append(entry)
                    if not buy_and_hold and config.stop_loss_fraction is not None:
                        stop = price * (1 - config.stop_loss_fraction)
                else:
                    skips.append(SkippedOrder(day, pending_day, "unaffordable_entry"))
        if quantity and stop is not None and bar.low <= stop:
            assert entry is not None
            price = stop * (1 - slippage)
            value = quantity * price
            fee = value * commission
            fill = Fill(day, "sell", quantity, price, fee, "stop", None)
            cash += value - fee
            cost = entry.quantity * entry.price + entry.commission
            pnl = value - fee - cost
            trades.append(ClosedTrade(entry, fill, pnl, pnl / cost))
            fills.append(fill)
            quantity, entry, stop = 0, None, None
        mark = cash + quantity * bar.close if quantity else cash
        peak = max(peak, mark)
        drawdown = max(drawdown, (peak - mark) / peak)
        equity.append(EquityPoint(day, cash, quantity, bar.close, mark))
        signal = signals.get(day)
        pending = signal if signal is not None and (signal.enter or signal.exit) else None
        pending_day = day if pending is not None else None
    unrealized = Decimal(0)
    if entry is not None:
        unrealized = quantity * bars[days[-1]].close - (
            entry.quantity * entry.price + entry.commission
        )
    return DailyBacktestResult(
        "complete",
        (),
        tuple(fills),
        tuple(trades),
        tuple(equity),
        tuple(skips),
        cash,
        quantity,
        equity[-1].equity,
        (equity[-1].equity - config.initial_cash) / config.initial_cash,
        drawdown,
        sum((trade.pnl for trade in trades), Decimal(0)),
        unrealized,
        len(trades),
        Decimal(sum(trade.pnl > 0 for trade in trades)) / len(trades) if trades else None,
        pending,
    )
