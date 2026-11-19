"""Hand-computed covariance and past-only conditional diagnostics."""

from decimal import Decimal, localcontext

import pytest

from harns.analytics.stability import StabilityConfig, hac_mean, measure_stability


def values(*items: str) -> tuple[Decimal, ...]:
    return tuple(map(Decimal, items))


def test_hac_hand_computed_bartlett_mean_variance() -> None:
    # Centered (-1.5,-.5,.5,1.5); sum squares5, lag1 cross product1.25.
    result = hac_mean(values("1", "2", "3", "4"), 1)
    assert result.mean == Decimal("2.5")
    assert result.variance_of_mean == Decimal("6.25") / 16
    assert result.standard_error == Decimal("0.625")
    assert result.lower is not None and result.mean is not None and result.upper is not None
    assert result.lower < result.mean < result.upper
    assert hac_mean(values("1", "2", "3", "4"), 0).variance_of_mean == Decimal(5) / 16
    with localcontext() as context:
        context.prec = 6
        assert hac_mean(values("1", "2", "3", "4"), 1) == result


@pytest.mark.parametrize(
    "sample,lag,reason",
    [
        ((), 1, "insufficient_observations"),
        (values(".1"), 1, "insufficient_observations"),
        (values(".1", ".2"), 2, "lag_not_smaller_than_sample"),
        (values(".1", ".1"), 0, "zero_variability"),
    ],
)
def test_unavailable_uncertainty_preserves_measured_mean(
    sample: tuple[Decimal, ...], lag: int, reason: str
) -> None:
    result = hac_mean(sample, lag)
    assert result.reason == reason
    assert result.standard_error is result.lower is result.upper is None
    assert (result.mean is None) == (not sample)


@pytest.mark.parametrize("sample", [(Decimal("NaN"),), (1,), [Decimal(1)], (Decimal("Infinity"),)])
def test_invalid_return_vectors_rejected(sample: tuple[Decimal, ...]) -> None:
    with pytest.raises(ValueError):
        hac_mean(sample, 0)


@pytest.mark.parametrize(
    "lag,lookback", [(True, 2), (-1, 2), (251, 2), (1, 0), (1, True), (1, 253)]
)
def test_explicit_configuration_bounds(lag: int, lookback: int) -> None:
    with pytest.raises(ValueError):
        StabilityConfig(lag, lookback)


def test_pairing_past_only_states_and_warmup() -> None:
    strategy = values(".1", "-.1", ".2", "0", "-.2")
    benchmark = values(".1", ".1", "-.5", "0", "0")
    result = measure_stability(strategy, benchmark, StabilityConfig(1, 2))
    assert result.paired_difference is not None
    assert (
        result.paired_difference.mean
        == sum((s - b for s, b in zip(strategy, benchmark, strict=True)), Decimal(0)) / 5
    )
    assert result.unknown_condition_observations == 2
    groups = {row.condition: row for row in result.conditions}
    assert groups["positive"].observations == 1
    assert groups["positive"].mean_strategy_return == Decimal(".2")
    assert groups["negative"].observations == 2
    assert groups["flat"].observations == 0
    assert groups["flat"].mean_strategy_return is None
    assert groups["negative"].positive_strategy_fraction == 0
    changed = measure_stability(strategy, benchmark[:-1] + values(".9"), StabilityConfig(1, 2))
    assert [(r.condition, r.observations, r.mean_strategy_return) for r in changed.conditions] == [
        (r.condition, r.observations, r.mean_strategy_return) for r in result.conditions
    ]


def test_blocked_strategy_is_not_replaced_by_benchmark() -> None:
    result = measure_stability(None, values(".1", "-.1", ".2"), StabilityConfig(1, 2))
    assert result.strategy is result.paired_difference is None
    assert result.buy_and_hold is not None
    assert result.conditions == ()
    with pytest.raises(ValueError, match="aligned"):
        measure_stability(values(".1"), values(".1", ".2"), StabilityConfig(1, 2))


def test_observation_bound_and_invalid_wealth_returns() -> None:
    with pytest.raises(ValueError, match="10000"):
        hac_mean((Decimal(0),) * 10001, 0)
    with pytest.raises(ValueError, match="minus one"):
        measure_stability(values("-1"), values(".1"), StabilityConfig(0, 1))


def test_negative_serial_covariance_and_largest_valid_lag() -> None:
    sample = values("-.1", ".1", "-.1", ".1")
    # S=.04+2*(.5)*(-.03)=.01; a negative covariance reduces this estimate.
    assert hac_mean(sample, 1).variance_of_mean == Decimal(".01") / 16
    dependent, zero_lag = hac_mean(sample, 1), hac_mean(sample, 0)
    assert dependent.variance_of_mean is not None and zero_lag.variance_of_mean is not None
    assert dependent.variance_of_mean < zero_lag.variance_of_mean
    assert hac_mean(sample, 3).reason is None
