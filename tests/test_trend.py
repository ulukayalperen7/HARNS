"""Hand-calculated causal trend values and independent session-grid contracts."""

from dataclasses import replace
from datetime import date, timedelta
from decimal import ROUND_DOWN, Decimal, DefaultContext, localcontext
from uuid import UUID

import pytest

from harns.analytics.trend import TrendConfig, calculate_trend_indicators
from harns.domain.prices import BASIS, PriceBar


def fixture(values: tuple[int, ...]) -> tuple[tuple[date, ...], dict[date, PriceBar], TrendConfig]:
    days = tuple(date(2026, 1, 2) + timedelta(days=i) for i in range(len(values)))
    bars = {
        day: PriceBar(
            UUID(int=1),
            day,
            None,
            "Europe/Istanbul",
            Decimal(value),
            Decimal(value + 1),
            Decimal(value - 1),
            Decimal(value),
            Decimal(10),
            "TRY",
            "shares",
            BASIS,
        )
        for day, value in zip(days, values, strict=True)
    }
    config = TrendConfig(
        sma_periods=(2, 3),
        ema_periods=(2, 3),
        kama_period=2,
        kama_fast=1,
        kama_slow=3,
        macd_fast=2,
        macd_slow=3,
        macd_signal=2,
        pivot_left=1,
        pivot_right=2,
    )
    return days, bars, config


def test_sma_and_ema_seeds_and_recursive_update() -> None:
    days, bars, config = fixture((10, 12, 16, 20))
    points = calculate_trend_indicators(bars, days, days[-1], config)
    assert [item.value for item in points[0].sma] == [None, None]
    assert [(item.period, item.value) for item in points[1].sma] == [(2, 11), (3, None)]
    assert [item.value for item in points[1].ema] == [11, None]
    assert points[2].ema[0].value == Decimal("14.33333333333333333333333333")
    assert points[2].ema[1].value == Decimal("12.66666666666666666666666667")
    assert points[3].ema[1].value == Decimal("16.33333333333333333333333334")
    assert [item.value for item in points[3].sma] == [18, 16]


def test_macd_signal_waits_for_valid_macd_and_uses_sma_seed() -> None:
    days, bars, config = fixture((10, 12, 14, 16, 18))
    points = calculate_trend_indicators(bars, days, days[-1], config)
    assert points[1].macd is None and points[1].macd_signal is None
    assert points[2].macd == 1 and points[2].macd_signal is None
    assert points[2].macd_histogram is None
    assert points[3].macd_signal == 1 and points[3].macd_histogram == 0
    assert points[4].macd_signal == 1 and points[4].macd_histogram == 0


def test_macd_signal_recursively_tracks_nonconstant_macd() -> None:
    days, bars, config = fixture((10, 12, 14, 20, 18))
    config = replace(config, macd_fast=1)
    points = calculate_trend_indicators(bars, days, days[-1], config)
    assert points[2].macd == 2
    assert points[3].macd == 4 and points[3].macd_signal == 3
    assert points[3].macd_histogram == 1
    assert points[4].macd == 1
    assert points[4].macd_signal == Decimal("1.666666666666666666666666667")


def test_kama_sma_seed_efficiency_and_squared_smoothing() -> None:
    days, bars, config = fixture((10, 12, 14, 12, 12))
    points = calculate_trend_indicators(bars, days, days[-1], config)
    assert points[0].kama is None
    assert points[1].kama == 11 and points[1].efficiency_ratio is None
    assert points[2].efficiency_ratio == 1 and points[2].kama == 14
    assert points[3].efficiency_ratio == 0 and points[3].kama == Decimal("13.5")
    assert points[4].efficiency_ratio == 1 and points[4].kama == 12
    flat_days, flat_bars, _ = fixture((10, 10, 10))
    flat = calculate_trend_indicators(flat_bars, flat_days, flat_days[-1], config)[-1]
    assert flat.efficiency_ratio == 0 and flat.kama == 10


def test_pivots_emit_only_at_confirmation_and_ties_are_not_extrema() -> None:
    days, bars, config = fixture((10, 14, 12, 11, 8, 10, 11))
    points = calculate_trend_indicators(bars, days, days[-1], config)
    assert all(point.resistance is None for point in points[:3])
    pivot = points[3].resistance
    assert pivot is not None
    assert (pivot.level, pivot.pivot_on, pivot.confirmed_on) == (Decimal(15), days[1], days[3])
    assert points[4].resistance is None
    support = points[6].support
    assert support is not None
    assert (support.level, support.pivot_on, support.confirmed_on) == (
        Decimal(7),
        days[4],
        days[6],
    )
    tie_days, tie_bars, _ = fixture((10, 14, 14, 11))
    assert all(
        point.resistance is None
        for point in calculate_trend_indicators(tie_bars, tie_days, tie_days[-1], config)
    )


