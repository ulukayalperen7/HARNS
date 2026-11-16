"""Shared reference-data validation and explicit temporal semantics."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID


class ReferenceError(Exception):
    """A reference-data operation could not be completed safely."""


class ValidationError(ReferenceError, ValueError):
    """Malformed input, rather than an uncertain financial fact."""


class NotFound(ReferenceError):
    """No record exists or is visible at the requested cutoff."""


class Conflict(ReferenceError):
    """Conflicting evidence or a stale update requires explicit resolution."""


class ProtectedUniverse(ReferenceError):
    """The requested operation is unavailable for this universe."""


def text(value: str, field: str) -> None:
    if not isinstance(value, str) or not value or value != value.strip():
        raise ValidationError(f"{field} must be nonempty text without outer whitespace.")
    if any(ord(character) < 32 or ord(character) == 127 for character in value):
        raise ValidationError(f"{field} must not contain control characters.")


def code(value: str, field: str) -> None:
    text(value, field)
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]*", value) is None:
        raise ValidationError(f"{field} must be a canonical code without whitespace.")


def identifier(value: UUID) -> None:
    if not isinstance(value, UUID) or value.int == 0:
        raise ValidationError("Identifiers must be nonzero UUIDs.")


def calendar_date(value: date) -> None:
    if type(value) is not date:
        raise ValidationError("Effective dates must be date values, not datetimes or strings.")


def instant(value: datetime) -> None:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValidationError("Availability and ingestion times must be timezone-aware.")


def visibility_cutoffs(known_by: datetime | None, ingested_by: datetime | None) -> None:
    if known_by is not None:
        instant(known_by)
    if ingested_by is not None:
        instant(ingested_by)
        if known_by is None:
            raise ValidationError("Possession replay also requires a public-knowledge cutoff.")


@dataclass(frozen=True, slots=True)
class DateRange:
    """Half-open effective dates: start is included, end is excluded; None is unbounded."""

    start: date
    end: date | None = None

    def __post_init__(self) -> None:
        calendar_date(self.start)
        if self.end is not None:
            calendar_date(self.end)
            if self.end <= self.start:
                raise ValidationError("An effective interval must end after it starts.")

    def contains(self, on: date) -> bool:
        calendar_date(on)
        return self.start <= on and (self.end is None or on < self.end)

    def overlaps(self, other: DateRange) -> bool:
        return (self.end is None or other.start < self.end) and (
            other.end is None or self.start < other.end
        )


@dataclass(frozen=True, slots=True)
class Provenance:
    source_ref: str
    known_at: datetime
    ingested_at: datetime

    def __post_init__(self) -> None:
        text(self.source_ref, "source_ref")
        instant(self.known_at)
        instant(self.ingested_at)

    def visible(self, known_by: datetime | None, ingested_by: datetime | None) -> bool:
        visibility_cutoffs(known_by, ingested_by)
        return (known_by is None or self.known_at <= known_by) and (
            ingested_by is None or self.ingested_at <= ingested_by
        )

    def follows(self, previous: Provenance) -> None:
        if self.known_at < previous.known_at or self.ingested_at < previous.ingested_at:
            raise Conflict("A replacement must not backdate availability or ingestion history.")

    @property
    def fact_key(self) -> tuple[str, datetime]:
        """A repeated receipt may have a later ingestion time without changing the fact."""
        return self.source_ref, self.known_at
