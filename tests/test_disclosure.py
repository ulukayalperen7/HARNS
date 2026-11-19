"""Authored event-study prices/times; no source financial dataset."""

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta, timezone
from decimal import ROUND_DOWN, Decimal, DefaultContext, Inexact, localcontext
from typing import cast
from zoneinfo import ZoneInfo

import pytest

from harns.analytics.disclosure import (
    DisclosureEvent,
    DisclosureReactionConfig,
    SessionClose,
    analyze_disclosure_reactions,
)


def clock(day: date, hour: int = 16) -> datetime:
    return datetime(day.year, day.month, day.day, hour, tzinfo=UTC)


def grid() -> tuple[SessionClose, ...]:
    start = date(2026, 9, 4)
    return tuple(
        SessionClose(day, clock(day, 15))
        for offset in range(40)
        if (day := start + timedelta(days=offset)).weekday() < 5
    )


def prices() -> dict[str, dict[date, Decimal]]:
    amounts = {"STOCK": (100, 110), "INDEX": (200, 210), "P1": (50, 50), "P2": (80, 88)}
    return {
        symbol: {item.session_date: Decimal(pair[index > 0]) for index, item in enumerate(grid())}
        for symbol, pair in amounts.items()
    }


def event() -> DisclosureEvent:
    at = clock(date(2026, 9, 4))
    return DisclosureEvent(1, "synthetic:filing:1", at, at, True)


def config() -> DisclosureReactionConfig:
    return DisclosureReactionConfig("STOCK", "INDEX", ("P1", "P2"), clock(date(2026, 10, 13)))


def test_hand_calculated_horizon_returns_and_source_identity() -> None:
    result = analyze_disclosure_reactions(prices(), grid(), (event(),), config())
    item = result.events[0]
    assert item.disclosure_id == 1
    assert item.source_ref == "synthetic:filing:1"
    assert item.published_at == item.known_at == clock(date(2026, 9, 4))
    assert item.anchor_session == date(2026, 9, 4)
    assert item.reason is None
    assert [outcome.horizon for outcome in item.outcomes] == [1, 5, 20]
    for outcome in item.outcomes:
        assert outcome.stock_return == Decimal(".10")
        assert outcome.benchmark_return == Decimal(".05")
        assert outcome.peer_median_return == Decimal(".05")
        assert outcome.benchmark_difference == outcome.sector_difference == Decimal(".05")
        assert outcome.reason is None
    assert item.outcomes[0].end_session == date(2026, 9, 7)
    assert item.outcomes[2].end_session == date(2026, 10, 2)


@pytest.mark.parametrize(
    ("day", "hour", "anchor", "endpoint"),
    [
        (date(2026, 9, 7), 12, date(2026, 9, 4), date(2026, 9, 7)),
        (date(2026, 9, 7), 15, date(2026, 9, 7), date(2026, 9, 8)),
        (date(2026, 9, 7), 16, date(2026, 9, 7), date(2026, 9, 8)),
        (date(2026, 9, 6), 12, date(2026, 9, 4), date(2026, 9, 7)),
    ],
)
def test_explicit_intraday_close_after_close_and_holiday_anchors(
    day: date, hour: int, anchor: date, endpoint: date
) -> None:
    at = clock(day, hour)
    release = replace(event(), published_at=at, known_at=at)
    item = analyze_disclosure_reactions(prices(), grid(), (release,), config()).events[0]
    assert item.anchor_session == anchor
    assert item.outcomes[0].end_session == endpoint


def test_known_time_not_publication_time_selects_anchor() -> None:
    release = replace(event(), known_at=clock(date(2026, 9, 8)))
    item = analyze_disclosure_reactions(prices(), grid(), (release,), config()).events[0]
    assert item.anchor_session == date(2026, 9, 8)


@pytest.mark.parametrize("hour,complete", [(14, False), (15, True)])
def test_cutoff_day_close_must_be_complete(hour: int, complete: bool) -> None:
    cfg = replace(config(), as_of=clock(date(2026, 9, 7), hour))
    item = analyze_disclosure_reactions(prices(), grid(), (event(),), cfg).events[0]
    assert (item.outcomes[0].stock_return is not None) == complete
    assert item.outcomes[0].reason == (None if complete else "incomplete_horizon")
    assert all(outcome.reason == "incomplete_horizon" for outcome in item.outcomes[1:])


@pytest.mark.parametrize("symbol", ["STOCK", "INDEX", "P1", "P2"])
def test_missing_intermediate_price_excludes_entire_fixed_comparison(symbol: str) -> None:
    data = prices()
    del data[symbol][date(2026, 9, 8)]
    item = analyze_disclosure_reactions(data, grid(), (event(),), config()).events[0]
    assert item.outcomes[0].stock_return == Decimal(".10")
    for outcome in item.outcomes[1:]:
        assert outcome.reason == "missing_price"
        assert outcome.missing_symbols == (symbol,)
        assert outcome.stock_return is outcome.benchmark_difference is None
        assert outcome.peer_median_return is outcome.sector_difference is None


