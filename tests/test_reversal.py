"""Touch cohorts share a causal anchor and never shorten scheduled forward windows."""

from dataclasses import replace
from datetime import date
from decimal import Decimal, localcontext

import pytest

from harns.analytics.reversal import ReversalConfig, analyze_reversals
from harns.domain.prices import PriceBar
from tests.test_indicators import fixture


def inputs() -> tuple[tuple[date, ...], dict[date, PriceBar], ReversalConfig]:
    days, bars, indicators = fixture((10, 12, 10, 8, 9, 12, 10, 11, 12))
    bars = {day: replace(bar, low=bar.close) for day, bar in bars.items()}
    bars[days[4]] = replace(bars[days[4]], low=Decimal(8), volume=Decimal(30))
    config = ReversalConfig(
        days[0],
        days[-1],
        indicators=replace(indicators, bb_multiplier=Decimal(1)),
        horizons=(1, 3),
        min_sample=2,
    )
    return days, bars, config


def test_touch_events_keep_losses_and_all_forward_horizons() -> None:
    days, bars, config = inputs()
    result = analyze_reversals(bars, days, config)
    assert [event.detected_on for event in result.events] == [days[2], days[3], days[4], days[6]]
    assert result.events[0].outcomes[0].return_fraction == Decimal("-0.2")
    assert result.events[0].outcomes[1].return_fraction == Decimal("0.2")
    summary = next(
        item for item in result.summaries if item.cohort == "all_touches" and item.horizon == 1
    )
    assert summary.events == summary.completed == 4
    assert summary.positive == 3 and summary.nonpositive == 1
    assert summary.hit_rate == Decimal("0.75")


def test_confirmed_trough_cohort_is_not_backdated_and_uses_same_anchor() -> None:
    days, bars, config = inputs()
    result = analyze_reversals(bars, days, config)
    combined = [event for event in result.events if event.rsi_volume is True]
    assert len(combined) == 1 and combined[0].detected_on == days[4]
    assert combined[0].rsi_pivot_on == days[3]
    assert combined[0].outcomes[0].return_fraction == Decimal("0.333333333333333333333333333")
    summary = next(
        item
        for item in result.summaries
        if item.cohort == "confirmed_rsi_trough_high_volume" and item.horizon == 1
    )
    assert summary.events == summary.completed == 1
    assert summary.small_sample is True


def test_missing_intermediate_bar_invalidates_outcome_and_resets_detection() -> None:
    days, bars, config = inputs()
    del bars[days[3]]
    result = analyze_reversals(bars, days, config)
    event = next(item for item in result.events if item.detected_on == days[2])
    assert event.outcomes[1].return_fraction is None
    assert event.outcomes[1].reason == "missing_price"
    assert days[3] in result.missing_sessions
    assert days[4] in result.excluded_signal_dates


def test_final_touches_retain_incomplete_outcomes_and_unknown_cohorts() -> None:
    days, bars, config = inputs()
    config = replace(config, as_of=days[2])
    result = analyze_reversals(bars, days, config)
    assert len(result.events) == 1
    event = result.events[0]
    assert event.rsi_volume is None and event.bearish_cloud is None
    assert all(outcome.reason == "incomplete_horizon" for outcome in event.outcomes)
    summary = result.summaries[0]
    assert summary.completed == 0 and summary.incomplete == 1 and summary.hit_rate is None
    assert (
        next(
            item for item in result.summaries if item.cohort == "bearish_supertrend_below_cloud"
        ).unknown_conditions
        == 1
    )


def test_bearish_cohort_waits_for_displaced_cloud_warmup() -> None:
    days, bars, indicators = fixture((20, 18, 16, 14, 12, 10, 8, 6))
    config = ReversalConfig(
        days[0], days[-1], indicators=replace(indicators, bb_multiplier=Decimal(1)), horizons=(1,)
    )
    result = analyze_reversals(bars, days, config)
    assert result.events[0].bearish_cloud is None
    assert [event.detected_on for event in result.events if event.bearish_cloud] == list(days[5:])


def test_history_before_start_warms_indicators_and_future_values_cannot_change_past() -> None:
    days, bars, config = inputs()
    config = replace(config, start=days[4], as_of=days[6])
    result = analyze_reversals(bars, days, config)
    assert result.events[0].rsi_volume is True
    bars[days[-1]] = replace(bars[days[-1]], close=Decimal("NaN"))
    assert analyze_reversals(bars, days, config) == result
    assert (
        analyze_reversals(
            {day: bar for day, bar in bars.items() if day <= config.as_of}, days[:7], config
        )
        == result
    )
    with localcontext() as context:
        context.prec = 6
        assert analyze_reversals(bars, days, config) == result


def test_zero_forward_return_counts_as_failure_and_overlapping_touches_remain() -> None:
    days, bars, indicators = fixture((10, 10, 10, 10, 10))
    config = ReversalConfig(days[0], days[-1], indicators=indicators, horizons=(1,))
    result = analyze_reversals(bars, days, config)
    assert [event.detected_on for event in result.events] == list(days[1:])
    summary = result.summaries[0]
    assert summary.completed == 3 and summary.incomplete == 1
    assert summary.positive == 0 and summary.nonpositive == 3 and summary.hit_rate == 0
    assert "overlapping_events_are_not_independent" in result.warnings


@pytest.mark.parametrize(
    "change",
    [
        {"horizons": ()},
        {"horizons": (1, 1)},
        {"min_sample": 0},
        {"high_volume_ratio": Decimal("NaN")},
    ],
)
def test_invalid_event_config_rejected(change: dict[str, object]) -> None:
    days, _, config = inputs()
    with pytest.raises(ValueError):
        replace(config, **change)  # type: ignore[arg-type]
