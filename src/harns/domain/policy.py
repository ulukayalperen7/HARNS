"""Effective annual-percent policy levels, separate from announcement events."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

from harns.domain.reference import calendar_date


class PolicySeries(StrEnum):
    CBRT_ONE_WEEK_REPO = "cbrt_one_week_repo"
    FED_TARGET_RANGE = "fed_target_range"


@dataclass(frozen=True)
class PolicyRate:
    series: PolicySeries
    effective_date: date
    lower_percent: Decimal
    upper_percent: Decimal
    increase_basis_points: Decimal | None = None
    decrease_basis_points: Decimal | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.series, PolicySeries):
            raise ValueError("unsupported policy series")
        calendar_date(self.effective_date)
        for value in (self.lower_percent, self.upper_percent):
            if not isinstance(value, Decimal) or not value.is_finite():
                raise ValueError("policy bounds require finite Decimals in annual percent")
        if self.lower_percent > self.upper_percent:
            raise ValueError("policy target bounds must be ordered")
        for change in (self.increase_basis_points, self.decrease_basis_points):
            if change is not None and (
                not isinstance(change, Decimal) or not change.is_finite() or change < 0
            ):
                raise ValueError("source changes require nonnegative finite basis points")
        if self.increase_basis_points and self.decrease_basis_points:
            raise ValueError("source cannot increase and decrease simultaneously")
        if self.series is PolicySeries.CBRT_ONE_WEEK_REPO and (
            self.lower_percent != self.upper_percent
            or self.increase_basis_points is not None
            or self.decrease_basis_points is not None
        ):
            raise ValueError("repo series requires a point level without source change cells")


@dataclass(frozen=True)
class PolicyHistory:
    series: PolicySeries
    rates: tuple[PolicyRate, ...]
    ignored_years: tuple[int, ...] = ()

    def __post_init__(self) -> None:
        if (
            not isinstance(self.series, PolicySeries)
            or type(self.rates) is not tuple
            or not self.rates
        ):
            raise ValueError("policy history requires a series and nonempty tuple")
        if any(not isinstance(r, PolicyRate) or r.series is not self.series for r in self.rates):
            raise ValueError("policy history series mismatch")
        dates = tuple(r.effective_date for r in self.rates)
        if dates != tuple(sorted(set(dates))):
            raise ValueError("policy history dates must be unique and ascending")
        if (
            type(self.ignored_years) is not tuple
            or any(type(y) is not int or not 1 <= y <= 9999 for y in self.ignored_years)
            or self.ignored_years != tuple(sorted(set(self.ignored_years)))
        ):
            raise ValueError("ignored years must be unique ascending calendar years")
