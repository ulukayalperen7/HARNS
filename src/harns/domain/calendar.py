"""Bounded scheduled sessions, independent of providers and observed price rows."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, time, timedelta
from hashlib import sha256
from zoneinfo import ZoneInfo

from harns.domain.reference import DateRange, calendar_date, code

_WEEKDAYS = frozenset(range(5))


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
class SessionHours:
    """Scheduled local bounds for an evidenced market segment."""

    effective_from: date
    opens: time
    closes: time
    half_day_close: time
    source: CalendarSource

    def __post_init__(self) -> None:
        calendar_date(self.effective_from)
        if any(item.tzinfo is not None for item in (self.opens, self.closes, self.half_day_close)):
            raise ValueError("session hours must be local wall-clock times")
        if not self.opens < self.half_day_close <= self.closes:
            raise ValueError("invalid session time ordering")

    def to_dict(self) -> dict[str, object]:
        return {
            "effective_from": self.effective_from.isoformat(),
            "opens": self.opens.isoformat(),
            "closes": self.closes.isoformat(),
            "half_day_close": self.half_day_close.isoformat(),
            "source": asdict(self.source),
        }


@dataclass(frozen=True)
class TradingSession:
    day: date
    half_day: bool
    opens_at: datetime | None
    closes_at: datetime | None


@dataclass(frozen=True)
class MarketCalendar:
    calendar_id: str
    venue: str
    timezone: str
    coverage: DateRange
    closed_days: frozenset[date]
    half_days: frozenset[date]
    sources: tuple[CalendarSource, ...]
    weekdays: frozenset[int] = _WEEKDAYS
    exceptional_closures: frozenset[date] = frozenset()
    exceptional_sources: tuple[CalendarSource, ...] = ()
    hours: SessionHours | None = None
    predecessor: MarketCalendar | None = field(default=None, compare=False, repr=False)

    def __post_init__(self) -> None:
        code(self.calendar_id, "calendar_id")
        code(self.venue, "venue")
        ZoneInfo(self.timezone)
        if self.coverage.end is None:
            raise ValueError("calendar coverage must be bounded")
        if not all(
            isinstance(days, frozenset)
            for days in (self.closed_days, self.half_days, self.exceptional_closures, self.weekdays)
        ):
            raise ValueError("calendar rules must be immutable")
        if not self.weekdays or any(
            type(day) is not int or not 0 <= day <= 6 for day in self.weekdays
        ):
            raise ValueError("calendar requires valid trading weekdays")
        if bool(self.exceptional_closures) != bool(self.exceptional_sources):
            raise ValueError("exceptional closures require source references")
        if self.hours is not None and not self.coverage.contains(self.hours.effective_from):
            raise ValueError("hours take effect outside coverage")
        for day in self.closed_days | self.half_days | self.exceptional_closures:
            calendar_date(day)
            if not self.coverage.contains(day):
                raise ValueError("calendar exception outside coverage")
        if (self.closed_days | self.exceptional_closures) & self.half_days or any(
            day.weekday() not in self.weekdays for day in self.half_days
        ):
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
            if self._is_session(day):
                result.append(day)
            day += timedelta(days=1)
        return tuple(result)

    def _is_session(self, day: date) -> bool:
        return (
            day.weekday() in self.weekdays
            and day not in self.closed_days
            and day not in self.exceptional_closures
        )

    def session(self, day: date) -> TradingSession | None:
        half_day = self.is_half_day(day)
        if not self._is_session(day):
            return None
        if self.hours is None or day < self.hours.effective_from:
            return TradingSession(day, half_day, None, None)
        zone = ZoneInfo(self.timezone)
        close = self.hours.half_day_close if half_day else self.hours.closes
        return TradingSession(
            day,
            half_day,
            datetime.combine(day, self.hours.opens, zone),
            datetime.combine(day, close, zone),
        )

    def recorded_version(self, reference: object) -> MarketCalendar:
        """Resolve only an installed version whose complete digest matches the record."""
        if reference == {"calendar_id": self.calendar_id, "digest": self.digest}:
            return self
        if self.predecessor is not None:
            return self.predecessor.recorded_version(reference)
        raise ValueError("configuration requires its pinned recipe and calendar")

    def is_half_day(self, day: date) -> bool:
        calendar_date(day)
        if not self.coverage.contains(day):
            raise CalendarCoverageError("date outside calendar coverage")
        return day in self.half_days

    def to_dict(self) -> dict[str, object]:
        document: dict[str, object] = {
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
        if self.weekdays != _WEEKDAYS:
            document.update(weekday_rule="explicit", weekdays=sorted(self.weekdays))
        if self.exceptional_closures:
            document["exceptional_closures"] = [
                day.isoformat() for day in sorted(self.exceptional_closures)
            ]
            document["exceptional_sources"] = [
                asdict(source) for source in self.exceptional_sources
            ]
        if self.hours is not None:
            document["scheduled_session_hours"] = self.hours.to_dict()
        return document

    @property
    def digest(self) -> str:
        payload = json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":")).encode()
        return sha256(payload).hexdigest()
