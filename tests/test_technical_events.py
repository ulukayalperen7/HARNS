"""Hand-checked event dates and censored outcomes protect against hindsight selection."""

from dataclasses import replace
from datetime import date
from decimal import Decimal, localcontext

import pytest

from harns.analytics.technical_events import TechnicalEventConfig, analyze_technical_events
from harns.analytics.trend import TrendConfig
from harns.domain.prices import PriceBar
from tests.test_indicators import fixture


def study(
    values: tuple[int, ...],
) -> tuple[tuple[date, ...], dict[date, PriceBar], TechnicalEventConfig]:
    days, bars, indicators = fixture(values)
    config = TechnicalEventConfig(
        days[0],
        days[3],
        days[-1],
        indicators=replace(
            indicators,
            bb_multiplier=Decimal(1),
            rsi_period=1,
            atr_period=1,
            conversion_period=1,
            base_period=1,
            span_period=1,
            cloud_shift=1,
        ),
        trend=TrendConfig(
            sma_periods=(2,),
            ema_periods=(2,),
            kama_period=2,
            kama_fast=1,
            kama_slow=3,
            macd_fast=1,
            macd_slow=2,
            macd_signal=1,
            pivot_left=1,
            pivot_right=1,
        ),
        horizons=(1, 2),
        min_sample=3,
        persistence=2,
    )
    return days, bars, config


@pytest.mark.parametrize(
    "values,family,index",
    [
        ((10, 12, 14, 16, 18, 20), "bollinger_middle_continuation_up", 2),
        ((20, 18, 16, 14, 12, 10), "bollinger_middle_rejection_down", 2),
        ((10, 12, 10, 12, 10, 12), "rsi_trough", 3),
        ((10, 12, 10, 12, 10, 12), "rsi_peak", 4),
        ((10, 12, 10, 12, 14, 16), "kama_cross_up", 3),
        ((10, 12, 10, 12, 14, 16), "kama_slope_up", 3),
        ((10, 12, 10, 12, 14, 16), "kama_persistence_up", 4),
        ((10, 15, 8, 20, 10, 9), "supertrend_flip_up", 1),
        ((10, 15, 8, 20, 10, 9), "supertrend_flip_down", 2),
        ((10, 15, 8, 20, 10, 9), "cloud_breakout_down", 2),
        ((10, 15, 8, 20, 10, 9), "cloud_breakout_up", 3),
        ((10, 15, 8, 7, 10, 12), "cloud_rejection_below", 3),
        ((10, 8, 15, 16, 10, 12), "cloud_rejection_above", 3),
        ((10, 8, 12, 8, 10, 12), "support_touch", 3),
        ((10, 14, 11, 14, 10, 12), "resistance_touch", 3),
    ],
)
def test_family_recognized_on_completed_bar(
    values: tuple[int, ...], family: str, index: int
) -> None:
    days, bars, config = study(values)
    result = analyze_technical_events(bars, days, config)
    event = next(e for e in result.events if e.family == family and e.detected_on == days[index])
    if family.startswith("rsi_"):
        assert event.pivot_on == days[index - 1]
    if family == "support_touch":
        assert (
            event.level == 7 and event.pivot_on == days[1] and event.level_confirmed_on == days[2]
        )
        assert not any(e.family == family and e.detected_on <= days[2] for e in result.events)


@pytest.mark.parametrize(
    "values,family",
    [
        ((10, 20, 30, 35, 32, 34), "cloud_return_from_above"),
        ((40, 30, 20, 15, 18, 20), "cloud_return_from_below"),
    ],
)
def test_cloud_return_is_not_assigned_a_directional_success(
    values: tuple[int, ...], family: str
) -> None:
    days, bars, config = study(values)
    config = replace(config, indicators=replace(config.indicators, base_period=2, span_period=3))
    result = analyze_technical_events(bars, days, config)
    event = next(e for e in result.events if e.family == family and e.detected_on == days[4])
    assert event.direction == 0 and event.outcomes[0].return_fraction is not None
    assert (
        event.outcomes[0].directional_return is None
        and event.outcomes[0].any_favorable_close is None
    )


