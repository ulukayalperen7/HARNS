"""Hand-calculated event studies; session horizons must not skip missing prices."""

from datetime import date, timedelta
from decimal import Decimal, localcontext

import pytest

from harns.analytics.catchup import CatchUpConfig, analyze_catchup


def fixture() -> tuple[tuple[date, ...], dict[str, dict[date, Decimal]]]:
    # Synthetic consecutive sessions, not a real exchange calendar.
    sessions = tuple(date(2026, 1, 1) + timedelta(days=i) for i in range(7))
    values = {
        "A": (100, 100, 110, 121, 121, 121, 121),
        "B": (100, 110, 110, 110, 121, 121, 121),
        "C": (100, 110, 110, 110, 121, 121, 121),
    }
    return sessions, {
        symbol: dict(zip(sessions, map(Decimal, prices), strict=True))
        for symbol, prices in values.items()
    }


def test_peer_ranking_uses_other_peers_and_fractional_return_units() -> None:
    sessions, prices = fixture()
    result = analyze_catchup(
        prices, sessions, CatchUpConfig(sessions[0], sessions[1], lookback=1, horizons=(1, 2))
    )
    first = result.ranking[0]
    assert first.symbol == "A"
    assert first.stock_return == Decimal(0)
    assert first.reference_return == Decimal("0.10")
    assert first.gap == Decimal("-0.10")


def test_historical_outperformance_and_full_gap_closure_are_separate() -> None:
    sessions, prices = fixture()
    config = CatchUpConfig(sessions[0], sessions[3], lookback=1, horizons=(1, 2))
    result = analyze_catchup(prices, sessions, config)
    event = next(event for event in result.events if event.symbol == "A")
    assert event.detected_on == sessions[1]
    assert event.initial_gap == Decimal("-0.1")
    assert event.outcomes[0].relative_return == Decimal("0.1")
    assert event.outcomes[1].relative_return == Decimal("0.21")
    assert event.outcomes[0].gap_closed is True
    summary = next(item for item in result.summaries if item.symbol == "A" and item.horizon == 1)
    assert summary.completed == 1
    assert summary.positive == 1
    assert summary.nonpositive == 0
    assert summary.positive_relative_return_rate == Decimal(1)
    assert summary.gap_closure_rate == Decimal(1)


def test_incomplete_horizons_are_retained_but_excluded_from_statistics() -> None:
    sessions, prices = fixture()
    result = analyze_catchup(
        prices, sessions, CatchUpConfig(sessions[0], sessions[1], lookback=1, horizons=(1, 2))
    )
    event = result.events[0]
    assert all(outcome.relative_return is None for outcome in event.outcomes)
    summary = next(item for item in result.summaries if item.symbol == "A" and item.horizon == 2)
    assert summary.completed == 0
    assert summary.incomplete == 1
    assert summary.positive_relative_return_rate is None
    assert summary.gap_closure_rate is None and summary.unclosed_gap_rate is None


@pytest.mark.parametrize("reference", ["other_peers", "selected_group"])
def test_future_prices_do_not_change_past_report(reference: str) -> None:
    sessions, prices = fixture()
    config = CatchUpConfig(
        sessions[0], sessions[3], lookback=1, horizons=(1, 2), reference=reference
    )
    original = analyze_catchup(prices, sessions, config)
    for series in prices.values():
        series[sessions[6]] = Decimal("999999")
    assert analyze_catchup(prices, sessions, config) == original
    truncated = {
        symbol: {day: price for day, price in series.items() if day <= config.as_of}
        for symbol, series in prices.items()
    }
    assert analyze_catchup(truncated, sessions[:4], config) == original


@pytest.mark.parametrize("reference", ["other_peers", "selected_group"])
def test_missing_intermediate_session_does_not_shorten_horizon(reference: str) -> None:
    sessions, prices = fixture()
    del prices["A"][sessions[2]]
    result = analyze_catchup(
        prices,
        sessions,
        CatchUpConfig(sessions[0], sessions[3], lookback=1, horizons=(1, 2), reference=reference),
    )
    event = next(event for event in result.events if event.symbol == "A")
    assert event.outcomes[1].relative_return is None
    assert event.outcomes[1].reason == "missing_price"
    assert result.excluded_signal_dates == (sessions[2], sessions[3])


def test_overlap_suppression_uses_longest_declared_horizon() -> None:
    sessions, _ = fixture()
    prices = {
        "A": dict.fromkeys(sessions, Decimal(100)),
        "B": dict(zip(sessions, map(Decimal, (100, 110, 121, 133, 146, 160, 176)), strict=True)),
    }
    result = analyze_catchup(
        prices, sessions, CatchUpConfig(sessions[0], sessions[-1], lookback=1, horizons=(1, 3))
    )
    assert [event.detected_on for event in result.events] == [sessions[1], sessions[5]]
    assert result.suppressed_events == 4


def test_nonpositive_outcomes_count_as_false_positives() -> None:
    sessions, _ = fixture()
    prices = {
        "A": dict.fromkeys(sessions, Decimal(100)),
        "B": dict(zip(sessions, map(Decimal, (100, 110, 121, 133, 146, 160, 176)), strict=True)),
    }
    result = analyze_catchup(
        prices, sessions, CatchUpConfig(sessions[0], sessions[2], lookback=1, horizons=(1,))
    )
    summary = next(item for item in result.summaries if item.symbol == "A")
    assert summary.completed == 1
    assert summary.nonpositive == 1
    assert summary.positive_relative_return_rate == Decimal(0)
    assert summary.mean_relative_return == Decimal("-0.1")


