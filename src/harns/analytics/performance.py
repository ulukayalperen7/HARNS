"""Explicit ex-post metrics over an already validated net-of-cost equity ledger."""

from dataclasses import dataclass
from decimal import Decimal
from statistics import median

from harns.analytics.arithmetic import financial_arithmetic


@dataclass(frozen=True)
class PerformanceConfig:
    sessions_per_year: int
    risk_free_per_session: Decimal | None

    def __post_init__(self) -> None:
        if type(self.sessions_per_year) is not int or not 1 <= self.sessions_per_year <= 366:
            raise ValueError("annualization requires an explicit integer in1..366")
        rate = self.risk_free_per_session
        if rate is not None and (
            not isinstance(rate, Decimal) or not rate.is_finite() or rate <= -1
        ):
            raise ValueError("reference return must be a finite Decimal greater than minus one")


@dataclass(frozen=True)
class PerformanceInput:
    initial_cash: Decimal
    equity: tuple[Decimal, ...]
    quantities: tuple[int, ...]
    trade_pnls: tuple[Decimal, ...]
    trade_returns: tuple[Decimal, ...]
    commissions: tuple[Decimal, ...]

    def __post_init__(self) -> None:
        if (
            not isinstance(self.initial_cash, Decimal)
            or not self.initial_cash.is_finite()
            or self.initial_cash <= 0
        ):
            raise ValueError("positive finite initial cash required")
        for vector in (self.equity, self.trade_pnls, self.trade_returns, self.commissions):
            if not isinstance(vector, tuple) or any(
                not isinstance(v, Decimal) or not v.is_finite() for v in vector
            ):
                raise ValueError("finite Decimal tuples required")
        if not self.equity or any(v <= 0 for v in self.equity):
            raise ValueError("positive nonempty equity path required")
        if (
            not isinstance(self.quantities, tuple)
            or len(self.quantities) != len(self.equity)
            or any(type(v) is not int or v < 0 for v in self.quantities)
        ):
            raise ValueError("aligned nonnegative integer closing quantities required")
        if len(self.trade_pnls) != len(self.trade_returns):
            raise ValueError("closed trade PnL and return vectors must align")
        if any(v < 0 for v in self.commissions):
            raise ValueError("commissions must be nonnegative")


@dataclass(frozen=True)
class PerformanceResult:
    observations: int
    session_returns: tuple[Decimal, ...]
    total_return: Decimal
    max_drawdown: Decimal
    max_drawdown_duration_sessions: int
    mean_session_return: Decimal
    session_volatility: Decimal | None
    annualized_volatility: Decimal | None
    session_sharpe: Decimal | None
    annualized_sharpe: Decimal | None
    sharpe_reason: str | None
    closed_trades: int
    winners: int
    losers: int
    breakeven: int
    win_rate: Decimal | None
    mean_trade_return: Decimal | None
    median_trade_return: Decimal | None
    closed_trade_profit_factor: Decimal | None
    profit_factor_reason: str | None
    close_exposure_fraction: Decimal
    total_commission: Decimal
    warnings: tuple[str, ...] = (
        "first_return_includes_initial_cash_to_first_scheduled_close",
        "net_ledger_costs_are_not_subtracted_again",
        "constant_reference_is_an_assumption_not_verified_cash_interest",
        "square_root_annualization_not_validated_under_serial_dependence",
        "sample_volatility_and_ex_post_sharpe_are_not_future_risk_or_significance",
        "profit_factor_and_trade_averages_use_closed_trades_only",
        "close_exposure_excludes_intraday_positions",
        "price_only_corporate_actions_and_historical_eligibility_remain_source_limits",
    )


def measure_performance(data: PerformanceInput, config: PerformanceConfig) -> PerformanceResult:
    with financial_arithmetic():
        previous = peak = data.initial_cash
        peak_index = -1
        drawdown = Decimal(0)
        duration = 0
        returns = []
        for index, mark in enumerate(data.equity):
            returns.append(mark / previous - 1)
            previous = mark
            if mark >= peak:
                peak, peak_index = mark, index
            else:
                duration = max(duration, index - peak_index)
                drawdown = max(drawdown, (peak - mark) / peak)
        count = len(returns)
        mean = sum(returns, Decimal(0)) / count
        volatility = None
        if count > 1:
            variance = sum(((v - mean) ** 2 for v in returns), Decimal(0)) / (count - 1)
            volatility = variance.sqrt()
        factor = Decimal(config.sessions_per_year).sqrt()
        sharpe = None
        reason = None
        if config.risk_free_per_session is None:
            reason = "risk_free_not_supplied"
        elif volatility is None:
            reason = "insufficient_observations"
        elif volatility == 0:
            reason = "zero_variability"
        else:
            excess = [r - config.risk_free_per_session for r in returns]
            excess_mean = sum(excess, Decimal(0)) / count
            excess_variance = sum(((v - excess_mean) ** 2 for v in excess), Decimal(0)) / (
                count - 1
            )
            if excess_variance == 0:
                reason = "zero_variability"
            else:
                sharpe = excess_mean / excess_variance.sqrt()
        pnls = data.trade_pnls
        winners = sum(p > 0 for p in pnls)
        losers = sum(p < 0 for p in pnls)
        losses = -sum((p for p in pnls if p < 0), Decimal(0))
        profits = sum((p for p in pnls if p > 0), Decimal(0))
        trade_count = len(pnls)
        return PerformanceResult(
            count,
            tuple(returns),
            (data.equity[-1] - data.initial_cash) / data.initial_cash,
            drawdown,
            duration,
            mean,
            volatility,
            volatility * factor if volatility is not None else None,
            sharpe,
            sharpe * factor if sharpe is not None else None,
            reason,
            trade_count,
            winners,
            losers,
            trade_count - winners - losers,
            Decimal(winners) / trade_count if trade_count else None,
            sum(data.trade_returns, Decimal(0)) / trade_count if trade_count else None,
            median(data.trade_returns) if trade_count else None,
            profits / losses if losses else None,
            None if losses else "no_losing_trades" if trade_count else "no_closed_trades",
            Decimal(sum(q > 0 for q in data.quantities)) / count,
            sum(data.commissions, Decimal(0)),
        )
