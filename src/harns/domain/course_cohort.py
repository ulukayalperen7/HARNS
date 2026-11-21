"""Frozen course study configuration, without historical index eligibility claims."""

import json
from dataclasses import dataclass
from datetime import UTC, date, datetime
from hashlib import sha256
from typing import ClassVar

from harns.domain.reference import ValidationError, calendar_date, instant


@dataclass(frozen=True, slots=True)
class CourseMember:
    symbol: str
    sector_label: str


# Public course metadata transcribed in wiki/domains/market-data/provenance.md, section 8.
_MEMBERS = tuple(
    CourseMember(symbol, label)
    for symbol, label in (
        ("ASELS", "Technology / Defense"),
        ("TUPRS", "Petroleum / Refining"),
        ("BIMAS", "Retail Trade"),
        ("THYAO", "Transportation / Airlines"),
        ("AKBNK", "Banking"),
        ("KCHOL", "Holding / Investment"),
        ("EREGL", "Basic Metals / Steel"),
        ("TCELL", "Telecommunications"),
        ("CCOLA", "Food & Beverage"),
        ("MGROS", "Retail Trade"),
        ("SASA", "Chemicals / Plastics"),
        ("TRALT", "Mining"),
        ("FROTO", "Automotive"),
        ("ENKAI", "Construction"),
        ("PGSUS", "Transportation / Airlines"),
        ("MPARK", "Healthcare"),
        ("EKGYO", "Real Estate Investment Trust"),
        ("GUBRF", "Chemicals / Fertilizer"),
        ("TURSG", "Insurance"),
        ("ENJSA", "Electric Utilities"),
        ("TTKOM", "Telecommunications"),
        ("OYAKC", "Cement"),
        ("AKSEN", "Electric Utilities"),
        ("ISMEN", "Brokerage / Capital Markets"),
        ("ARCLK", "Durables / Machinery"),
        ("ECILC", "Healthcare / Pharmaceuticals"),
        ("MAVI", "Retail / Apparel"),
        ("PETKM", "Petrochemicals"),
        ("TOASO", "Automotive"),
        ("KRDMD", "Basic Metals / Steel"),
    )
)


def declared_course_members() -> tuple[CourseMember, ...]:
    return _MEMBERS


@dataclass(frozen=True, slots=True)
class CourseCohort:
    """A retrospective study selection; freeze time establishes no source availability."""

    start: date
    as_of: date
    frozen_at: datetime

    source_reference: ClassVar[str] = "Engineering Economics Project_2026_CSE-481.pdf §5"
    selection_semantics: ClassVar[str] = "study_cohort_not_historical_BIST100_or_BIST30"
    historical_membership_verified: ClassVar[bool] = False
    historical_classification_verified: ClassVar[bool] = False
    historical_aliases_verified: ClassVar[bool] = False
    point_in_time_eligible: ClassVar[bool] = False

    def __post_init__(self) -> None:
        calendar_date(self.start)
        calendar_date(self.as_of)
        if self.start > self.as_of:
            raise ValidationError("start must not follow as_of")
        instant(self.frozen_at)
        object.__setattr__(self, "frozen_at", self.frozen_at.astimezone(UTC))

    @property
    def members(self) -> tuple[CourseMember, ...]:
        return declared_course_members()

    @property
    def symbols(self) -> tuple[str, ...]:
        return tuple(member.symbol for member in self.members)

    def sector_label(self, symbol: str) -> str:
        for member in self.members:
            if member.symbol == symbol:
                return member.sector_label
        raise ValidationError("symbol must exactly match a course cohort ticker")

    def peer_codes(self, symbol: str) -> tuple[str, ...]:
        label = self.sector_label(symbol)
        return tuple(
            member.symbol
            for member in self.members
            if member.sector_label == label and member.symbol != symbol
        )

    def to_dict(self) -> dict[str, object]:
        """Return a detached, JSON-compatible manifest of the selection and its limits."""
        return {
            "schema_version": 1,
            "source_reference": self.source_reference,
            "selection_semantics": self.selection_semantics,
            "start": self.start.isoformat(),
            "as_of": self.as_of.isoformat(),
            "frozen_at": self.frozen_at.isoformat(),
            "historical_membership_verified": self.historical_membership_verified,
            "historical_classification_verified": self.historical_classification_verified,
            "historical_aliases_verified": self.historical_aliases_verified,
            "point_in_time_eligible": self.point_in_time_eligible,
            "members": [
                {"symbol": member.symbol, "sector_label": member.sector_label}
                for member in self.members
            ],
        }

    @property
    def digest(self) -> str:
        """SHA-256 of sorted compact JSON with ASCII escapes, encoded as UTF-8."""
        canonical = json.dumps(
            self.to_dict(), sort_keys=True, separators=(",", ":"), allow_nan=False
        )
        return sha256(canonical.encode("utf-8")).hexdigest()


def course_cohort(start: date, as_of: date, frozen_at: datetime) -> CourseCohort:
    return CourseCohort(start, as_of, frozen_at)
