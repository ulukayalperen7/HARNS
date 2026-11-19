from dataclasses import FrozenInstanceError
from datetime import date, timedelta
from decimal import ROUND_DOWN, Decimal, Inexact, localcontext

import pytest

from harns.analytics.fx_relationship import FxRelationshipConfig, analyze_fx_relationship

D = Decimal
DAYS = tuple(date(2026, 1, 5) + timedelta(days=i) for i in range(5))


def series(*values: str) -> dict[date, Decimal]:
    return dict(zip(DAYS, map(D, values), strict=False))


def config(start: int = 1, end: int = 4, minimum: int = 2) -> FxRelationshipConfig:
    return FxRelationshipConfig(DAYS[start], DAYS[end], minimum)


def test_hand_checked_positive_and_negative_correlation() -> None:
    stock = series("100", "110", "132")  # Returns 0.1, 0.2.
    positive = series("10", "12", "16.8")  # Returns 0.2, 0.4.
    negative = series("10", "9", "7.2")  # Returns -0.1, -0.2.
    report = analyze_fx_relationship(stock, positive, DAYS, config(end=2))
    assert report.correlation == 1
    assert report.pair_count == 2
    assert report.mean_stock_return == D("0.15")
    assert report.mean_fx_return == D("0.3")
    assert tuple(p.stock_return for p in report.pairs) == (D("0.1"), D("0.2"))
    assert report.quadrant_counts.fx_up_stock_up == 2
    assert analyze_fx_relationship(stock, negative, DAYS, config(end=2)).correlation == -1
    with pytest.raises(FrozenInstanceError):
        report.pair_count = 99  # type: ignore[misc]


def test_constant_and_insufficient_samples_and_zero_quadrants() -> None:
    report = analyze_fx_relationship(
        series("10", "10", "10"), series("10", "12", "15"), DAYS, config(end=2)
    )
    assert report.correlation is None
    assert report.reason == "zero_variance"
    assert report.quadrant_counts.zero_pairs == 2
    report = analyze_fx_relationship({}, {}, DAYS, config(minimum=20))
    assert report.reason == "insufficient_sample"
    assert report.pair_count == 0
    assert report.mean_stock_return is None
    assert report.mean_fx_return is None


def test_missing_quote_excludes_both_neighbor_returns_without_bridging() -> None:
    stock = series("10", "11", "12", "13", "14")
    rates = series("10", "12", "15", "18", "20")
    del rates[DAYS[2]]
    report = analyze_fx_relationship(stock, rates, DAYS, config())
    assert tuple(p.date for p in report.pairs) == (DAYS[1], DAYS[4])
    assert tuple((e.date, e.reasons) for e in report.exclusions) == (
        (DAYS[2], ("missing_fx_current",)),
        (DAYS[3], ("missing_fx_previous",)),
    )


def test_previous_grid_date_warms_start_but_earlier_dates_are_not_used() -> None:
    levels = series("10", "11", "12", "13", "14")
    report = analyze_fx_relationship(levels, levels, DAYS, config(start=2, end=3))
    assert tuple(p.previous_date for p in report.pairs) == (DAYS[1], DAYS[2])
    report = analyze_fx_relationship(levels, levels, DAYS, config(start=0))
    assert report.exclusions[0].reasons == ("no_previous_session",)


def test_schedule_adjacency_does_not_require_consecutive_calendar_dates() -> None:
    sessions = (DAYS[0], DAYS[2], DAYS[4])
    levels = {sessions[0]: D(10), sessions[1]: D(11), sessions[2]: D(13)}
    report = analyze_fx_relationship(levels, levels, sessions, config(start=2))
    assert report.pair_count == 2
    assert report.correlation == 1


@pytest.mark.parametrize("value", [D("NaN"), D("sNaN"), D("Infinity"), D(0), D(-1), 10])
def test_invalid_nonfuture_levels(value: object) -> None:
    with pytest.raises(ValueError):
        analyze_fx_relationship({DAYS[0]: value}, {}, DAYS, config())  # type: ignore[dict-item]


@pytest.mark.parametrize("minimum", [0, 1, True, 2.5])
def test_invalid_minimum(minimum: int) -> None:
    with pytest.raises(ValueError):
        FxRelationshipConfig(DAYS[0], DAYS[-1], minimum)


def test_invalid_dates_and_grids() -> None:
    with pytest.raises(ValueError):
        FxRelationshipConfig(DAYS[2], DAYS[1])
    with pytest.raises(ValueError):
        FxRelationshipConfig("2026-01-01", DAYS[1])  # type: ignore[arg-type]
    for sessions in (DAYS[::-1], (DAYS[0], DAYS[0])):
        with pytest.raises(ValueError):
            analyze_fx_relationship({}, {}, sessions, config())
    with pytest.raises(ValueError):
        analyze_fx_relationship({DAYS[0] - timedelta(days=1): D(1)}, {}, DAYS, config())
    with pytest.raises(ValueError):
        analyze_fx_relationship({"bad": D(1)}, {}, DAYS, config())  # type: ignore[dict-item]
    with pytest.raises(ValueError):
        analyze_fx_relationship({}, {}, ("bad",), config())  # type: ignore[arg-type]


def test_future_values_ignored_before_validation_and_as_of_split() -> None:
    levels = series("10", "11", "13")
    cfg = config(end=2)
    expected = analyze_fx_relationship(levels, levels, DAYS, cfg)
    contaminated = {**levels, DAYS[3]: D("NaN"), DAYS[4] + timedelta(days=10): D(-1)}
    assert analyze_fx_relationship(contaminated, contaminated, DAYS, cfg) == expected
    assert tuple(p.date for p in expected.pairs) == (DAYS[1], DAYS[2])


def test_full_decimal_context_isolation() -> None:
    levels = series("7", "11", "19", "23", "31")
    rates = series("13", "17", "19", "31", "37")
    expected = analyze_fx_relationship(levels, rates, DAYS, config())
    with localcontext() as ambient:
        ambient.prec = 3
        ambient.rounding = ROUND_DOWN
        ambient.Emin = -4
        ambient.Emax = 4
        ambient.traps[Inexact] = True
        assert analyze_fx_relationship(levels, rates, DAYS, config()) == expected
        assert ambient.prec == 3
        assert not ambient.flags[Inexact]


def test_arithmetic_range_errors_are_value_errors() -> None:
    levels = series("1e-999999", "1e999999", "1")
    with pytest.raises(ValueError, match="supported Decimal range"):
        analyze_fx_relationship(levels, levels, DAYS, config(end=2))
