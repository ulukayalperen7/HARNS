"""Small independently specified indicator values, seeds and availability dates."""

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal, localcontext
from uuid import UUID

import pytest

from harns.analytics.indicators import IndicatorConfig, calculate_indicators
from harns.domain.prices import BASIS, PriceBar


def fixture(
    values: tuple[int, ...],
) -> tuple[tuple[date, ...], dict[date, PriceBar], IndicatorConfig]:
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
    config = IndicatorConfig(
        bb_period=2,
        rsi_period=2,
        atr_period=2,
        volume_period=2,
        conversion_period=2,
        base_period=3,
        span_period=4,
        cloud_shift=2,
        supertrend_multiplier=Decimal(1),
    )
    return days, bars, config


def test_bollinger_population_variance_and_wilder_seeds() -> None:
    days, bars, config = fixture((10, 12, 14, 13))
    points = calculate_indicators(bars, days, days[-1], config)
    assert points[0].bb_lower is None and points[0].atr is None
    assert points[1].bb_middle == 11 and points[1].bb_lower == 9 and points[1].bb_upper == 13
    assert points[1].atr == Decimal("2.5") and points[2].atr == Decimal("2.75")
    assert points[1].rsi is None and points[2].rsi == 100
    rsi = points[3].rsi
    assert rsi is not None
    assert abs(rsi - Decimal("66.66666666666666666666666667")) < Decimal("1e-25")


@pytest.mark.parametrize(
    "values,expected", [((10, 10, 10), 50), ((10, 11, 12), 100), ((12, 11, 10), 0)]
)
def test_flat_and_one_sided_rsi_are_finite(values: tuple[int, ...], expected: int) -> None:
    days, bars, config = fixture(values)
    assert calculate_indicators(bars, days, days[-1], config)[-1].rsi == expected


def test_trough_is_available_at_confirmation_not_pivot() -> None:
    days, bars, config = fixture((10, 12, 10, 8, 9))
    points = calculate_indicators(bars, days, days[-1], config)
    assert points[3].rsi == 25 and points[3].rsi_trough_confirmed is None
    assert points[4].rsi == 50 and points[4].rsi_trough_confirmed is True
    assert points[4].rsi_pivot_on == days[3]


def test_supertrend_initializes_after_atr_and_flips_on_band_breaks() -> None:
    days, bars, config = fixture((10, 12, 16, 20, 10))
    points = calculate_indicators(bars, days, days[-1], config)
    assert [point.supertrend_direction for point in points] == [None, "down", "up", "up", "down"]
    assert points[1].supertrend == Decimal("14.5")
    assert points[2].supertrend == Decimal("12.25")
    assert points[4].supertrend == Decimal("17.6875")


def test_displayed_cloud_uses_displaced_historical_spans() -> None:
    days, bars, config = fixture((10, 12, 14, 16, 18, 20))
    points = calculate_indicators(bars, days, days[-1], config)
    assert points[4].cloud_lower is None
    assert points[5].cloud_a == Decimal("14.5")
    assert points[5].cloud_b == Decimal(13)
    assert points[5].cloud_lower == 13 and points[5].cloud_upper == Decimal("14.5")


def test_relative_volume_excludes_current_and_unknown_volume_stays_unknown() -> None:
    days, bars, config = fixture((10, 12, 14, 16))
    bars[days[2]] = replace(bars[days[2]], volume=Decimal(30))
    assert calculate_indicators(bars, days, days[-1], config)[2].relative_volume == 3
    bars[days[1]] = replace(bars[days[1]], volume=None)
    points = calculate_indicators(bars, days, days[-1], config)
    assert points[2].relative_volume is None and points[2].bb_lower is not None


def test_missing_session_resets_all_histories_and_future_values_are_ignored() -> None:
    days, bars, config = fixture((10, 12, 10, 8, 9, 10, 11, 12, 13))
    del bars[days[4]]
    points = calculate_indicators(bars, days, days[-1], config)
    assert points[4].missing_bar and points[5].atr is None and points[5].bb_lower is None
    assert points[6].rsi is None and points[7].rsi == 100
    suffix = calculate_indicators(
        {day: bar for day, bar in bars.items() if day > days[4]}, days[5:], days[-1], config
    )
    assert points[5:] == suffix
    before = calculate_indicators(bars, days, days[3], config)
    bars[days[-1]] = replace(bars[days[-1]], close=Decimal("NaN"))
    assert calculate_indicators(bars, days, days[3], config) == before
    with localcontext() as context:
        context.prec = 6
        assert calculate_indicators(bars, days, days[3], config) == before


@pytest.mark.parametrize(
    "change",
    [
        {"bb_period": 1},
        {"rsi_period": True},
        {"atr_period": 0},
        {"cloud_shift": 0},
        {"supertrend_multiplier": Decimal("NaN")},
    ],
)
def test_invalid_configuration_rejected(change: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        IndicatorConfig(**change)  # type: ignore[arg-type]


def test_invalid_bar_identity_semantics_and_grid_rejected() -> None:
    days, bars, config = fixture((10, 12, 14))
    with pytest.raises(ValueError):
        calculate_indicators(bars, days + (days[-1],), days[-1], config)
    bars[days[1]] = replace(bars[days[1]], currency="USD")
    with pytest.raises(ValueError):
        calculate_indicators(bars, days, days[-1], config)


def test_zero_volume_baseline_is_unknown_and_flat_bands_stay_exact() -> None:
    days, bars, config = fixture((10, 10, 10, 10, 10))
    bars = {day: replace(bar, volume=Decimal(0)) for day, bar in bars.items()}
    point = calculate_indicators(bars, days, days[-1], config)[-1]
    assert point.bb_middle == point.bb_lower == point.bb_upper == 10
    assert point.relative_volume is None
    assert point.rsi_trough_confirmed is False


@pytest.mark.parametrize(
    "change",
    ["negative_volume", "invalid_close", "invalid_range", "wrong_date", "other_instrument"],
)
def test_invalid_observed_ohlcv_or_identity_is_rejected(change: str) -> None:
    days, bars, config = fixture((10, 12, 14))
    bar = bars[days[1]]
    if change == "negative_volume":
        bar = replace(bar, volume=Decimal(-1))
    elif change == "invalid_close":
        bar = replace(bar, close=Decimal("NaN"))
    elif change == "invalid_range":
        bar = replace(bar, low=Decimal(100))
    elif change == "wrong_date":
        bar = replace(bar, session_date=days[0])
    else:
        bar = replace(bar, instrument_id=UUID(int=2))
    bars[days[1]] = bar
    with pytest.raises(ValueError):
        calculate_indicators(bars, days, days[-1], config)