def test_endpoint_and_within_window_success_are_different() -> None:
    days, bars, config = study((10, 8, 12, 7, 11, 10))
    result = analyze_technical_events(bars, days, config)
    event = next(
        e for e in result.events if e.family == "bollinger_lower_touch" and e.detected_on == days[1]
    )
    outcome = event.outcomes[1]
    assert outcome.return_fraction == Decimal("-0.125")
    assert outcome.directional_return == Decimal("-0.125")
    assert outcome.max_favorable_close_return == Decimal("0.5")
    assert outcome.max_adverse_close_return == Decimal("-0.125")
    assert outcome.any_favorable_close is True


def test_sample_boundary_and_nonoverlap_sensitivity_do_not_reuse_windows() -> None:
    days, bars, config = study((10,) * 8)
    config = replace(config, split=days[4])
    result = analyze_technical_events(bars, days, config)
    summaries = {
        s.period: s
        for s in result.summaries
        if s.family == "bollinger_lower_touch" and s.cohort == "all" and s.horizon == 1
    }
    assert summaries["full"].completed == 6 and summaries["full"].nonoverlap_completed == 3
    assert summaries["in_sample"].completed == 2 and summaries["in_sample"].incomplete == 1
    assert summaries["in_sample"].unavailable_outcomes == {"split_boundary_horizon": 1}
    assert summaries["out_of_sample"].completed == 3
    assert (
        summaries["full"].endpoint_positive == 0 and summaries["full"].within_window_positive == 0
    )
    assert summaries["full"].endpoint_interval is not None
    assert summaries["full"].endpoint_interval.lower == 0
    assert summaries["full"].endpoint_interval.upper is not None
    assert summaries["full"].nonoverlap_mean_return == 0
    assert "nonoverlap_does_not_establish_independence" in result.warnings


def test_gaps_invalidate_whole_window_and_clear_confirmed_levels() -> None:
    days, bars, config = study((10, 8, 12, 8, 10, 12))
    del bars[days[2]]
    result = analyze_technical_events(bars, days, config)
    event = next(
        e for e in result.events if e.family == "bollinger_lower_touch" and e.detected_on == days[1]
    )
    assert event.outcomes[1].reason == "missing_price"
    assert event.outcomes[1].return_fraction is None
    assert not any(e.family == "support_touch" and e.detected_on == days[3] for e in result.events)


def test_unknown_volume_is_not_a_failed_confirmation() -> None:
    days, bars, config = study((10,) * 8)
    bars = {day: replace(bar, volume=None) for day, bar in bars.items()}
    result = analyze_technical_events(bars, days, config)
    assert all(e.high_volume is None for e in result.events)
    row = next(
        s
        for s in result.summaries
        if s.family == "bollinger_lower_touch"
        and s.cohort == "high_volume"
        and s.period == "full"
        and s.horizon == 1
    )
    assert row.events == 0 and row.unknown_conditions == 7
    assert row.endpoint_interval is not None
    assert row.endpoint_interval.value is None and row.small_sample


def test_prefix_causality_and_ambient_decimal_context() -> None:
    days, bars, config = study((10, 8, 12, 8, 10, 12, 9, 14))
    result = analyze_technical_events(bars, days, config)
    cutoff = days[5]
    bounded = replace(config, as_of=cutoff)
    before = analyze_technical_events(bars, days, bounded)
    assert [
        (e.family, e.detected_on, e.pivot_on) for e in result.events if e.detected_on <= cutoff
    ] == [(e.family, e.detected_on, e.pivot_on) for e in before.events]
    bars[days[-1]] = replace(bars[days[-1]], close=Decimal("NaN"))
    assert analyze_technical_events(bars, days, bounded) == before
    with localcontext() as context:
        context.prec = 5
        context.Emax = 9
        assert analyze_technical_events(bars, days, bounded) == before


