"""Official scheduled dates are independent of price-provider row availability."""

from dataclasses import replace
from datetime import date, timedelta

import pytest

from harns.application.price_research import parse_retained_calendar
from harns.data.bist_calendar import bist_calendar
from harns.domain.calendar import CalendarCoverageError


def test_half_day_is_a_session_even_when_settlement_is_closed() -> None:
    calendar = bist_calendar()
    assert calendar.sessions(date(2024, 4, 8), date(2024, 4, 16)) == (
        date(2024, 4, 8),
        date(2024, 4, 9),
        date(2024, 4, 15),
    )
    assert calendar.is_half_day(date(2024, 4, 9))
    assert not calendar.is_half_day(date(2024, 4, 8))


@pytest.mark.parametrize(
    "start,end,expected",
    [
        (date(2025, 3, 28), date(2025, 4, 3), (date(2025, 3, 28), date(2025, 4, 2))),
        (date(2025, 6, 5), date(2025, 6, 11), (date(2025, 6, 5), date(2025, 6, 10))),
        (date(2026, 3, 19), date(2026, 3, 24), (date(2026, 3, 19), date(2026, 3, 23))),
        (date(2026, 5, 26), date(2026, 6, 2), (date(2026, 5, 26), date(2026, 6, 1))),
        (date(2024, 12, 25), date(2024, 12, 26), (date(2024, 12, 25),)),
        (date(2025, 12, 25), date(2025, 12, 26), (date(2025, 12, 25),)),
        (date(2025, 12, 31), date(2026, 1, 3), (date(2025, 12, 31), date(2026, 1, 2))),
    ],
)
def test_scheduled_dates_match_annual_notices(
    start: date, end: date, expected: tuple[date, ...]
) -> None:
    assert bist_calendar().sessions(start, end) == expected


def test_half_days_across_all_supported_years() -> None:
    calendar = bist_calendar()
    assert tuple(
        day
        for day in calendar.sessions(date(2023, 1, 1), date(2028, 1, 1))
        if calendar.is_half_day(day)
    ) == (
        date(2023, 4, 20),
        date(2023, 6, 27),
        date(2024, 4, 9),
        date(2024, 10, 28),
        date(2025, 6, 5),
        date(2025, 10, 28),
        date(2026, 3, 19),
        date(2026, 5, 26),
        date(2026, 10, 28),
        date(2027, 3, 8),
        date(2027, 10, 28),
    )


@pytest.mark.parametrize(
    "start,end",
    [
        (date(2022, 12, 31), date(2023, 1, 3)),
        (date(2027, 12, 31), date(2028, 1, 2)),
    ],
)
def test_unsupported_years_never_fall_back_to_weekdays(start: date, end: date) -> None:
    with pytest.raises(CalendarCoverageError):
        bist_calendar().sessions(start, end)


def test_calendar_identity_pins_rules_and_source_hashes() -> None:
    calendar = bist_calendar()
    assert len(calendar.digest) == 64
    assert len(calendar.sources) == 5
    assert all(len(source.digest) == 64 for source in calendar.sources)
    assert replace(calendar, half_days=frozenset()).digest != calendar.digest
    assert calendar.to_dict()["scope"] == "scheduled_sessions_only"


def test_verified_exceptions_and_2027_exchange_hours() -> None:
    calendar = bist_calendar()
    assert calendar.sessions(date(2023, 2, 7), date(2023, 2, 16)) == (
        date(2023, 2, 7),
        date(2023, 2, 15),
    )
    assert calendar.sessions(date(2027, 3, 8), date(2027, 3, 13)) == (
        date(2027, 3, 8),
        date(2027, 3, 12),
    )
    assert not calendar.sessions(date(2027, 5, 17), date(2027, 5, 20))
    half = calendar.session(date(2027, 10, 28))
    full = calendar.session(date(2027, 10, 27))
    assert half and half.half_day and half.opens_at and half.closes_at
    assert half.opens_at.isoformat() == "2027-10-28T09:40:00+03:00"
    assert half.closes_at.isoformat() == "2027-10-28T12:40:00+03:00"
    assert full and full.closes_at and full.closes_at.isoformat() == "2027-10-27T18:10:00+03:00"
    assert calendar.session(date(2027, 10, 29)) is None
    previous = calendar.session(date(2026, 12, 28))
    assert previous is not None and previous.closes_at is None


def test_retained_calendar_formats_and_edition_resolution() -> None:
    current = bist_calendar()
    legacy = current.predecessor
    assert legacy is not None
    for edition in (legacy, current):
        assert parse_retained_calendar(edition.to_dict(), edition.digest) == edition
        reference = {"calendar_id": edition.calendar_id, "digest": edition.digest}
        assert current.recorded_version(reference) == edition
    with pytest.raises(ValueError, match="pinned"):
        current.recorded_version({"calendar_id": legacy.calendar_id, "digest": current.digest})

    other_week = replace(current, weekdays=frozenset({0, 1, 2, 3, 4, 6}))
    assert other_week.sessions(date(2027, 2, 6), date(2027, 2, 6) + timedelta(days=2)) == (
        date(2027, 2, 7),
    )


def test_conflicting_or_weekend_half_day_rules_are_rejected() -> None:
    calendar = bist_calendar()
    with pytest.raises(ValueError):
        replace(calendar, half_days=frozenset({date(2024, 1, 1)}))
    with pytest.raises(ValueError):
        replace(calendar, half_days=frozenset({date(2024, 6, 15)}))
