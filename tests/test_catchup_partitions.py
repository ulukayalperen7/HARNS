"""Chronological catch-up windows censor outcomes and reset selection at the split."""

from dataclasses import replace
from datetime import date, datetime, timedelta
from decimal import Decimal, localcontext

import pytest

from harns.analytics import catchup
from harns.analytics.catchup import CatchUpConfig
from tests.test_catchup import fixture


def persistent_lag() -> tuple[tuple[date, ...], dict[str, dict[date, Decimal]], CatchUpConfig]:
    sessions, _ = fixture()
    prices = {
        "A": dict.fromkeys(sessions, Decimal(100)),
        "B": dict(zip(sessions, map(Decimal, (100, 110, 121, 133, 146, 160, 176)), strict=True)),
    }
    return sessions, prices, CatchUpConfig(sessions[0], sessions[-1], lookback=1, horizons=(1, 3))


def test_split_censors_forward_outcomes_and_resets_suppression() -> None:
    assert hasattr(catchup, "analyze_catchup_partitions")
    sessions, prices, config = persistent_lag()
    result = catchup.analyze_catchup_partitions(prices, sessions, config, sessions[3])
    before, after = result.periods
    assert (before.period, after.period) == ("in_sample", "out_of_sample")
    assert before.as_of == sessions[2] and after.start == sessions[3]
    assert [event.detected_on for event in before.result.events] == [sessions[1]]
    assert [event.detected_on for event in after.result.events] == [sessions[3]]
    first = before.result.events[0]
    assert first.outcomes[0].relative_return == Decimal("-.1")
    assert first.outcomes[1].relative_return is None
    assert first.outcomes[1].reason == "incomplete_horizon"
    assert after.result.events[0].outcomes[1].relative_return is not None
    short, long = before.uncertainty[:2]
    assert short.completed == 1 and short.positive_relative_interval.value == 0
    assert short.gap_closure_interval.value == 0
    assert long.completed == 0 and long.gap_closure_interval.reason == "insufficient_sample"
    assert "nominal_intervals_do_not_certify_independent_trials" in result.warnings
    assert "chronological_oos_not_certified_untouched_holdout" in result.warnings


@pytest.mark.parametrize("reference", ["selected_group", "other_peers"])
def test_partition_preserves_reference_definition_and_warmup(reference: str) -> None:
    assert hasattr(catchup, "analyze_catchup_partitions")
    sessions, prices, config = persistent_lag()
    config = replace(config, reference=reference, lag_threshold=Decimal(".04"))
    result = catchup.analyze_catchup_partitions(prices, sessions, config, sessions[3])
    assert result.periods[1].result == catchup.analyze_catchup(
        prices, sessions, replace(config, start=sessions[3])
    )
    assert result.periods[1].result.events[0].detected_on == sessions[3]


def test_future_changes_cannot_change_in_sample_measurements() -> None:
    assert hasattr(catchup, "analyze_catchup_partitions")
    sessions, prices, config = persistent_lag()
    original = catchup.analyze_catchup_partitions(prices, sessions, config, sessions[3])
    prices["A"][sessions[5]] = Decimal("9999")
    changed = catchup.analyze_catchup_partitions(prices, sessions, config, sessions[3])
    assert changed.periods[0] == original.periods[0]
    assert changed.periods[1] != original.periods[1]
    prices["A"][sessions[-1] + timedelta(days=1)] = Decimal("NaN")
    assert catchup.analyze_catchup_partitions(prices, sessions, config, sessions[3]) == changed


def test_missing_oos_price_retains_unavailable_windows_and_interval_denominator() -> None:
    assert hasattr(catchup, "analyze_catchup_partitions")
    sessions, prices, config = persistent_lag()
    del prices["A"][sessions[4]]
    result = catchup.analyze_catchup_partitions(prices, sessions, config, sessions[3])
    event = result.periods[1].result.events[0]
    assert all(outcome.reason == "missing_price" for outcome in event.outcomes)
    assert all(item.completed == 0 for item in result.periods[1].uncertainty)


@pytest.mark.parametrize("split", [date(2026, 1, 1), date(2026, 1, 8), datetime(2026, 1, 3)])
def test_invalid_partition_is_rejected(split: date) -> None:
    assert hasattr(catchup, "analyze_catchup_partitions")
    sessions, prices, config = persistent_lag()
    with pytest.raises(ValueError):
        catchup.analyze_catchup_partitions(prices, sessions, config, split)


def test_partition_statistics_ignore_process_decimal_context() -> None:
    assert hasattr(catchup, "analyze_catchup_partitions")
    sessions, prices, config = persistent_lag()
    expected = catchup.analyze_catchup_partitions(prices, sessions, config, sessions[3])
    with localcontext() as context:
        context.prec = 3
        assert catchup.analyze_catchup_partitions(prices, sessions, config, sessions[3]) == expected
