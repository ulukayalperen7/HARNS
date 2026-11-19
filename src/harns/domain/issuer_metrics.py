"""Declared source measurements; transcription and definitions are not certified."""

import re
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from harns.domain.reference import calendar_date, code, text


@dataclass(frozen=True)
class MeasureContext:
    issuer_ref: str
    scope: str
    currency: str
    period_start: date | None
    period_end: date
    period_basis: str
    accounting_basis: str | None = None
    measurement_basis: str | None = None
    price_level_date: date | None = None

    def __post_init__(self) -> None:
        text(self.issuer_ref, "issuer_ref")
        text(self.scope, "scope")
        code(self.currency, "currency")
        calendar_date(self.period_end)
        if self.period_start is not None:
            calendar_date(self.period_start)
        if self.accounting_basis is not None:
            text(self.accounting_basis, "accounting_basis")
        if self.measurement_basis not in {None, "nominal", "inflation_adjusted"}:
            raise ValueError("unsupported measurement basis")
        if self.price_level_date is not None:
            calendar_date(self.price_level_date)
        if self.measurement_basis == "nominal" and self.price_level_date is not None:
            raise ValueError("nominal measurements cannot declare an inflation price-level date")
        start, end = self.period_start, self.period_end
        valid = self.period_basis == "instant" and start is None
        if start is not None:
            quarter_end = (end.month, end.day) in {(3, 31), (6, 30), (9, 30), (12, 31)}
            if self.period_basis == "trailing_twelve_months":
                valid = quarter_end and start == date(end.year - 1, end.month, end.day) + timedelta(
                    days=1
                )
            elif start.year == end.year:
                window = (start.month, start.day, end.month, end.day)
                if self.period_basis == "quarter":
                    valid = window in {(1, 1, 3, 31), (4, 1, 6, 30), (7, 1, 9, 30), (10, 1, 12, 31)}
                elif self.period_basis == "year_to_date":
                    valid = window in {(1, 1, 3, 31), (1, 1, 6, 30), (1, 1, 9, 30)}
                elif self.period_basis == "annual":
                    valid = window == (1, 1, 12, 31)
        if not valid:
            raise ValueError("unsupported declared period")


@dataclass(frozen=True)
class ReportedMeasure:
    name: str
    value: Decimal
    unit: str
    source_ref: str
    page: int
    context: MeasureContext
    definition_ref: str | None = None

    def __post_init__(self) -> None:
        names = {"revenue", "issuer_ebitda", "net_debt", "reported_net_debt_to_ebitda"}
        if self.name not in names:
            raise ValueError("unsupported issuer measure")
        if not isinstance(self.value, Decimal) or not self.value.is_finite():
            raise ValueError("reported values must be finite Decimals")
        if (
            not isinstance(self.source_ref, str)
            or re.fullmatch(r"[0-9a-f]{64}", self.source_ref) is None
        ):
            raise ValueError("source_ref must be an artifact SHA-256 digest")
        if type(self.page) is not int or self.page < 1:
            raise ValueError("source page must be a positive integer")
        if (
            self.definition_ref is not None
            and re.fullmatch(self.source_ref + r"#page=[1-9][0-9]*", self.definition_ref) is None
        ):
            raise ValueError("definition reference must identify a page in the pinned source")
        stock = self.name in {"net_debt", "reported_net_debt_to_ebitda"}
        if stock != (self.context.period_basis == "instant"):
            raise ValueError("measure and period basis are incompatible")
        unit = "multiple" if self.name == "reported_net_debt_to_ebitda" else self.context.currency
        if self.unit != unit:
            raise ValueError("measure unit must match its monetary or ratio context")
