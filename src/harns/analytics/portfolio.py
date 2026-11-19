"""Equal initial-capital isolated sleeves, without transfers or rebalancing."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import UUID

from harns.analytics.arithmetic import financial_arithmetic
from harns.analytics.performance import PerformanceInput
from harns.domain.reference import calendar_date, identifier


@dataclass(frozen=True)
class PortfolioSleeve:
    instrument_id: UUID
    currency: str
    sessions: tuple[date, ...]
    ledger: PerformanceInput

    def __post_init__(self) -> None:
        identifier(self.instrument_id)
        if not isinstance(self.currency, str) or not self.currency.strip():
            raise ValueError("sleeve currency required")
        if not isinstance(self.sessions, tuple) or not 1 <= len(self.sessions) <= 10000:
            raise ValueError("one to10000 sleeve sessions required")
        for day in self.sessions:
            calendar_date(day)
        if tuple(sorted(set(self.sessions))) != self.sessions:
            raise ValueError("sorted unique sleeve sessions required")
        if not isinstance(self.ledger, PerformanceInput) or len(self.sessions) != len(
            self.ledger.equity
        ):
            raise ValueError("sleeve sessions and equity must align")


def combine_sleeves(sleeves: tuple[PortfolioSleeve, ...]) -> PerformanceInput:
    if (
        not isinstance(sleeves, tuple)
        or not 1 <= len(sleeves) <= 30
        or any(not isinstance(sleeve, PortfolioSleeve) for sleeve in sleeves)
    ):
        raise ValueError("one to30 immutable sleeves required")
    first = sleeves[0]
    if len({sleeve.instrument_id for sleeve in sleeves}) != len(sleeves):
        raise ValueError("distinct sleeve instruments required")
    if any(
        (s.currency, s.sessions, s.ledger.initial_cash)
        != (first.currency, first.sessions, first.ledger.initial_cash)
        for s in sleeves
    ):
        raise ValueError("sleeve currencies, sessions and initial capital must match")
    with financial_arithmetic():
        return PerformanceInput(
            sum((s.ledger.initial_cash for s in sleeves), Decimal(0)),
            tuple(
                sum((s.ledger.equity[i] for s in sleeves), Decimal(0))
                for i in range(len(first.sessions))
            ),
            tuple(
                int(any(s.ledger.quantities[i] > 0 for s in sleeves))
                for i in range(len(first.sessions))
            ),
            tuple(value for s in sleeves for value in s.ledger.trade_pnls),
            tuple(value for s in sleeves for value in s.ledger.trade_returns),
            tuple(value for s in sleeves for value in s.ledger.commissions),
        )
