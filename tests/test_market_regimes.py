"""Index conditions must be known before the strategy return's session."""

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal, localcontext

import pytest

from harns.analytics import market_regimes as market


def inputs() -> tuple[tuple[date, ...], dict[date, Decimal]]:
    assert hasattr(market, "MarketRegimeConfig")
    days = tuple(date(2026, 1, 1) + timedelta(days=i) for i in range(6))
    return days, dict(zip(days, map(Decimal, (100, 110, 110, 99, 99, 99)), strict=True))


def test_prior_window_return_and_sample_volatility_use_no_current_close() -> None:
    days, prices = inputs()
    cfg = market.MarketRegimeConfig(2, Decimal(".05"), Decimal(".05"), 1)
    rows = market.classify_market_conditions(prices, days, days[-1], cfg)
    assert all(row.reason == "insufficient_history" for row in rows[:3])
    assert rows[3].trend == "rising" and rows[3].volatility == "high"
    assert rows[3].prior_index_return == Decimal(".1")
    assert rows[3].prior_annualized_volatility == Decimal(".005").sqrt()
    assert rows[4].trend == "falling" and rows[4].volatility == "high"
    assert rows[5].trend == "falling" and rows[5].volatility == "high"
    changed = dict(prices)
    changed[days[3]] = Decimal(99999)
    assert market.classify_market_conditions(changed, days, days[-1], cfg)[:4] == rows[:4]


def test_exact_thresholds_remain_range_and_normal() -> None:
    days, _ = inputs()
    prices = dict(zip(days, map(Decimal, (100, 90, 90, 99, 1000, 1)), strict=True))
    cfg = market.MarketRegimeConfig(3, Decimal(".01"), Decimal(".1"), 1)
    row = market.classify_market_conditions(prices, days, days[-1], cfg)[4]
    assert row.prior_index_return == Decimal("-.01")
    assert row.prior_annualized_volatility == Decimal(".1")
    assert row.trend == "range" and row.volatility == "normal"


def test_missing_intermediate_price_stays_unknown_and_current_gap_does_not_leak() -> None:
    days, prices = inputs()
    cfg = market.MarketRegimeConfig(2, Decimal(".05"), Decimal(".05"), 1)
    original = market.classify_market_conditions(prices, days, days[-1], cfg)
    del prices[days[3]]
    rows = market.classify_market_conditions(prices, days, days[-1], cfg)
    assert rows[3] == original[3]
    assert rows[4].reason == rows[5].reason == "missing_index_price"
    assert rows[4].trend is None and rows[4].prior_index_return is None


def test_conditional_means_keep_unknown_context_and_unavailable_strategy_separate() -> None:
    days, prices = inputs()
    cfg = market.MarketRegimeConfig(2, Decimal(".05"), Decimal(".05"), 1)
    contexts = market.classify_market_conditions(prices, days, days[-1], cfg)
    strategy = tuple(map(Decimal, ("0", "0", "0", ".1", "-.2", ".2")))
    benchmark = tuple(map(Decimal, ("0", "0", "0", ".05", "-.1", "0")))
    result = market.measure_market_regimes(strategy, benchmark, contexts)
    assert result.unknown_contexts == 3
    falling = next(
        row for row in result.groups if row.trend == "falling" and row.volatility == "high"
    )
    assert falling.observations == falling.strategy_count == falling.benchmark_count == 2
    assert falling.mean_strategy_return == falling.median_strategy_return == 0
    assert falling.mean_benchmark_return == Decimal("-.05")
    assert falling.mean_daily_difference == Decimal(".05")
    absent = market.measure_market_regimes(None, benchmark, contexts)
    group = next(
        row for row in absent.groups if row.trend == "falling" and row.volatility == "high"
    )
    assert absent.strategy_available is False and absent.benchmark_available is True
    assert group.strategy_count == 0 and group.mean_strategy_return is None
    assert group.benchmark_count == 2 and group.mean_daily_difference is None


def test_future_invariance_decimal_context_and_vector_alignment() -> None:
    days, prices = inputs()
    cfg = market.MarketRegimeConfig(2, Decimal(".05"), Decimal(".05"), 1)
    expected = market.classify_market_conditions(prices, days, days[3], cfg)
    prices[days[-1]] = Decimal("NaN")
    with localcontext() as context:
        context.prec = 3
        assert market.classify_market_conditions(prices, days, days[3], cfg) == expected
    with pytest.raises(ValueError, match="align"):
        market.measure_market_regimes((Decimal(0),), None, expected)


@pytest.mark.parametrize(
    "change",
    [
        {"lookback": 1},
        {"lookback": True},
        {"lookback": 253},
        {"trend_band": Decimal("NaN")},
        {"trend_band": Decimal(-1)},
        {"trend_band": Decimal(1)},
        {"high_volatility": Decimal(0)},
        {"high_volatility": Decimal("Infinity")},
        {"sessions_per_year": 0},
        {"sessions_per_year": True},
    ],
)
def test_invalid_regime_config_is_rejected(change: dict[str, object]) -> None:
    assert hasattr(market, "MarketRegimeConfig")
    cfg = market.MarketRegimeConfig(2, Decimal(".05"), Decimal(".05"), 1)
    with pytest.raises(ValueError):
        replace(cfg, **change)  # type: ignore[arg-type]
