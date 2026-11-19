"""Authored index observations; no provider prices or source captures."""

from dataclasses import FrozenInstanceError, replace
from datetime import date, datetime, timedelta
from decimal import ROUND_DOWN, Decimal, DefaultContext, Inexact, localcontext
from uuid import UUID

import pytest

from harns.analytics.index_benchmark import IndexBenchmarkConfig, analyze_index_benchmark
from harns.domain.prices import BASIS, PriceBar


def fixture() -> tuple[tuple[date, ...], dict[date, PriceBar], IndexBenchmarkConfig]:
    days = (date(2026, 1, 5), date(2026, 1, 6), date(2026, 1, 7))
    bars = {
        day: PriceBar(
            UUID(int=1),
            day,
            None,
            "Europe/Istanbul",
            Decimal(100),
            Decimal(max(100, close)),
            Decimal(min(100, close)),
            Decimal(close),
            None,
            "TRY",
            "provider-index-activity",
            BASIS,
            price_unit="index-points",
        )
        for day, close in zip(days, (120, 90, 110), strict=True)
    }
    return days, bars, IndexBenchmarkConfig(days[0], days[-1])


def test_endpoint_and_complete_close_path_with_initial_wealth_drawdown() -> None:
    days, bars, config = fixture()
    report = analyze_index_benchmark(bars, days, config)
    assert report.endpoint_return == Decimal("0.1")
    assert report.max_drawdown == Decimal("0.25")
    assert report.path is not None
    assert [(point.session_date, point.close, point.wealth) for point in report.path] == [
        (days[0], Decimal(120), Decimal("1.2")),
        (days[1], Decimal(90), Decimal("0.9")),
        (days[2], Decimal(110), Decimal("1.1")),
    ]
    assert report.missing_sessions == ()
    assert report.endpoint_reason is report.path_reason is None
    assert (report.instrument_id, report.currency, report.basis, report.timezone) == (
        UUID(int=1),
        "TRY",
        BASIS,
        "Europe/Istanbul",
    )
    with pytest.raises(FrozenInstanceError):
        report.endpoint_return = Decimal(9)  # type: ignore[misc]
    with pytest.raises(FrozenInstanceError):
        report.path[0].wealth = Decimal(9)  # type: ignore[misc]


def test_one_session_drawdown_includes_first_open_anchor() -> None:
    days, bars, config = fixture()
    report = analyze_index_benchmark(
        {days[1]: bars[days[1]]}, days, replace(config, start=days[1], as_of=days[1])
    )
    assert report.endpoint_return == Decimal("-0.1")
    assert report.max_drawdown == Decimal("0.1")


def test_missing_middle_retains_endpoint_return_but_withholds_path() -> None:
    days, bars, config = fixture()
    del bars[days[1]]
    report = analyze_index_benchmark(bars, days, config)
    assert report.endpoint_return == Decimal("0.1")
    assert report.endpoint_reason is None
    assert report.missing_sessions == (days[1],)
    assert report.path is None and report.max_drawdown is None
    assert report.path_reason == "missing_sessions"


@pytest.mark.parametrize("missing", [0, 2])
def test_missing_scheduled_endpoint_does_not_select_nearest_bar(missing: int) -> None:
    days, bars, config = fixture()
    del bars[days[missing]]
    report = analyze_index_benchmark(bars, days, config)
    assert report.endpoint_return is None
    assert report.endpoint_reason == "missing_endpoints"
    assert report.missing_sessions == (days[missing],)
    assert report.path is None and report.max_drawdown is None


def test_no_scheduled_sessions_is_explicitly_unavailable() -> None:
    report = analyze_index_benchmark(
        {}, (), IndexBenchmarkConfig(date(2026, 1, 1), date(2026, 1, 2))
    )
    assert report.endpoint_return is None and report.path is None and report.max_drawdown is None
    assert report.endpoint_reason == report.path_reason == "no_scheduled_sessions"
    assert report.missing_sessions == ()
    assert report.instrument_id is None


def test_future_bar_contents_are_ignored_before_validation() -> None:
    days, bars, config = fixture()
    baseline = analyze_index_benchmark(bars, days, config)
    bars[days[-1] + timedelta(days=1)] = object()  # type: ignore[assignment]
    assert analyze_index_benchmark(bars, days, config) == baseline


