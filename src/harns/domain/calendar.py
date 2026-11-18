"""Bounded scheduled sessions, independent of providers and observed price rows."""

import json
import re
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from hashlib import sha256
from zoneinfo import ZoneInfo

from harns.domain.reference import DateRange, calendar_date, code


class CalendarCoverageError(ValueError):
    """The selected reference does not cover the requested interval."""


@dataclass(frozen=True)
class CalendarSource:
    year: int
    url: str
    digest: str

    def __post_init__(self) -> None:
        if re.fullmatch(r"[0-9a-f]{64}", self.digest) is None:
            raise ValueError("calendar source requires a SHA-256 digest")


@dataclass(frozen=True)
class MarketCalendar:
    calendar_id: str
    venue: str
    timezone: str
    coverage: DateRange
    closed_days: frozenset[date]
    half_days: frozenset[date]
    sources: tuple[CalendarSource, ...]

    def __post_init__(self) -> None:
        code(self.calendar_id, "calendar_id")
        code(self.venue, "venue")
        ZoneInfo(self.timezone)
        if self.coverage.end is None:
            raise ValueError("calendar coverage must be bounded")
        if not isinstance(self.closed_days, frozenset) or not isinstance(self.half_days, frozenset):
            raise ValueError("calendar dates must be immutable")
        for day in self.closed_days | self.half_days:
            calendar_date(day)
            if not self.coverage.contains(day):
                raise ValueError("calendar exception outside coverage")
        if self.closed_days & self.half_days or any(day.weekday() >= 5 for day in self.half_days):
            raise ValueError("half-days must be open weekdays")
        if not isinstance(self.sources, tuple) or not self.sources:
            raise ValueError("calendar requires immutable source references")

    def sessions(self, start: date, end: date) -> tuple[date, ...]:
        calendar_date(start)
        calendar_date(end)
        if start >= end:
            raise ValueError("start must precede exclusive end")
        assert self.coverage.end is not None
        if start < self.coverage.start or end > self.coverage.end:
            raise CalendarCoverageError("requested dates outside calendar coverage")
        result = []
        day = start
        while day < end:
            if day.weekday() < 5 and day not in self.closed_days:
                result.append(day)
            day += timedelta(days=1)
        return tuple(result)

    def is_half_day(self, day: date) -> bool:
        calendar_date(day)
        if not self.coverage.contains(day):
            raise CalendarCoverageError("date outside calendar coverage")
        return day in self.half_days

    def to_dict(self) -> dict[str, object]:
        return {
            "calendar_id": self.calendar_id,
            "venue": self.venue,
            "timezone": self.timezone,
            "start": self.coverage.start.isoformat(),
            "end_exclusive": str(self.coverage.end),
            "closed_days": [day.isoformat() for day in sorted(self.closed_days)],
            "half_days": [day.isoformat() for day in sorted(self.half_days)],
            "sources": [asdict(source) for source in self.sources],
            "scope": "scheduled_sessions_only",
            "weekday_rule": "Monday-Friday",
            "exceptional_closures_verified": False,
            "session_close_times_verified": False,
        }

    @property
    def digest(self) -> str:
        payload = json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":")).encode()
        return sha256(payload).hexdigest()
