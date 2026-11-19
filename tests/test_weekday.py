"""Wednesday-selected events include losing outcomes and preserve calendar gaps."""

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal, localcontext

import pytest

from harns.analytics.weekday import WeekdayConfig, analyze_weekday


def fixture() -> tuple[tuple[date, ...], dict[date, Decimal], WeekdayConfig]:
    start = date(2026, 1, 2)  # Warm-up Friday for Monday's close-to-close return.
    sessions = tuple(
        start + timedelta(days=i) for i in range(22) if (start + timedelta(days=i)).weekday() < 5
    )
    values = (100, 90, 81, 72, 80, 90, 81, 72, 64, 60, 56, 60, 64, 72, 80, 90)
    prices = dict(zip(sessions, map(Decimal, values), strict=True))
    return (
        sessions,
        prices,
        WeekdayConfig(date(2026, 1, 5), date(2026, 1, 19), date(2026, 1, 23), Decimal(0)),
    )


def test_selected_events_include_failure_and_unconditional_non_signal_weeks() -> None:
    sessions, prices, config = fixture()
    result = analyze_weekday(prices, sessions, config)
    assert [event.detected_on for event in result.events] == [date(2026, 1, 7), date(2026, 1, 14)]
    assert [event.gross_return for event in result.events] == [Decimal("0.25"), Decimal("-0.125")]
    sample, out = result.summaries
    assert sample.period == "in_sample" and out.period == "out_of_sample"
    assert sample.eligible_weeks == sample.selected == sample.completed == 2
    assert sample.full_pattern_matches == sample.positive == sample.nonpositive == 1
    assert sample.positive_endpoint_rate == Decimal("0.5")
    assert sample.full_pattern_match_rate == Decimal("0.5")
    assert sample.mean_return == sample.median_return == Decimal("0.0625")
    assert out.eligible_weeks == out.unconditional_completed == 1
    assert out.selected == 0 and out.mean_return is None
    assert out.positive_endpoint_rate is None and out.full_pattern_match_rate is None
    assert out.unconditional_mean_return == Decimal("0.25")


def test_full_pattern_requires_two_positive_days_not_just_positive_total() -> None:
    sessions, prices, config = fixture()
    prices[date(2026, 1, 8)] = Decimal(70)
    result = analyze_weekday(prices, sessions, config)
    assert result.events[0].gross_return == Decimal("0.25")
    assert result.events[0].full_pattern_match is False
    assert result.summaries[0].full_pattern_matches == 0
    assert result.summaries[0].positive_endpoint_rate == Decimal("0.5")
    assert result.summaries[0].full_pattern_failures == 2
    assert result.summaries[0].full_pattern_match_rate == 0


def test_outcomes_cannot_change_wednesday_selection() -> None:
    sessions, prices, config = fixture()
    before = analyze_weekday(prices, sessions, config)
    prices[date(2026, 1, 15)] = Decimal(100)
    prices[date(2026, 1, 16)] = Decimal(120)
    after = analyze_weekday(prices, sessions, config)
    assert [event.detected_on for event in before.events] == [
        event.detected_on for event in after.events
    ]
    assert before.events[1].gross_return != after.events[1].gross_return


def test_flat_condition_day_does_not_count_as_down() -> None:
    sessions, prices, config = fixture()
    prices[date(2026, 1, 6)] = prices[date(2026, 1, 5)]
    result = analyze_weekday(prices, sessions, config)
    assert [event.detected_on for event in result.events] == [date(2026, 1, 14)]
    assert result.summaries[0].eligible_weeks == result.summaries[0].unconditional_completed == 2


def test_missing_forward_price_does_not_remove_event_or_bridge_gap() -> None:
    sessions, prices, config = fixture()
    del prices[date(2026, 1, 8)]
    result = analyze_weekday(prices, sessions, config)
    assert len(result.events) == 2
    assert result.events[0].reason == "missing_outcome_price"
    assert result.events[0].gross_return is None
    assert result.summaries[0].completed == result.summaries[0].incomplete == 1
    assert result.summaries[0].mean_return == Decimal("-0.125")


