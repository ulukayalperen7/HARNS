from dataclasses import replace
from datetime import date, timedelta
from decimal import ROUND_DOWN, Decimal, DefaultContext, localcontext
from uuid import UUID

import pytest

from harns.analytics.backtest import run_buy_and_hold, run_daily_backtest
from harns.domain.prices import BASIS, PriceBar
from harns.domain.strategies import CloseSignal, DailyBacktestConfig


def fixture(
    prices: tuple[int, ...],
) -> tuple[tuple[date, ...], dict[date, PriceBar], DailyBacktestConfig]:
    days = tuple(date(2026, 1, 1) + timedelta(days=i) for i in range(len(prices)))
    bars = {
        day: PriceBar(
            UUID(int=1),
            day,
            None,
            "Europe/Istanbul",
            Decimal(price),
            Decimal(price),
            Decimal(price),
            Decimal(price),
            None,
            "TRY",
            "shares",
            BASIS,
        )
        for day, price in zip(days, prices, strict=True)
    }
    return (
        days,
        bars,
        DailyBacktestConfig(days[0], days[-1], Decimal(1000), Decimal(0), Decimal(0), None),
    )


def test_next_open_sizing_and_final_mark_without_liquidation() -> None:
    days, bars, config = fixture((100, 120))
    bars[days[1]] = replace(bars[days[1]], high=Decimal(126), close=Decimal(126))
    result = run_daily_backtest(bars, {days[0]: CloseSignal(enter=True)}, days, config)
    assert result.status == "complete"
    assert result.fills is not None and len(result.fills) == 1
    assert (result.fills[0].session_date, result.fills[0].price, result.fills[0].quantity) == (
        days[1],
        Decimal(120),
        8,
    )
    assert (result.cash, result.final_quantity, result.final_equity) == (
        Decimal(40),
        8,
        Decimal(1048),
    )
    assert result.total_return == Decimal("0.048")
    assert result.unrealized_pnl == 48 and result.closed_trade_count == 0
    assert result.win_rate is None


def test_affordable_quantity_checks_aggregate_execution_cost() -> None:
    days, bars, config = fixture((1,))
    price = Decimal("15.474302922144020419611829")
    bars[days[0]] = replace(bars[days[0]], open=price, high=price, low=price, close=price)
    config = replace(
        config, initial_cash=Decimal("371.8660683826273835077757851"), commission_bps=Decimal(13)
    )
    with localcontext() as context:
        context.prec = 80
        exact_cost = 24 * price * (1 + Decimal(13) / 10000)
        assert exact_cost == Decimal("371.8660683826273835077757850648")
        assert exact_cost <= config.initial_cash
    result = run_buy_and_hold(bars, days, config)
    assert result.final_quantity == 24
    assert result.cash is not None and result.cash >= 0


@pytest.mark.parametrize(
    "commission,slippage,entry,exit", [(100, 0, "100", "110"), (0, 100, "101", "108.90")]
)
def test_entry_and_exit_costs(commission: int, slippage: int, entry: str, exit: str) -> None:
    days, bars, config = fixture((100, 100, 110))
    result = run_daily_backtest(
        bars,
        {days[0]: CloseSignal(enter=True), days[1]: CloseSignal(exit=True)},
        days,
        replace(config, commission_bps=Decimal(commission), slippage_bps=Decimal(slippage)),
    )
    assert result.fills is not None and [fill.price for fill in result.fills] == [
        Decimal(entry),
        Decimal(exit),
    ]
    assert result.cash == Decimal("1071.10") and result.final_quantity == 0
    assert result.realized_pnl == Decimal("71.10") and result.win_rate == 1


@pytest.mark.parametrize(
    "opening,low,expected,reason", [(90, 89, 90, "stop_gap"), (100, 94, 95, "stop")]
)
def test_fixed_stop_respects_gap_and_intrabar_touch(
    opening: int, low: int, expected: int, reason: str
) -> None:
    days, bars, config = fixture((100, 100, opening))
    bars[days[2]] = replace(bars[days[2]], low=Decimal(low))
    result = run_daily_backtest(
        bars,
        {days[0]: CloseSignal(enter=True)},
        days,
        replace(config, stop_loss_fraction=Decimal("0.05")),
    )
    assert result.fills is not None
    assert (result.fills[-1].price, result.fills[-1].reason) == (Decimal(expected), reason)
    assert result.final_equity == expected * 10


def test_entry_day_stop_and_pending_exit_gap_precedence() -> None:
    days, bars, config = fixture((100, 100, 90))
    signals = {days[0]: CloseSignal(enter=True), days[1]: CloseSignal(exit=True)}
    result = run_daily_backtest(
        bars, signals, days, replace(config, stop_loss_fraction=Decimal("0.05"))
    )
    assert result.fills is not None and result.fills[-1].reason == "stop_gap"
    bars[days[1]] = replace(bars[days[1]], low=Decimal(94))
    result = run_daily_backtest(
        bars, signals, days, replace(config, stop_loss_fraction=Decimal("0.05"))
    )
    assert result.fills is not None and result.fills[-1].session_date == days[1]
    assert result.skipped_orders is not None and result.skipped_orders[-1].reason == "flat_exit"


