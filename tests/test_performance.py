"""Small wealth/trade paths expose first-day fees, sign errors and undefined ratios."""

from dataclasses import replace
from decimal import Decimal, localcontext

import pytest

from harns.analytics.performance import PerformanceConfig, PerformanceInput, measure_performance


def inputs() -> PerformanceInput:
    return PerformanceInput(
        Decimal(100),
        (Decimal(110), Decimal(99), Decimal(1089) / 10),
        (1, 1, 0),
        (Decimal(4), Decimal(-2), Decimal(0)),
        (Decimal(".04"), Decimal("-.02"), Decimal(0)),
        (Decimal(1), Decimal(2)),
    )


def test_hand_computed_differential_sharpe_and_initial_equity_drawdown() -> None:
    result = measure_performance(inputs(), PerformanceConfig(252, Decimal(".01")))
    assert result.session_returns == (Decimal(".1"), Decimal("-.1"), Decimal(".1"))
    assert result.total_return == Decimal(".089")
    assert result.max_drawdown == Decimal(".1") and result.max_drawdown_duration_sessions == 2
    assert abs(result.mean_session_return - Decimal(1) / 30) < Decimal("1e-26")
    assert result.session_volatility is not None
    assert abs(result.session_volatility - Decimal(".1154700538379251529018297561")) < Decimal(
        "1e-26"
    )
    assert result.session_sharpe is not None
    assert abs(result.session_sharpe - Decimal(".2020725942163690175782020732")) < Decimal("1e-26")
    assert result.close_exposure_fraction == Decimal(2) / 3
    assert result.total_commission == 3
    assert result.closed_trade_profit_factor == 2
    assert (result.winners, result.losers, result.breakeven) == (1, 1, 1)
    assert result.win_rate == Decimal(1) / 3 and result.median_trade_return == 0


def test_first_session_loss_and_missing_reference_are_not_hidden() -> None:
    data = replace(inputs(), equity=(Decimal(90),), quantities=(1,))
    result = measure_performance(data, PerformanceConfig(252, None))
    assert result.session_returns == (Decimal("-.1"),)
    assert result.max_drawdown == Decimal(".1")
    assert result.session_volatility is None and result.annualized_volatility is None
    assert result.session_sharpe is None and result.sharpe_reason == "risk_free_not_supplied"


def test_flat_equity_and_no_losing_trades_do_not_produce_infinite_ratios() -> None:
    data = replace(
        inputs(),
        equity=(Decimal(100),) * 3,
        trade_pnls=(Decimal(1),),
        trade_returns=(Decimal(".01"),),
    )
    result = measure_performance(data, PerformanceConfig(252, Decimal(0)))
    assert result.session_volatility == 0
    assert result.session_sharpe is None and result.sharpe_reason == "zero_variability"
    assert (
        result.closed_trade_profit_factor is None
        and result.profit_factor_reason == "no_losing_trades"
    )


def test_no_closed_trades_preserves_open_equity_metrics() -> None:
    data = replace(inputs(), trade_pnls=(), trade_returns=())
    result = measure_performance(data, PerformanceConfig(252, Decimal(0)))
    assert result.closed_trades == 0 and result.win_rate is None
    assert result.mean_trade_return is None and result.closed_trade_profit_factor is None
    assert result.total_return == Decimal(".089")


def test_arithmetic_is_independent_of_ambient_context() -> None:
    data = inputs()
    config = PerformanceConfig(252, Decimal(".01"))
    expected = measure_performance(data, config)
    with localcontext() as context:
        context.prec = 4
        context.Emax = 9
        assert measure_performance(data, config) == expected


@pytest.mark.parametrize(
    "change",
    [
        {"initial_cash": Decimal(0)},
        {"equity": ()},
        {"equity": (Decimal("NaN"),) * 3},
        {"quantities": (True, 1, 0)},
        {"quantities": (1,)},
        {"trade_returns": ()},
        {"commissions": (Decimal(-1),)},
    ],
)
def test_invalid_performance_vectors_rejected(change: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        replace(inputs(), **change)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "annualizer,reference",
    [(True, None), (0, None), (367, None), (252, Decimal("NaN")), (252, Decimal(-1))],
)
def test_invalid_metric_conventions_rejected(annualizer: int, reference: Decimal | None) -> None:
    with pytest.raises(ValueError):
        PerformanceConfig(annualizer, reference)