def test_downward_hypothesis_separates_path_improvement_from_endpoint() -> None:
    days, bars, config = study((10, 12, 8, 13, 10, 9))
    event = next(
        e
        for e in analyze_technical_events(bars, days, config).events
        if e.family == "bollinger_upper_touch" and e.detected_on == days[1]
    )
    outcome = event.outcomes[1]
    assert outcome.return_fraction is not None and outcome.return_fraction > 0
    assert outcome.directional_return == -outcome.return_fraction
    assert outcome.any_favorable_close is True


def test_kama_down_changes_and_persistence_are_not_repeated() -> None:
    days, bars, config = study((20, 18, 20, 18, 16, 14))
    events = analyze_technical_events(bars, days, config).events
    assert any(e.family == "kama_cross_down" and e.detected_on == days[3] for e in events)
    assert any(e.family == "kama_slope_down" and e.detected_on == days[3] for e in events)
    assert [e.detected_on for e in events if e.family == "kama_persistence_down"] == [days[4]]


def test_in_sample_summary_cannot_change_with_test_prices() -> None:
    days, bars, config = study((10,) * 8)
    config = replace(config, split=days[4])
    before = analyze_technical_events(bars, days, config)
    altered = {
        day: replace(bar, open=Decimal(100), high=Decimal(101), low=Decimal(99), close=Decimal(100))
        if day >= config.split
        else bar
        for day, bar in bars.items()
    }
    after = analyze_technical_events(altered, days, config)
    assert [s for s in before.summaries if s.period == "in_sample"] == [
        s for s in after.summaries if s.period == "in_sample"
    ]
    assert not any(e.family in {"rsi_trough", "rsi_peak"} for e in before.events)


def test_lower_combined_cohorts_match_focused_study_and_preserve_confirmation_date() -> None:
    from harns.analytics.reversal import analyze_reversals
    from tests.test_reversal import inputs

    days, bars, focused_config = inputs()
    focused = analyze_reversals(bars, days, focused_config)
    config = TechnicalEventConfig(
        days[0],
        days[5],
        days[-1],
        indicators=focused_config.indicators,
        horizons=focused_config.horizons,
        min_sample=2,
    )
    result = analyze_technical_events(bars, days, config)
    chosen = [
        e for e in result.events if e.family == "bollinger_lower_touch" and e.rsi_volume is True
    ]
    assert len(chosen) == 1 and chosen[0].detected_on == days[4]
    assert chosen[0].rsi_pivot_on == days[3]
    for cohort in ("confirmed_rsi_trough_high_volume", "bearish_supertrend_below_cloud"):
        for horizon in config.horizons:
            broad = next(
                s
                for s in result.summaries
                if s.family == "bollinger_lower_touch"
                and s.cohort == cohort
                and s.period == "full"
                and s.horizon == horizon
            )
            narrow = next(
                s for s in focused.summaries if s.cohort == cohort and s.horizon == horizon
            )
            assert (
                broad.events,
                broad.completed,
                broad.incomplete,
                broad.endpoint_positive,
                broad.unknown_conditions,
            ) == (
                narrow.events,
                narrow.completed,
                narrow.incomplete,
                narrow.positive,
                narrow.unknown_conditions,
            )


@pytest.mark.parametrize(
    "change",
    [
        {"split": date(2020, 1, 1)},
        {"horizons": ()},
        {"horizons": (True,)},
        {"horizons": (1, 1)},
        {"horizons": (253,)},
        {"persistence": 1},
        {"min_sample": False},
        {"high_volume_ratio": Decimal("NaN")},
    ],
)
def test_invalid_study_parameters_are_rejected(change: dict[str, object]) -> None:
    _, _, config = study((10,) * 6)
    with pytest.raises(ValueError):
        replace(config, **change)  # type: ignore[arg-type]