def test_terminal_signal_retained_and_open_holding_has_no_exit_fee() -> None:
    days, bars, config = fixture((100, 100, 110))
    result = run_daily_backtest(
        bars,
        {days[0]: CloseSignal(enter=True), days[-1]: CloseSignal(exit=True)},
        days,
        replace(config, initial_cash=Decimal(1009), commission_bps=Decimal(100)),
    )
    assert (result.cash, result.final_quantity, result.final_equity) == (
        Decimal(100),
        9,
        Decimal(1090),
    )
    assert result.pending_terminal_signal == CloseSignal(exit=True)
    assert result.trades == ()


def test_drawdown_includes_initial_capital_and_benchmark_first_open() -> None:
    days, bars, config = fixture((100, 120, 90, 110))
    result = run_buy_and_hold(bars, days, config)
    assert result.equity is not None and [point.equity for point in result.equity] == [
        1000,
        1200,
        900,
        1100,
    ]
    assert result.max_drawdown == Decimal("0.25")
    assert result.fills is not None and result.fills[0].session_date == days[0]


def test_missing_session_withholds_completed_ledger_and_statistics() -> None:
    days, bars, config = fixture((100, 120, 90))
    del bars[days[1]]
    result = run_buy_and_hold(bars, days, config)
    assert result.status == "incomplete" and result.missing_sessions == (days[1],)
    assert result.fills is None
    assert result.trades is None
    assert result.equity is None
    assert result.cash is result.final_equity is result.total_return is result.max_drawdown is None


def test_future_contents_and_prestart_signals_ignored() -> None:
    days, bars, config = fixture((100, 120, 90))
    bounded = replace(config, start=days[1], as_of=days[1])
    expected = run_daily_backtest(bars, {days[0]: CloseSignal(enter=True)}, days, bounded)
    bars[days[-1]] = replace(bars[days[-1]], close=Decimal("NaN"), currency="USD")
    assert run_daily_backtest(bars, {days[-1]: object()}, days, bounded) == expected  # type: ignore[dict-item]
    assert expected.final_quantity == 0


def test_zero_affordable_quantity_and_pyramiding_are_traced() -> None:
    days, bars, config = fixture((100, 100, 100))
    signals = {days[0]: CloseSignal(enter=True), days[1]: CloseSignal(enter=True)}
    result = run_daily_backtest(bars, signals, days, replace(config, initial_cash=Decimal(50)))
    assert result.fills == () and result.cash == 50
    assert (
        result.skipped_orders is not None
        and result.skipped_orders[0].reason == "unaffordable_entry"
    )
    result = run_daily_backtest(bars, signals, days, config)
    assert result.fills is not None and len(result.fills) == 1
    assert result.skipped_orders is not None and result.skipped_orders[0].reason == "position_open"


@pytest.mark.parametrize(
    "change",
    [
        {"currency": "USD"},
        {"price_unit": "points"},
        {"close": Decimal("NaN")},
        {"low": Decimal(101)},
    ],
)
def test_invalid_observed_bar_semantics_rejected(change: dict[str, object]) -> None:
    days, bars, config = fixture((100, 100))
    bars[days[1]] = replace(bars[days[1]], **change)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        run_buy_and_hold(bars, days, config)


def test_invalid_grid_and_unscheduled_signal_rejected() -> None:
    days, bars, config = fixture((100, 100))
    with pytest.raises(ValueError):
        run_buy_and_hold(bars, days[::-1], config)
    with pytest.raises(ValueError):
        run_daily_backtest(
            bars,
            {days[-1] + timedelta(days=1): CloseSignal(enter=True)},
            days,
            replace(config, as_of=days[-1] + timedelta(days=1)),
        )


def test_fixed_decimal_context_ignores_ambient_and_default_changes() -> None:
    days, bars, config = fixture((99, 123, 117))
    config = replace(config, commission_bps=Decimal(13), slippage_bps=Decimal(7))
    expected = run_buy_and_hold(bars, days, config)
    saved = DefaultContext.copy()
    try:
        DefaultContext.prec, DefaultContext.rounding, DefaultContext.Emax = 2, ROUND_DOWN, 1
        DefaultContext.clear_traps()
        with localcontext() as context:
            context.prec, context.rounding, context.Emax = 2, ROUND_DOWN, 1
            assert run_buy_and_hold(bars, days, config) == expected
    finally:
        DefaultContext.prec, DefaultContext.rounding, DefaultContext.Emax = (
            saved.prec,
            saved.rounding,
            saved.Emax,
        )
        DefaultContext.traps = saved.traps


def test_unsupported_decimal_range_is_controlled_error() -> None:
    days, bars, config = fixture((100, 100))
    with pytest.raises(ValueError, match="arithmetic range"):
        run_buy_and_hold(bars, days, replace(config, initial_cash=Decimal("1e9999999")))


def test_initial_cash_rounding_cannot_fund_an_unaffordable_unit() -> None:
    days, bars, config = fixture((1,))
    result = run_buy_and_hold(
        bars, days, replace(config, initial_cash=Decimal("0.99999999999999999999999999999"))
    )
    assert result.final_quantity == 0 and result.fills == ()
    assert result.total_return == 0
