"""Independent examples for bounded statistical calculations."""

from collections.abc import Iterator, Mapping
from decimal import ROUND_DOWN, Decimal, Inexact, localcontext
from typing import Any

import pytest

from harns.analytics.statistics import holm_adjust, wilson_interval


def test_wilson_symmetric_example_and_declared_assumptions() -> None:
    result = wilson_interval(50, 100)
    assert result.value == Decimal("0.5")
    assert result.lower is not None and result.upper is not None
    assert abs(result.lower - Decimal("0.4038315303659956")) < Decimal("1e-15")
    assert abs(result.upper - Decimal("0.5961684696340044")) < Decimal("1e-15")
    assert result.reason is None
    assert result.confidence == Decimal("0.95")
    assert result.z == Decimal("1.959963984540054")
    assert result.method == "wilson_score"
    assert "independent Bernoulli trials" in result.assumptions
    assert "approximate interval" in result.assumptions
    assert "overlapping or selected events are not certified" in result.assumptions


def test_wilson_empty_sample_is_explicitly_unavailable() -> None:
    result = wilson_interval(0, 0)
    assert result.value is result.lower is result.upper is None
    assert result.reason == "insufficient_sample"


@pytest.mark.parametrize("successes", [0, 10])
def test_wilson_extreme_counts_are_bounded(successes: int) -> None:
    result = wilson_interval(successes, 10)
    assert result.lower is not None and result.upper is not None
    if successes == 0:
        assert result.value == result.lower == Decimal(0)
        assert abs(result.upper - Decimal("0.2775327998628892")) < Decimal("1e-15")
    else:
        assert result.value == result.upper == Decimal(1)
        assert abs(result.lower - Decimal("0.7224672001371108")) < Decimal("1e-15")


@pytest.mark.parametrize(
    ("successes", "total"),
    [(-1, 5), (6, 5), (0, -1), (True, 5), (1, False), (1.0, 5), (1, "5")],
)
def test_wilson_rejects_invalid_counts(successes: Any, total: Any) -> None:
    with pytest.raises(ValueError):
        wilson_interval(successes, total)


def test_holm_hand_computed_step_down_example() -> None:
    assert holm_adjust({"a": Decimal(".01"), "b": Decimal(".04"), "c": Decimal(".03")}) == {
        "a": Decimal(".03"),
        "b": Decimal(".06"),
        "c": Decimal(".06"),
    }


def test_holm_ties_caps_and_deterministic_id_order() -> None:
    inputs = {"z": Decimal(".8"), "b": Decimal(".02"), "a": Decimal(".02")}
    adjusted = holm_adjust(inputs)
    assert list(adjusted) == ["a", "b", "z"]
    assert adjusted == {"a": Decimal(".06"), "b": Decimal(".06"), "z": Decimal(".8")}
    assert holm_adjust({"b": Decimal(".9"), "a": Decimal(".8")}) == {
        "a": Decimal(1),
        "b": Decimal(1),
    }
    assert holm_adjust(dict(reversed(list(inputs.items())))) == adjusted
    assert holm_adjust({}) == {}


def test_holm_adjustments_are_monotonic_in_raw_probability() -> None:
    raw = {"a": Decimal(0), "b": Decimal(".02"), "c": Decimal(".021"), "d": Decimal(1)}
    adjusted = holm_adjust(raw)
    assert list(adjusted.values()) == [Decimal(0), Decimal(".06"), Decimal(".06"), Decimal(1)]


@pytest.mark.parametrize("hypothesis", ["", " ", " a", "a ", 1, None])
def test_holm_rejects_invalid_ids(hypothesis: Any) -> None:
    with pytest.raises(ValueError):
        holm_adjust({hypothesis: Decimal(".2")})


def test_holm_rejects_duplicate_ids_from_a_custom_mapping() -> None:
    class DuplicateIDs(Mapping[str, Decimal]):
        def __getitem__(self, key: str) -> Decimal:
            return Decimal(".1")

        def __iter__(self) -> Iterator[str]:
            return iter(("a", "a"))

        def __len__(self) -> int:
            return 2

    with pytest.raises(ValueError, match="unique"):
        holm_adjust(DuplicateIDs())


@pytest.mark.parametrize(
    "probability",
    [
        ".1",
        0.1,
        True,
        Decimal("NaN"),
        Decimal("sNaN"),
        Decimal("Infinity"),
        Decimal("-.1"),
        Decimal("1.1"),
    ],
)
def test_holm_rejects_invalid_probabilities(probability: Any) -> None:
    with pytest.raises(ValueError):
        holm_adjust({"a": probability})


def test_calculations_isolate_the_complete_decimal_context() -> None:
    expected_interval = wilson_interval(5, 17)
    inputs = {"a": Decimal(".01234567890123456789012345678"), "b": Decimal(".02")}
    expected_adjustments = holm_adjust(inputs)
    with localcontext() as context:
        context.prec = 3
        context.rounding = ROUND_DOWN
        context.Emin = -2
        context.Emax = 2
        context.clamp = 1
        context.traps[Inexact] = True
        before = context.copy()
        assert wilson_interval(5, 17) == expected_interval
        assert holm_adjust(inputs) == expected_adjustments
        assert str(context) == str(before)


@pytest.mark.parametrize(
    "probability",
    [
        Decimal("0.050000000000000000000000000001"),
        Decimal("1E-1000027"),
    ],
)
def test_holm_singleton_preserves_exact_probability_and_threshold(probability: Decimal) -> None:
    assert holm_adjust({"a": probability}) == {"a": probability}


def test_holm_integer_product_cannot_round_probability_down() -> None:
    result = holm_adjust({"a": Decimal(".025000000000000000000000000001"), "b": Decimal(".3")})
    assert result == {"a": Decimal(".050000000000000000000000000002"), "b": Decimal(".3")}