@pytest.mark.parametrize(
    "updates,reason",
    [
        ({"published_at": None}, "unknown_disclosure_time"),
        ({"known_at": None}, "unknown_disclosure_time"),
        ({"point_in_time_eligible": False}, "ineligible_disclosure"),
        ({"known_at": clock(date(2026, 10, 14))}, "disclosure_after_cutoff"),
        (
            {"published_at": clock(date(2026, 9, 3)), "known_at": clock(date(2026, 9, 3))},
            "missing_anchor_session",
        ),
    ],
)
def test_unsafe_disclosures_have_no_measurements(updates: dict[str, object], reason: str) -> None:
    release = replace(event(), **updates)  # type: ignore[arg-type]
    item = analyze_disclosure_reactions(prices(), grid(), (release,), config()).events[0]
    assert item.reason == reason
    assert item.anchor_session is None
    assert all(
        outcome.stock_return is None and outcome.reason == reason for outcome in item.outcomes
    )


def test_future_prices_and_extra_future_sessions_cannot_change_results() -> None:
    cfg = replace(config(), as_of=clock(date(2026, 9, 10)))
    baseline = analyze_disclosure_reactions(prices(), grid(), (event(),), cfg)
    data = prices()
    for series in data.values():
        for day in series:
            if day > date(2026, 9, 10):
                series[day] = Decimal("NaN")
    assert analyze_disclosure_reactions(data, grid(), (event(),), cfg) == baseline
    limited = tuple(item for item in grid() if item.closed_at <= cfg.as_of)
    assert analyze_disclosure_reactions(data, limited, (event(),), cfg) == baseline


def test_decimal_context_and_equivalent_timezone_cannot_change_results() -> None:
    data = prices()
    data["STOCK"][date(2026, 9, 4)] = Decimal(3)
    baseline = analyze_disclosure_reactions(data, grid(), (event(),), config())
    offset = timezone(timedelta(hours=3))
    at = event().known_at
    assert at is not None
    release = replace(event(), known_at=at.astimezone(offset), published_at=at.astimezone(offset))
    with localcontext() as context:
        context.prec = 3
        context.rounding = "ROUND_UP"
        assert analyze_disclosure_reactions(data, grid(), (release,), config()) == baseline


def test_dst_fold_instants_are_compared_in_utc() -> None:
    zone = ZoneInfo("America/New_York")
    first = datetime(2026, 11, 1, 1, 30, tzinfo=zone, fold=0)
    second = datetime(2026, 11, 1, 1, 30, tzinfo=zone, fold=1)
    release = DisclosureEvent(1, "synthetic:fold", first, second, True)
    assert release.known_at is not None and release.published_at is not None
    assert release.known_at - release.published_at == timedelta(hours=1)
    with pytest.raises(ValueError, match="precede"):
        DisclosureEvent(1, "synthetic:fold", second, first, True)


@pytest.mark.parametrize("value", [Decimal(0), Decimal(-1), Decimal("NaN"), Decimal("Infinity")])
def test_invalid_visible_selected_prices_are_rejected(value: Decimal) -> None:
    data = prices()
    data["P2"][date(2026, 9, 7)] = value
    with pytest.raises(ValueError, match="positive finite"):
        analyze_disclosure_reactions(data, grid(), (event(),), config())


def test_duplicate_disclosures_and_unordered_sessions_are_rejected() -> None:
    with pytest.raises(ValueError, match="duplicate disclosure"):
        analyze_disclosure_reactions(prices(), grid(), (event(), event()), config())
    with pytest.raises(ValueError, match="increasing"):
        analyze_disclosure_reactions(prices(), grid()[::-1], (event(),), config())
    with pytest.raises(ValueError, match="increasing"):
        analyze_disclosure_reactions(prices(), (grid()[0], grid()[0]), (event(),), config())


@pytest.mark.parametrize("peers", [("P1",), ("P1", "P1"), ("P1", "STOCK"), ("P1", "INDEX")])
def test_peer_selection_must_be_explicit_distinct_and_exclude_target_and_index(
    peers: tuple[str, ...],
) -> None:
    with pytest.raises(ValueError, match="peer"):
        replace(config(), peers=peers)


@pytest.mark.parametrize("horizons", [(), (0,), (True,), (5, 1), (1, 1)])
def test_invalid_horizons_are_rejected(horizons: tuple[int, ...]) -> None:
    with pytest.raises(ValueError, match="horizon"):
        replace(config(), horizons=horizons)


def test_naive_times_and_unidentified_sources_are_rejected() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        replace(event(), published_at=datetime(2026, 9, 4))
    with pytest.raises(ValueError, match="timezone-aware"):
        replace(config(), as_of=datetime(2026, 9, 4))
    with pytest.raises(ValueError, match="timezone-aware"):
        SessionClose(date(2026, 9, 4), datetime(2026, 9, 4))
    with pytest.raises(ValueError, match="source"):
        replace(event(), source_ref=" ")


def test_empty_grid_and_no_disclosures_are_explicit() -> None:
    assert analyze_disclosure_reactions(prices(), (), (event(),), config()).events[0].reason == (
        "missing_anchor_session"
    )
    assert analyze_disclosure_reactions(prices(), grid(), (), config()).events == ()


