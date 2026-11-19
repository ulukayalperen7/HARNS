"""Source-defined indicative FX quotes, separate from executable market prices."""

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from harns.domain.reference import calendar_date


@dataclass(frozen=True)
class FxQuote:
    currency: str
    unit: int
    forex_buying: Decimal
    forex_selling: Decimal

    def __post_init__(self) -> None:
        if self.currency not in {"USD", "EUR"}:
            raise ValueError("unsupported FX currency")
        if type(self.unit) is not int or self.unit < 1:
            raise ValueError("FX unit must be a positive integer")
        for value in (self.forex_buying, self.forex_selling):
            if not isinstance(value, Decimal) or not value.is_finite() or value <= 0:
                raise ValueError("FX rates must be positive finite Decimals")
        if self.forex_buying > self.forex_selling:
            raise ValueError("FX buying must not exceed selling")


@dataclass(frozen=True)
class CbrtFxDataset:
    observation_date: date
    bulletin: str
    quotes: tuple[FxQuote, ...]

    def __post_init__(self) -> None:
        calendar_date(self.observation_date)
        if (
            not isinstance(self.bulletin, str)
            or re.fullmatch(r"[0-9]{4}/[0-9]{1,6}", self.bulletin) is None
        ):
            raise ValueError("invalid CBRT bulletin number")
        if type(self.quotes) is not tuple or tuple(q.currency for q in self.quotes) != (
            "USD",
            "EUR",
        ):
            raise ValueError("CBRT dataset requires one USD and one EUR quote")
