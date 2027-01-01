"""Provider-independent daily price contracts; no persistence or vendor SDK types."""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from harns.domain.reference import calendar_date, identifier, instant

BASIS = "provider-split-adjusted-dividend-exclusive-latest-vintage"
UNADJUSTED_BASIS = "unadjusted-traded-ohlc"


@dataclass(frozen=True)
class PriceRequest:
    instrument_id: UUID
    start: date
    end: date  # Exclusive, including at provider boundaries.
    interval: str = "1d"
    basis: str = BASIS

    def __post_init__(self) -> None:
        identifier(self.instrument_id)
        calendar_date(self.start)
        calendar_date(self.end)
        if self.start >= self.end:
            raise ValueError("start must precede exclusive end")


@dataclass(frozen=True)
class PriceBar:
    instrument_id: UUID
    session_date: date
    timestamp: datetime | None
    timezone: str
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal | None
    currency: str
    volume_unit: str
    basis: str
    known_at: datetime | None = None
    dividend: Decimal | None = None
    split: Decimal | None = None
    price_unit: str = "quote-per-share"

    def visible(self, decision_at: datetime, *, adjustment_verified: bool = False) -> bool:
        instant(decision_at)
        if self.timestamp is not None:
            instant(self.timestamp)
        if self.known_at is not None:
            instant(self.known_at)
        return (
            adjustment_verified
            and self.timestamp is not None
            and self.timestamp <= decision_at
            and self.known_at is not None
            and self.timestamp <= self.known_at
            and self.known_at <= decision_at
        )
