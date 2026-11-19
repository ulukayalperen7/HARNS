"""Reported CPI changes; first-day dates identify months, never release dates."""

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from harns.domain.reference import calendar_date

_LABEL = re.compile(r"Consumer Price Index \(([0-9]{4})=100\) \(TURKSTAT\)")


@dataclass(frozen=True)
class InflationObservation:
    observation_month: date
    year_to_year_percent: Decimal
    month_to_month_percent: Decimal

    def __post_init__(self) -> None:
        calendar_date(self.observation_month)
        if self.observation_month.day != 1:
            raise ValueError("observation month requires the first-day month convention")
        for value in (self.year_to_year_percent, self.month_to_month_percent):
            if not isinstance(value, Decimal) or not value.is_finite():
                raise ValueError("CPI changes require finite Decimal percentages")


@dataclass(frozen=True)
class InflationHistory:
    observations: tuple[InflationObservation, ...]
    heading_label: str
    table_summary_label: str

    def __post_init__(self) -> None:
        if (
            type(self.observations) is not tuple
            or not self.observations
            or any(not isinstance(item, InflationObservation) for item in self.observations)
        ):
            raise ValueError("CPI history requires a nonempty observation tuple")
        months = tuple(item.observation_month for item in self.observations)
        if months != tuple(sorted(set(months))):
            raise ValueError("CPI observation months must be unique and ascending")
        for label in (self.heading_label, self.table_summary_label):
            if not isinstance(label, str) or _LABEL.fullmatch(label) is None:
                raise ValueError("CPI labels must declare the series, base and origin")

    @property
    def base_label_mismatch(self) -> bool:
        return self.heading_label != self.table_summary_label
