"""Versioned references to reviewed Borsa İstanbul equity-market publications."""

import json
from dataclasses import replace
from datetime import date, time
from functools import lru_cache
from importlib.resources import files

from harns.domain.calendar import CalendarSource, MarketCalendar, SessionHours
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


@lru_cache(maxsize=1)
def bist_calendar() -> MarketCalendar:
    legacy = _schedule("bist_holidays.json")
    supplement = json.loads(
        files("harns.data").joinpath("bist_holidays_2023_2027.json").read_text()
    )
    sources = legacy.sources + tuple(
        CalendarSource(year["year"], year["source_url"], year["source_sha256"])
        for year in supplement["years"]
    )
    years = sorted(source.year for source in sources)
    if years != list(range(years[0], years[-1] + 1)):
        raise ValueError("scheduled calendar years must be contiguous and unique")
    hours = supplement["scheduled_session_hours"]
    return replace(
        legacy,
        calendar_id=supplement["calendar_id"],
        coverage=DateRange(date(years[0], 1, 1), date(years[-1] + 1, 1, 1)),
        closed_days=legacy.closed_days
        | frozenset(
            date.fromisoformat(day) for year in supplement["years"] for day in year["closed_days"]
        ),
        half_days=legacy.half_days
        | frozenset(
            date.fromisoformat(day) for year in supplement["years"] for day in year["half_days"]
        ),
        sources=tuple(sorted(sources, key=lambda source: source.year)),
        exceptional_closures=frozenset(map(date.fromisoformat, supplement["exceptional_closures"])),
        exceptional_sources=(CalendarSource(**supplement["exceptional_source"]),),
        hours=SessionHours(
            date.fromisoformat(hours["effective_from"]),
            time.fromisoformat(hours["opens"]),
            time.fromisoformat(hours["closes"]),
            time.fromisoformat(hours["half_day_close"]),
            CalendarSource(**hours["source"]),
        ),
        predecessor=legacy,
    )


def bist_archived_calendar() -> MarketCalendar:
    """Separate reviewed schedule for market-window research on retained 2022 prices."""
    return _schedule("bist_holidays_2022.json")
