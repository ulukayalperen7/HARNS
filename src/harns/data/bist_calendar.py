"""Reviewed annual equity holiday notices; no claim about exceptional closures."""

import json
from datetime import date
from importlib.resources import files

from harns.domain.calendar import CalendarSource, MarketCalendar
from harns.domain.reference import DateRange


def bist_calendar() -> MarketCalendar:
    document = json.loads(files("harns.data").joinpath("bist_holidays.json").read_text())
    return MarketCalendar(
        document["calendar_id"],
        "XIST",
        "Europe/Istanbul",
        DateRange(date(2024, 1, 1), date(2027, 1, 1)),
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
