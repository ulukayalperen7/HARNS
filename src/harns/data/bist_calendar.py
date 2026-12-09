"""Reviewed annual equity holiday notices; no claim about exceptional closures."""

import json
from datetime import date
from importlib.resources import files

from harns.domain.calendar import CalendarSource, MarketCalendar
from harns.domain.reference import DateRange


def _schedule(resource: str) -> MarketCalendar:
    document = json.loads(files("harns.data").joinpath(resource).read_text())
    years = [entry["year"] for entry in document["years"]]
    first, last = min(years), max(years)
    if sorted(years) != list(range(first, last + 1)):
        raise ValueError("scheduled calendar years must be contiguous and unique")
    return MarketCalendar(
        document["calendar_id"],
        "XIST",
        "Europe/Istanbul",
        DateRange(date(first, 1, 1), date(last + 1, 1, 1)),
        frozenset(
            date.fromisoformat(day) for year in document["years"] for day in year["closed_days"]
        ),
        frozenset(
            date.fromisoformat(day) for year in document["years"] for day in year["half_days"]
        ),
        tuple(
            CalendarSource(year["year"], year["source_url"], year["source_sha256"])
            for year in document["years"]
        ),
    )


def bist_calendar() -> MarketCalendar:
    return _schedule("bist_holidays.json")


def bist_archived_calendar() -> MarketCalendar:
    """Separate reviewed schedule for market-window research on retained 2022 prices."""
    return _schedule("bist_holidays_2022.json")