def test_null_price_cannot_pass_as_a_present_numeric_cell() -> None:
    data = prices()
    data["STOCK"][date(2026, 9, 7)] = cast(Decimal, None)
    with pytest.raises(ValueError, match="positive finite"):
        analyze_disclosure_reactions(data, grid(), (event(),), config())


def test_supplied_early_close_controls_anchor_and_cutoff() -> None:
    sessions = tuple(
        replace(item, closed_at=clock(item.session_date, 10))
        if item.session_date == date(2026, 9, 7)
        else item
        for item in grid()
    )
    at = clock(date(2026, 9, 7), 12)
    release = replace(event(), published_at=at, known_at=at)
    item = analyze_disclosure_reactions(prices(), sessions, (release,), config()).events[0]
    assert item.anchor_session == date(2026, 9, 7)
    assert item.outcomes[0].end_session == date(2026, 9, 8)
    cfg = replace(config(), as_of=clock(date(2026, 9, 7), 11))
    earlier = analyze_disclosure_reactions(prices(), sessions, (event(),), cfg).events[0]
    assert earlier.outcomes[0].stock_return == Decimal(".10")


def test_absent_peer_series_does_not_shrink_sector() -> None:
    data = prices()
    del data["P2"]
    item = analyze_disclosure_reactions(data, grid(), (event(),), config()).events[0]
    assert all(outcome.reason == "missing_price" for outcome in item.outcomes)
    assert all(outcome.missing_symbols == ("P2",) for outcome in item.outcomes)


def test_disclosure_eligibility_defaults_to_false() -> None:
    at = clock(date(2026, 9, 4))
    release = DisclosureEvent(1, "synthetic:unverified", at, at)
    item = analyze_disclosure_reactions(prices(), grid(), (release,), config()).events[0]
    assert item.reason == "ineligible_disclosure"


def test_increasing_dates_with_reversed_close_instants_are_rejected() -> None:
    sessions = (grid()[0], replace(grid()[1], closed_at=grid()[0].closed_at))
    with pytest.raises(ValueError, match="increasing"):
        analyze_disclosure_reactions(prices(), sessions, (event(),), config())


def test_mutated_process_decimal_defaults_cannot_change_measurements(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    data = prices()
    data["STOCK"][date(2026, 9, 4)] = Decimal(3)
    baseline = analyze_disclosure_reactions(data, grid(), (event(),), config())
    monkeypatch.setattr(DefaultContext, "rounding", ROUND_DOWN)
    monkeypatch.setattr(DefaultContext, "Emin", -1)
    monkeypatch.setattr(DefaultContext, "Emax", 1)
    monkeypatch.setattr(DefaultContext, "capitals", 0)
    monkeypatch.setattr(DefaultContext, "clamp", 1)
    monkeypatch.setitem(DefaultContext.traps, Inexact, True)
    monkeypatch.setitem(DefaultContext.flags, Inexact, True)
    assert analyze_disclosure_reactions(data, grid(), (event(),), config()) == baseline


@pytest.mark.parametrize(
    "source", [b"synthetic:filing", " synthetic:filing ", "synthetic:\x00filing"]
)
def test_source_references_must_be_serializable_clean_text(source: object) -> None:
    with pytest.raises(ValueError, match="source"):
        replace(event(), source_ref=cast(str, source))


def test_assumed_availability_requires_descriptive_mode_and_preserves_source_unknowns() -> None:
    at = clock(date(2026, 9, 4))
    release = DisclosureEvent(1, "synthetic:assumed", None, None, assumed_available_at=at)
    strict = analyze_disclosure_reactions(prices(), grid(), (release,), config()).events[0]
    assert strict.reason == "unknown_disclosure_time"
    item = analyze_disclosure_reactions(
        prices(), grid(), (release,), config(), descriptive=True
    ).events[0]
    assert item.outcomes[0].stock_return == Decimal(".10")
    assert item.published_at is item.known_at is None
    assert item.point_in_time_eligible is False
    assert item.availability_used_at == at
    assert item.availability_basis == "assumed_reported_time"


def test_descriptive_mode_does_not_invent_missing_assumptions() -> None:
    release = replace(event(), published_at=None, known_at=None, point_in_time_eligible=False)
    item = analyze_disclosure_reactions(
        prices(), grid(), (release,), config(), descriptive=True
    ).events[0]
    assert item.reason == "unknown_disclosure_time"
    assert item.availability_used_at is None


def test_availability_assumption_cannot_precede_known_source_time() -> None:
    with pytest.raises(ValueError, match="assum"):
        replace(event(), assumed_available_at=clock(date(2026, 9, 3)))


def test_verified_availability_takes_priority_over_descriptive_assumption() -> None:
    release = replace(event(), assumed_available_at=clock(date(2026, 9, 8)))
    item = analyze_disclosure_reactions(
        prices(), grid(), (release,), config(), descriptive=True
    ).events[0]
    assert item.anchor_session == date(2026, 9, 4)
    assert item.availability_basis == "verified_known_time"
