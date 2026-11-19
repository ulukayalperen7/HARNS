"""Explicit execution inputs for bounded daily strategy evaluation."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from harns.domain.reference import calendar_date


@dataclass(frozen=True)
class DailyBacktestConfig:
    start: date
    as_of: date
    initial_cash: Decimal
    commission_bps: Decimal
    slippage_bps: Decimal
    stop_loss_fraction: Decimal | None

    def __post_init__(self) -> None:
        calendar_date(self.start)
        calendar_date(self.as_of)
        if self.start > self.as_of:
            raise ValueError("start must not follow as_of")
        for value in (self.initial_cash, self.commission_bps, self.slippage_bps):
            if not isinstance(value, Decimal) or not value.is_finite():
                raise ValueError("capital and costs must be finite Decimal values")
        if self.initial_cash <= 0:
            raise ValueError("initial_cash must be positive")
        if not 0 <= self.commission_bps < 10000 or not 0 <= self.slippage_bps < 10000:
            raise ValueError("cost basis points must be in [0, 10000)")
        if self.stop_loss_fraction is not None and (
            not isinstance(self.stop_loss_fraction, Decimal)
            or not self.stop_loss_fraction.is_finite()
            or not 0 < self.stop_loss_fraction < 1
        ):
            raise ValueError("stop_loss_fraction must be a finite Decimal in (0, 1)")


@dataclass(frozen=True)
class CloseSignal:
    enter: bool = False
    exit: bool = False

    def __post_init__(self) -> None:
        if type(self.enter) is not bool or type(self.exit) is not bool:
            raise ValueError("signal actions must be boolean")
        if self.enter and self.exit:
            raise ValueError("same-close entry and exit are contradictory")