def test_small_relative_gain_is_not_a_closed_gap() -> None:
    sessions, _ = fixture()
    prices = {
        "A": dict(zip(sessions[:4], map(Decimal, (100, 90, 91, 91)), strict=True)),
        "B": dict(zip(sessions[:4], map(Decimal, (100, 110, 110, 110)), strict=True)),
    }
    result = analyze_catchup(
        prices, sessions[:4], CatchUpConfig(sessions[0], sessions[2], lookback=1, horizons=(1,))
    )
    summary = next(s for s in result.summaries if s.symbol == "A")
    assert summary.completed == 1 and summary.positive == 1
    assert summary.positive_relative_return_rate == 1
    assert summary.closed_gaps == 0 and summary.unclosed_gaps == 1
    assert summary.gap_closure_rate == 0 and summary.unclosed_gap_rate == 1
    assert summary.mean_relative_return is not None and summary.mean_relative_return > 0


def test_positive_relative_return_does_not_imply_original_gap_closed() -> None:
    sessions, _ = fixture()
    prices = {
        "A": dict(zip(sessions[:3], map(Decimal, (100, 50, 85)), strict=True)),
        "B": dict(zip(sessions[:3], map(Decimal, (100, 110, 110)), strict=True)),
    }
    result = analyze_catchup(
        prices, sessions[:3], CatchUpConfig(sessions[0], sessions[2], lookback=1, horizons=(1,))
    )
    event = next(event for event in result.events if event.symbol == "A")
    assert event.outcomes[0].relative_return == Decimal("0.7")
    assert event.outcomes[0].gap_closed is False


@pytest.mark.parametrize(
    "change",
    [
        {"lookback": 0},
        {"horizons": ()},
        {"horizons": (0,)},
        {"horizons": (1, 1)},
        {"lag_threshold": Decimal("NaN")},
        {"lag_threshold": Decimal("-0.1")},
    ],
)
def test_invalid_research_configuration_is_rejected(change: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        CatchUpConfig(date(2024, 1, 1), date(2026, 9, 10), **change)  # type: ignore[arg-type]


def test_one_peer_and_duplicate_sessions_are_rejected() -> None:
    sessions, prices = fixture()
    config = CatchUpConfig(sessions[0], sessions[-1], lookback=1)
    with pytest.raises(ValueError, match="two"):
        analyze_catchup({"A": prices["A"]}, sessions, config)
    with pytest.raises(ValueError, match="sessions"):
        analyze_catchup(prices, sessions + (sessions[-1],), config)


def test_decimal_results_do_not_depend_on_callers_precision() -> None:
    sessions, _ = fixture()
    prices = {
        "A": dict(zip(sessions[:4], map(Decimal, (100, 99, 103, 105)), strict=True)),
        "B": dict(zip(sessions[:4], map(Decimal, (100, 110, 111, 112)), strict=True)),
    }
    config = CatchUpConfig(sessions[0], sessions[3], lookback=1, horizons=(1, 2))
    expected = analyze_catchup(prices, sessions[:4], config)
    with localcontext() as context:
        context.prec = 6
        assert analyze_catchup(prices, sessions[:4], config) == expected


def test_selected_group_reference_changes_ranking_forward_and_full_closure() -> None:
    sessions, _ = fixture()
    prices = {
        "A": dict(zip(sessions[:3], map(Decimal, (100, 90, 100)), strict=True)),
        "B": dict(zip(sessions[:3], map(Decimal, (100, 100, 100)), strict=True)),
        "C": dict(zip(sessions[:3], map(Decimal, (100, 120, 144)), strict=True)),
    }
    config = CatchUpConfig(
        sessions[0],
        sessions[2],
        lookback=1,
        horizons=(1,),
        sector_strength_min=Decimal("-.01"),
        reference="selected_group",
    )
    result = analyze_catchup(prices, sessions[:3], config)
    event = next(e for e in result.events if e.symbol == "A")
    assert event.initial_gap == Decimal("-.1")
    # Forward median is A's own1/9 return, rather than the other peers'.1 median.
    assert event.outcomes[0].relative_return == 0
    assert event.outcomes[0].gap_closed is True
    rank = next(r for r in result.ranking if r.symbol == "A")
    assert rank.reference_return == rank.stock_return
    assert rank.gap == 0


def test_selected_group_negative_median_does_not_pass_sector_strength_gate() -> None:
    sessions, _ = fixture()
    prices = {
        s: dict(zip(sessions[:2], map(Decimal, v), strict=True))
        for s, v in {"A": (100, 90), "B": (100, 99), "C": (100, 120)}.items()
    }
    selected = analyze_catchup(
        prices,
        sessions[:2],
        CatchUpConfig(
            sessions[0], sessions[1], lookback=1, horizons=(1,), reference="selected_group"
        ),
    )
    peers = analyze_catchup(
        prices, sessions[:2], CatchUpConfig(sessions[0], sessions[1], lookback=1, horizons=(1,))
    )
    assert selected.events == ()
    assert any(e.symbol == "A" for e in peers.events)
    assert selected.ranking[0].reference_return == Decimal("-.01")


def test_reference_requires_a_supported_explicit_name() -> None:
    with pytest.raises(ValueError, match="reference"):
        CatchUpConfig(date(2024, 1, 1), date(2026, 9, 10), reference="sector")
