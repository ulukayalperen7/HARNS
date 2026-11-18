"""Official scheduled dates are independent of price-provider row availability."""

from dataclasses import replace
from datetime import date

import pytest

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
        for day in calendar.sessions(date(2024, 1, 1), date(2027, 1, 1))
        if calendar.is_half_day(day)
    ) == (
        date(2024, 4, 9),
        date(2024, 10, 28),
        date(2025, 6, 5),
        date(2025, 10, 28),
        date(2026, 3, 19),
        date(2026, 5, 26),
        date(2026, 10, 28),
    )


@pytest.mark.parametrize(
    "start,end",
    [
        (date(2023, 12, 31), date(2024, 1, 3)),
        (date(2026, 12, 31), date(2027, 1, 2)),
    ],
)
def test_unsupported_years_never_fall_back_to_weekdays(start: date, end: date) -> None:
    with pytest.raises(CalendarCoverageError):
        bist_calendar().sessions(start, end)


def test_calendar_identity_pins_rules_and_source_hashes() -> None:
    calendar = bist_calendar()
    assert len(calendar.digest) == 64
    assert len(calendar.sources) == 3
    assert all(len(source.digest) == 64 for source in calendar.sources)
    assert replace(calendar, half_days=frozenset()).digest != calendar.digest
    assert calendar.to_dict()["scope"] == "scheduled_sessions_only"


def test_conflicting_or_weekend_half_day_rules_are_rejected() -> None:
    calendar = bist_calendar()
    with pytest.raises(ValueError):
        replace(calendar, half_days=frozenset({date(2024, 1, 1)}))
    with pytest.raises(ValueError):
        replace(calendar, half_days=frozenset({date(2024, 6, 15)}))
