"""Explicit Bartlett mean uncertainty and past-only benchmark comparisons.

Formula reference: statsmodels.stats.sandwich_covariance.cov_hac,
intercept-only regression, use_correction=False. No dependency on statsmodels.
"""

from dataclasses import dataclass
from decimal import Decimal
from statistics import median

from harns.analytics.arithmetic import financial_arithmetic


@dataclass(frozen=True)
class StabilityConfig:
    max_lag: int
    lookback: int

    def __post_init__(self) -> None:
        if type(self.max_lag) is not int or not 0 <= self.max_lag <= 250:
            raise ValueError("max_lag requires an explicit integer in0..250")
        if type(self.lookback) is not int or not 1 <= self.lookback <= 252:
            raise ValueError("lookback requires an explicit integer in1..252")


@dataclass(frozen=True)
class HacMean:
    observations: int
    mean: Decimal | None
    variance_of_mean: Decimal | None
    standard_error: Decimal | None
    lower: Decimal | None
    upper: Decimal | None
    reason: str | None


def _validate(returns: tuple[Decimal, ...]) -> None:
    if (
        not isinstance(returns, tuple)
        or len(returns) > 10000
        or any(not isinstance(r, Decimal) or not r.is_finite() for r in returns)
    ):
        raise ValueError("at most10000 finite Decimal observations in a tuple required")


def hac_mean(returns: tuple[Decimal, ...], max_lag: int) -> HacMean:
    """Intercept-only Newey–West mean variance, Bartlett weights, no n/(n-1) correction."""
    _validate(returns)
    StabilityConfig(max_lag, 1)
    with financial_arithmetic():
        n = len(returns)
        mean = sum(returns, Decimal(0)) / n if n else None
        reason = None
        if n < 2:
            reason = "insufficient_observations"
        elif max_lag >= n:
            reason = "lag_not_smaller_than_sample"
        elif len(set(returns)) == 1:
            reason = "zero_variability"
        if reason is not None:
            return HacMean(n, mean, None, None, None, None, reason)
        assert mean is not None
        centered = tuple(r - mean for r in returns)
        total = sum((u * u for u in centered), Decimal(0))
        for lag in range(1, max_lag + 1):
            weight = 1 - Decimal(lag) / (max_lag + 1)
            cross = sum((centered[t] * centered[t - lag] for t in range(lag, n)), Decimal(0))
            total += 2 * weight * cross
        # Bartlett is positive semidefinite; Decimal summation can leave a boundary residual.
        variance = max(Decimal(0), total) / (n * n)
        if variance == 0:
            return HacMean(n, mean, variance, None, None, None, "zero_estimated_variance")
        error = variance.sqrt()
        radius = Decimal("1.959963984540054") * error
        return HacMean(n, mean, variance, error, mean - radius, mean + radius, None)


@dataclass(frozen=True)
class ConditionalReturns:
    condition: str
    observations: int
    mean_strategy_return: Decimal | None
    median_strategy_return: Decimal | None
    positive_strategy_fraction: Decimal | None
    mean_benchmark_return: Decimal | None
    mean_paired_difference: Decimal | None


@dataclass(frozen=True)
class StabilityResult:
    strategy: HacMean | None
    buy_and_hold: HacMean | None
    paired_difference: HacMean | None
    unknown_condition_observations: int | None
    conditions: tuple[ConditionalReturns, ...]


def measure_stability(
    strategy: tuple[Decimal, ...] | None,
    benchmark: tuple[Decimal, ...] | None,
    config: StabilityConfig,
) -> StabilityResult:
    """Partition-local conditions use only earlier benchmark wealth returns, including costs."""
    for vector in (strategy, benchmark):
        if vector is not None:
            _validate(vector)
            if any(v <= -1 for v in vector):
                raise ValueError("positive-wealth session returns must be greater than minus one")
    if strategy is not None and benchmark is not None and len(strategy) != len(benchmark):
        raise ValueError("paired returns must be aligned")
    strategy_mean = hac_mean(strategy, config.max_lag) if strategy is not None else None
    benchmark_mean = hac_mean(benchmark, config.max_lag) if benchmark is not None else None
    if strategy is None or benchmark is None:
        return StabilityResult(strategy_mean, benchmark_mean, None, None, ())
    with financial_arithmetic():
        difference = tuple(s - b for s, b in zip(strategy, benchmark, strict=True))
        groups: dict[str, list[int]] = {"positive": [], "negative": [], "flat": []}
        for index in range(config.lookback, len(benchmark)):
            wealth = Decimal(1)
            for value in benchmark[index - config.lookback : index]:
                wealth *= 1 + value
            condition = "positive" if wealth > 1 else "negative" if wealth < 1 else "flat"
            groups[condition].append(index)
        rows = []
        for condition, indices in groups.items():
            n = len(indices)
            selected = [strategy[i] for i in indices]
            rows.append(
                ConditionalReturns(
                    condition,
                    n,
                    sum(selected, Decimal(0)) / n if n else None,
                    median(selected) if n else None,
                    Decimal(sum(v > 0 for v in selected)) / n if n else None,
                    sum((benchmark[i] for i in indices), Decimal(0)) / n if n else None,
                    sum((difference[i] for i in indices), Decimal(0)) / n if n else None,
                )
            )
        return StabilityResult(
            strategy_mean,
            benchmark_mean,
            hac_mean(difference, config.max_lag),
            min(config.lookback, len(strategy)),
            tuple(rows),
        )
