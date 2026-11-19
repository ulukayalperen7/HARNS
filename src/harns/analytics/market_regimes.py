"""Prior-session index conditions and descriptive conditional strategy returns."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from itertools import pairwise
from statistics import median

from harns.analytics.arithmetic import financial_arithmetic
from harns.domain.reference import calendar_date


@dataclass(frozen=True)
class MarketRegimeConfig:
    lookback: int
    trend_band: Decimal
    high_volatility: Decimal
    sessions_per_year: int = 252

    def __post_init__(self) -> None:
        if type(self.lookback) is not int or not 2 <= self.lookback <= 252:
            raise ValueError("market lookback must be an integer in2..252")
        if (
            not isinstance(self.trend_band, Decimal)
            or not self.trend_band.is_finite()
            or not 0 <= self.trend_band < 1
        ):
            raise ValueError("trend band must be a finite fraction in[0,1)")
        if (
            not isinstance(self.high_volatility, Decimal)
            or not self.high_volatility.is_finite()
            or self.high_volatility <= 0
        ):
            raise ValueError("positive finite annualized volatility threshold required")
        if type(self.sessions_per_year) is not int or not 1 <= self.sessions_per_year <= 366:
            raise ValueError("annualizer must be an integer in1..366")


@dataclass(frozen=True)
class MarketCondition:
    day: date
    trend: str | None
    volatility: str | None
    prior_index_return: Decimal | None
    prior_annualized_volatility: Decimal | None
    reason: str | None = None


def classify_market_conditions(
    prices: Mapping[date, Decimal],
    sessions: tuple[date, ...],
    as_of: date,
    config: MarketRegimeConfig,
) -> tuple[MarketCondition, ...]:
    calendar_date(as_of)
    for day in sessions:
        calendar_date(day)
    if len(sessions) > 10000 or tuple(sorted(set(sessions))) != sessions:
        raise ValueError("bounded sorted unique market sessions required")
    days = tuple(day for day in sessions if day <= as_of)
    grid = set(days)
    for day, value in prices.items():
        calendar_date(day)
        if day > as_of:
            continue
        if day not in grid or not isinstance(value, Decimal) or not value.is_finite() or value <= 0:
            raise ValueError("market prices require positive finite session-labeled Decimals")
    results = []
    with financial_arithmetic():
        for index, day in enumerate(days):
            if index < config.lookback + 1:
                results.append(MarketCondition(day, None, None, None, None, "insufficient_history"))
                continue
            window = days[index - config.lookback - 1 : index]
            if any(point not in prices for point in window):
                results.append(MarketCondition(day, None, None, None, None, "missing_index_price"))
                continue
            levels = tuple(prices[point] for point in window)
            returns = tuple(later / earlier - 1 for earlier, later in pairwise(levels))
            mean = sum(returns, Decimal(0)) / len(returns)
            variance = sum(((value - mean) ** 2 for value in returns), Decimal(0)) / (
                len(returns) - 1
            )
            volatility = variance.sqrt() * Decimal(config.sessions_per_year).sqrt()
            change = levels[-1] / levels[0] - 1
            trend = (
                "rising"
                if change > config.trend_band
                else "falling"
                if change < -config.trend_band
                else "range"
            )
            results.append(
                MarketCondition(
                    day,
                    trend,
                    "high" if volatility > config.high_volatility else "normal",
                    change,
                    volatility,
                )
            )
    return tuple(results)


@dataclass(frozen=True)
class MarketConditionalReturns:
    trend: str
    volatility: str
    observations: int
    strategy_count: int
    benchmark_count: int
    mean_strategy_return: Decimal | None
    median_strategy_return: Decimal | None
    mean_benchmark_return: Decimal | None
    median_benchmark_return: Decimal | None
    mean_daily_difference: Decimal | None


@dataclass(frozen=True)
class MarketRegimeResult:
    observations: int
    unknown_contexts: int
    strategy_available: bool
    benchmark_available: bool
    groups: tuple[MarketConditionalReturns, ...]
    warnings: tuple[str, ...] = (
        "index_proxy_conditions_not_verified_market_liquidity_or_macro_regimes",
        "unknown_contexts_excluded_from_conditional_return_groups",
        "nonconsecutive_conditional_samples_have_no_intervals_or_significance_claim",
        "arithmetic_daily_differences_not_compounded_excess_returns_or_a_portfolio",
        "source_eligibility_and_untouched_holdout_are_not_certified",
    )


def measure_market_regimes(
    strategy: tuple[Decimal, ...] | None,
    benchmark: tuple[Decimal, ...] | None,
    conditions: tuple[MarketCondition, ...],
) -> MarketRegimeResult:
    if len(conditions) > 10000:
        raise ValueError("market observation limit exceeded")
    for vector in (strategy, benchmark):
        if vector is not None:
            if len(vector) != len(conditions):
                raise ValueError("market conditions and returns must align")
            if any(not isinstance(value, Decimal) or not value.is_finite() for value in vector):
                raise ValueError("finite Decimal returns required")
    groups = []
    with financial_arithmetic():
        for trend in ("rising", "falling", "range"):
            for volatility in ("normal", "high"):
                indices = [
                    i
                    for i, c in enumerate(conditions)
                    if c.reason is None and c.trend == trend and c.volatility == volatility
                ]
                stocks = [strategy[i] for i in indices] if strategy is not None else []
                baseline = [benchmark[i] for i in indices] if benchmark is not None else []
                differences = (
                    [s - b for s, b in zip(stocks, baseline, strict=True)]
                    if strategy is not None and benchmark is not None
                    else []
                )
                groups.append(
                    MarketConditionalReturns(
                        trend,
                        volatility,
                        len(indices),
                        len(stocks),
                        len(baseline),
                        sum(stocks, Decimal(0)) / len(stocks) if stocks else None,
                        median(stocks) if stocks else None,
                        sum(baseline, Decimal(0)) / len(baseline) if baseline else None,
                        median(baseline) if baseline else None,
                        sum(differences, Decimal(0)) / len(differences) if differences else None,
                    )
                )
    return MarketRegimeResult(
        len(conditions),
        sum(c.reason is not None for c in conditions),
        strategy is not None,
        benchmark is not None,
        tuple(groups),
    )