def test_gap_resets_every_history_and_pivot_window() -> None:
    days, bars, config = fixture((10, 14, 12, 11, 8, 10, 11, 13, 15))
    del bars[days[2]]
    points = calculate_trend_indicators(bars, days, days[-1], config)
    assert points[2].missing_bar
    assert points[3].kama is None and points[3].ema[0].value is None
    assert points[3].resistance is None and points[4].macd is None
    suffix = calculate_trend_indicators(
        {day: bar for day, bar in bars.items() if day > days[2]},
        days[3:],
        days[-1],
        config,
    )
    assert points[3:] == suffix


def test_future_bars_do_not_affect_results_or_require_validation() -> None:
    days, bars, config = fixture((10, 14, 12, 11, 8, 10))
    before = calculate_trend_indicators(bars, days, days[3], config)
    bars[days[4]] = replace(bars[days[4]], close=Decimal("NaN"), currency="USD")
    outside = days[-1] + timedelta(days=10)
    bars[outside] = replace(bars[days[-1]], session_date=days[0], low=Decimal(-1))
    assert calculate_trend_indicators(bars, days, days[3], config) == before
    assert before == calculate_trend_indicators(bars, days[:4], days[3], config)


def test_fixed_context_ignores_ambient_precision_rounding_and_exponents() -> None:
    days, bars, config = fixture((10, 12, 16, 20, 18))
    expected = calculate_trend_indicators(bars, days, days[-1], config)
    with localcontext() as context:
        context.prec, context.rounding, context.Emax = 3, ROUND_DOWN, 1
        assert calculate_trend_indicators(bars, days, days[-1], config) == expected


def test_fixed_context_ignores_mutated_decimal_defaults() -> None:
    days, bars, config = fixture((10, 12, 16, 20, 18))
    expected = calculate_trend_indicators(bars, days, days[-1], config)
    saved = DefaultContext.copy()
    try:
        DefaultContext.prec = 3
        DefaultContext.rounding = ROUND_DOWN
        DefaultContext.Emax = 1
        DefaultContext.clear_traps()
        assert calculate_trend_indicators(bars, days, days[-1], config) == expected
    finally:
        DefaultContext.prec = saved.prec
        DefaultContext.rounding = saved.rounding
        DefaultContext.Emax = saved.Emax
        DefaultContext.traps = saved.traps


@pytest.mark.parametrize(
    "change",
    [
        {"sma_periods": ()},
        {"sma_periods": (2, 2)},
        {"sma_periods": (3, 2)},
        {"ema_periods": (True,)},
        {"kama_period": 0},
        {"kama_fast": 30},
        {"macd_fast": 26},
        {"macd_signal": False},
        {"pivot_right": 0},
    ],
)
def test_invalid_configuration_rejected(change: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        TrendConfig(**change)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "change",
    [
        {"close": Decimal("NaN")},
        {"high": Decimal("Infinity")},
        {"low": Decimal(0)},
        {"low": Decimal(30)},
        {"volume": Decimal(-1)},
        {"currency": "USD"},
        {"instrument_id": UUID(int=2)},
        {"session_date": date(2020, 1, 1)},
    ],
)
def test_invalid_observed_bars_rejected(change: dict[str, object]) -> None:
    days, bars, config = fixture((10, 12, 14))
    bars[days[1]] = replace(bars[days[1]], **change)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        calculate_trend_indicators(bars, days, days[-1], config)


def test_duplicate_unsorted_and_unscheduled_sessions_rejected() -> None:
    days, bars, config = fixture((10, 12, 14))
    for grid in ((days[1], days[0], days[2]), days + (days[2],), days[:2]):
        with pytest.raises(ValueError):
            calculate_trend_indicators(bars, grid, days[-1], config)


def test_unsupported_decimal_range_is_a_validation_error() -> None:
    days, bars, config = fixture((10, 12, 14))
    large = Decimal("9e999999")
    bars = {
        day: replace(bar, open=large, high=large, low=large, close=large)
        for day, bar in bars.items()
    }
    with pytest.raises(ValueError, match="arithmetic range"):
        calculate_trend_indicators(bars, days, days[-1], config)
