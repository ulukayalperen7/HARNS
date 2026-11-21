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


@dataclass(frozen=True)
class MarkedPortfolioSleeve:
    sleeve: PortfolioSleeve
    cash: tuple[Decimal, ...]
    closes: tuple[Decimal, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.sleeve, PortfolioSleeve):
            raise ValueError("portfolio sleeve required")
        for values in (self.cash, self.closes):
            if not isinstance(values, tuple) or len(values) != len(self.sleeve.sessions):
                raise ValueError("aligned closing mark tuples required")
            if any(not isinstance(v, Decimal) or not v.is_finite() for v in values):
                raise ValueError("finite Decimal marks required")
        if any(v < 0 for v in self.cash) or any(v <= 0 for v in self.closes):
            raise ValueError("nonnegative cash and positive closes required")
        with financial_arithmetic():
            for cash, close, quantity, equity in zip(
                self.cash,
                self.closes,
                self.sleeve.ledger.quantities,
                self.sleeve.ledger.equity,
                strict=True,
            ):
                if cash + quantity * close != equity:
                    raise ValueError("closing cash and holdings must reproduce sleeve equity")


@dataclass(frozen=True)
class PortfolioHoldings:
    closing_cash: tuple[Decimal, ...]
    closing_market_value: tuple[Decimal, ...]
    closing_invested_fraction: tuple[Decimal, ...]
    closing_largest_position_fraction: tuple[Decimal, ...]
    closing_position_count: tuple[int, ...]
    max_closing_position_count: int


def measure_holdings(sleeves: tuple[MarkedPortfolioSleeve, ...]) -> PortfolioHoldings:
    """Describe closing long-only marks; enforce no portfolio execution policy."""
    if not isinstance(sleeves, tuple) or any(
        not isinstance(sleeve, MarkedPortfolioSleeve) for sleeve in sleeves
    ):
        raise ValueError("immutable marked sleeves required")
    ordered = sleeves
    combined = combine_sleeves(tuple(item.sleeve for item in ordered))
    cash, market, invested, largest, counts = [], [], [], [], []
    with financial_arithmetic():
        for i, equity in enumerate(combined.equity):
            values = tuple(s.sleeve.ledger.quantities[i] * s.closes[i] for s in ordered)
            cash.append(sum((s.cash[i] for s in ordered), Decimal(0)))
            total = sum(values, Decimal(0))
            market.append(total)
            invested.append(total / equity)
            largest.append(max(values) / equity)
            counts.append(sum(s.sleeve.ledger.quantities[i] > 0 for s in ordered))
    return PortfolioHoldings(
        tuple(cash), tuple(market), tuple(invested), tuple(largest), tuple(counts), max(counts)
    )


@dataclass(frozen=True)
class PortfolioRiskPolicy:
    max_closing_positions: int | None = None
    max_invested_fraction: Decimal | None = None
    max_position_fraction: Decimal | None = None
    max_drawdown_fraction: Decimal | None = None

    def __post_init__(self) -> None:
        count = self.max_closing_positions
        if count is not None and (type(count) is not int or not 0 <= count <= 30):
            raise ValueError("closing position limit must be an integer in0..30")
        fractions = (
            self.max_invested_fraction,
            self.max_position_fraction,
            self.max_drawdown_fraction,
        )
        for value in fractions:
            if value is not None and (
                not isinstance(value, Decimal) or not value.is_finite() or not 0 <= value <= 1
            ):
                raise ValueError("risk fraction limits must be finite Decimals in0..1")
        if count is None and all(value is None for value in fractions):
            raise ValueError("at least one explicit portfolio risk limit required")


@dataclass(frozen=True)
class PortfolioRiskBreach:
    session_date: date
    metric: str
    observed: Decimal | int
    limit: Decimal | int


@dataclass(frozen=True)
class PortfolioRiskResult:
    status: str
    breaches: tuple[PortfolioRiskBreach, ...]


def assess_portfolio_risk(
    sleeves: tuple[MarkedPortfolioSleeve, ...], policy: PortfolioRiskPolicy
) -> PortfolioRiskResult:
    """Gate closing evidence, without changing source trades or cash allocation."""
    if not isinstance(policy, PortfolioRiskPolicy):
        raise ValueError("portfolio risk policy required")
    combined = combine_sleeves(tuple(item.sleeve for item in sleeves))
    holdings = measure_holdings(sleeves)
    breaches = []
    with financial_arithmetic():
        peak = combined.initial_cash
        for i, day in enumerate(sleeves[0].sleeve.sessions):
            peak = max(peak, combined.equity[i])
            observations = (
                (
                    "closing_positions",
                    holdings.closing_position_count[i],
                    policy.max_closing_positions,
                ),
                (
                    "invested_fraction",
                    holdings.closing_invested_fraction[i],
                    policy.max_invested_fraction,
                ),
                (
                    "position_fraction",
                    holdings.closing_largest_position_fraction[i],
                    policy.max_position_fraction,
                ),
                (
                    "drawdown_fraction",
                    (peak - combined.equity[i]) / peak,
                    policy.max_drawdown_fraction,
                ),
            )
            for metric, observed, limit in observations:
                if limit is not None and observed > limit:
                    breaches.append(PortfolioRiskBreach(day, metric, observed, limit))
    return PortfolioRiskResult("BREACHED" if breaches else "WITHIN_LIMITS", tuple(breaches))