def test_missing_condition_and_holiday_weeks_are_excluded() -> None:
    sessions, prices, config = fixture()
    del prices[date(2026, 1, 6)]
    sessions = tuple(day for day in sessions if day != date(2026, 1, 16))
    del prices[date(2026, 1, 16)]
    result = analyze_weekday(prices, sessions, config)
    assert result.events == ()
    assert [(item.week_start, item.reason) for item in result.exclusions] == [
        (date(2026, 1, 5), "missing_condition_price"),
        (date(2026, 1, 12), "non_five_session_week"),
    ]


def test_incomplete_final_week_and_future_invariance() -> None:
    sessions, prices, config = fixture()
    config = replace(config, as_of=date(2026, 1, 14))
    # Split can be after the analysis cutoff: the OOS period is empty.
    result = analyze_weekday(prices, sessions, config)
    assert result.events[-1].reason == "incomplete_outcome_window"
    assert result.summaries[0].completed == 1 and result.summaries[0].incomplete == 1
    assert result.summaries[0].positive_endpoint_rate == 1
    assert result.summaries[0].full_pattern_match_rate == 1
    assert result.summaries[0].full_pattern_failures == 0
    assert result.summaries[0].incomplete == 1
    assert result.summaries[1].eligible_weeks == 0
    for day in prices:
        if day > config.as_of:
            prices[day] = Decimal("NaN")
    assert analyze_weekday(prices, sessions, config) == result
    assert (
        analyze_weekday(
            {day: value for day, value in prices.items() if day <= config.as_of},
            tuple(day for day in sessions if day <= config.as_of),
            config,
        )
        == result
    )


def test_split_and_partial_start_weeks_are_excluded() -> None:
    sessions, prices, config = fixture()
    config = replace(config, start=date(2026, 1, 6), split=date(2026, 1, 14))
    result = analyze_weekday(prices, sessions, config)
    assert result.events == ()
    assert [item.reason for item in result.exclusions] == [
        "partial_start_week",
        "split_boundary_week",
    ]
    assert result.summaries[1].eligible_weeks == 1


def test_missing_warmup_and_unfinished_condition_are_explicit() -> None:
    sessions, prices, config = fixture()
    del prices[sessions[0]]
    config = replace(config, as_of=date(2026, 1, 13))
    result = analyze_weekday(prices, sessions, config)
    assert result.events == ()
    assert [item.reason for item in result.exclusions] == [
        "missing_condition_price",
        "incomplete_condition_window",
    ]


def test_cost_sensitivity_and_precision_are_explicit() -> None:
    sessions, prices, config = fixture()
    config = replace(config, per_side_cost_bps=Decimal(100))
    result = analyze_weekday(prices, sessions, config)
    with localcontext() as context:
        context.prec = 28
        expected = Decimal("1.25") * Decimal("0.99") / Decimal("1.01") - 1
    assert result.events[0].cost_sensitivity_return == expected
    assert result.summaries[0].mean_cost_sensitivity_return is not None
    with localcontext() as context:
        context.prec = 6
        assert analyze_weekday(prices, sessions, config) == result
    assert "hypothetical_close_cost_sensitivity_not_trading_backtest" in result.warnings
    assert "multiple_testing_and_sample_uncertainty" in result.warnings


@pytest.mark.parametrize("cost", [Decimal(-1), Decimal(10000), Decimal("NaN"), Decimal("Infinity")])
def test_invalid_cost_rejected(cost: Decimal) -> None:
    with pytest.raises(ValueError):
        WeekdayConfig(date(2026, 1, 5), date(2026, 1, 19), date(2026, 1, 23), cost)


def test_invalid_period_and_grid_rejected() -> None:
    sessions, prices, config = fixture()
    with pytest.raises(ValueError):
        replace(config, start=date(2026, 1, 24))
    with pytest.raises(ValueError):
        replace(config, split=config.start)
    with pytest.raises(ValueError, match="sessions"):
        analyze_weekday(prices, sessions + (sessions[-1],), config)
    prices[date(2026, 1, 4)] = Decimal(100)
    with pytest.raises(ValueError, match="non-session"):
        analyze_weekday(prices, sessions, config)


@pytest.mark.parametrize("value", [Decimal(0), Decimal(-1), Decimal("NaN")])
def test_invalid_observed_prices_rejected(value: Decimal) -> None:
    sessions, prices, config = fixture()
    prices[sessions[2]] = value
    with pytest.raises(ValueError, match="positive finite"):
        analyze_weekday(prices, sessions, config)