@pytest.mark.parametrize("grid", ["reverse", "duplicate", "list", "datetime"])
def test_independent_grid_must_be_a_strictly_ordered_tuple(grid: str) -> None:
    days, bars, config = fixture()
    invalid = {
        "reverse": days[::-1],
        "duplicate": days + (days[-1],),
        "list": list(days),
        "datetime": (datetime(2026, 1, 5),),
    }[grid]
    with pytest.raises(ValueError):
        analyze_index_benchmark(bars, invalid, config)  # type: ignore[arg-type]


def test_nonfuture_observations_must_belong_to_grid_and_match_date() -> None:
    days, bars, config = fixture()
    bars[days[0] - timedelta(days=1)] = bars[days[0]]
    with pytest.raises(ValueError, match="scheduled session"):
        analyze_index_benchmark(bars, days, config)
    del bars[days[0] - timedelta(days=1)]
    bars[days[1]] = replace(bars[days[1]], session_date=days[0])
    with pytest.raises(ValueError, match="scheduled session"):
        analyze_index_benchmark(bars, days, config)


@pytest.mark.parametrize(
    "change",
    [
        {"price_unit": "quote-per-share"},
        {"volume_unit": "shares"},
        {"currency": "USD"},
        {"instrument_id": UUID(int=2)},
        {"basis": "total-return"},
        {"timezone": "UTC"},
        {"open": Decimal(0)},
        {"close": Decimal("NaN")},
        {"high": Decimal("Infinity")},
        {"low": Decimal(-1)},
        {"high": Decimal(99)},
        {"low": Decimal(101)},
        {"open": 100},
    ],
)
def test_invalid_index_observations_are_rejected(change: dict[str, object]) -> None:
    days, bars, config = fixture()
    bars[days[1]] = replace(bars[days[1]], **change)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        analyze_index_benchmark(bars, days, config)


@pytest.mark.parametrize(
    "start,as_of",
    [
        (date(2026, 1, 2), date(2026, 1, 1)),
        (datetime(2026, 1, 1), date(2026, 1, 2)),
    ],
)
def test_invalid_config_window_is_rejected(start: date, as_of: date) -> None:
    with pytest.raises(ValueError):
        IndexBenchmarkConfig(start, as_of)


def test_full_decimal_context_is_independent_of_ambient_and_defaults() -> None:
    days, bars, config = fixture()
    bars[days[0]] = replace(bars[days[0]], open=Decimal(3), low=Decimal(3))
    saved = DefaultContext.copy()
    try:
        DefaultContext.prec, DefaultContext.rounding = 2, ROUND_DOWN
        DefaultContext.Emax, DefaultContext.Emin, DefaultContext.clamp = 1, -1, 1
        DefaultContext.traps[Inexact] = True
        with localcontext() as context:
            context.prec, context.rounding = 2, ROUND_DOWN
            context.Emax, context.Emin, context.clamp = 1, -1, 1
            context.traps[Inexact] = True
            report = analyze_index_benchmark(bars, days, config)
        assert report.endpoint_return == Decimal("35.66666666666666666666666667")
        assert report.max_drawdown == Decimal("0.25")
    finally:
        DefaultContext.prec, DefaultContext.rounding = saved.prec, saved.rounding
        DefaultContext.Emax, DefaultContext.Emin = saved.Emax, saved.Emin
        DefaultContext.clamp, DefaultContext.traps = saved.clamp, saved.traps


@pytest.mark.parametrize(
    "opening,closing",
    [
        ("1e-999999", "1e999999"),
        ("1e999999", "1e-999999"),
    ],
)
def test_decimal_range_failures_are_controlled(opening: str, closing: str) -> None:
    days, bars, config = fixture()
    bar = replace(
        bars[days[0]],
        open=Decimal(opening),
        close=Decimal(closing),
        high=Decimal(max(Decimal(opening), Decimal(closing))),
        low=Decimal(min(Decimal(opening), Decimal(closing))),
    )
    with pytest.raises(ValueError, match="arithmetic range"):
        analyze_index_benchmark({days[0]: bar}, (days[0],), replace(config, as_of=days[0]))
