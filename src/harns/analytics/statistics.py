"""Deterministic statistical primitives; these do not certify research significance.

Wilson formula: https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm
Holm method: https://stat.ethz.ch/R-manual/R-devel/library/stats/html/p.adjust.html
"""

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import (
    ROUND_HALF_EVEN,
    Context,
    Decimal,
    DivisionByZero,
    InvalidOperation,
    Overflow,
    Underflow,
    localcontext,
)


def _context() -> Context:
    return Context(
        prec=28,
        rounding=ROUND_HALF_EVEN,
        Emin=-999999,
        Emax=999999,
        capitals=1,
        clamp=0,
        flags=[],
        traps=[InvalidOperation, DivisionByZero, Overflow, Underflow],
    )


@dataclass(frozen=True)
class WilsonInterval:
    """Observed proportion and two-sided approximate 95% score interval."""

    value: Decimal | None
    lower: Decimal | None
    upper: Decimal | None
    reason: str | None
    confidence: Decimal = Decimal("0.95")
    z: Decimal = Decimal("1.959963984540054")
    method: str = "wilson_score"
    assumptions: tuple[str, ...] = (
        "independent Bernoulli trials",
        "approximate interval",
        "overlapping or selected events are not certified",
    )


def wilson_interval(successes: int, total: int) -> WilsonInterval:
    """Calculate a fixed 95% Wilson interval without a sample-strength threshold.

    Counts must be exact integers, excluding bool. Independence, common Bernoulli
    probability and sampling/selection validity are caller responsibilities.
    """
    if type(successes) is not int or type(total) is not int:
        raise ValueError("successes and total must be exact integers")
    if not 0 <= successes <= total:
        raise ValueError("counts must satisfy 0 <= successes <= total")
    if total == 0:
        return WilsonInterval(None, None, None, "insufficient_sample")
    with localcontext(_context()):
        n = Decimal(total)
        p = Decimal(successes) / n
        z = Decimal("1.959963984540054")
        z_squared = z * z
        denominator = 1 + z_squared / n
        center = p + z_squared / (2 * n)
        radius = z * (p * (1 - p) / n + z_squared / (4 * n * n)).sqrt()
        lower = max(Decimal(0), (center - radius) / denominator)
        upper = min(Decimal(1), (center + radius) / denominator)
        # Exact boundary counts avoid a rounding residual at zero or one.
        if successes == 0:
            lower = Decimal(0)
        if successes == total:
            upper = Decimal(1)
        return WilsonInterval(p, lower, upper, None)


def _integer_product(probability: Decimal, factor: int) -> Decimal:
    if factor == 1:
        return probability
    parts = probability.as_tuple()
    assert isinstance(parts.exponent, int)
    digits = []
    carry = 0
    # Exact coefficient multiplication avoids rounding across a testing threshold.
    for digit in reversed(parts.digits):
        carry, value = divmod(digit * factor + carry, 10)
        digits.append(value)
    while carry:
        carry, value = divmod(carry, 10)
        digits.append(value)
    return Decimal((parts.sign, tuple(reversed(digits)), parts.exponent))


def holm_adjust(pvalues: Mapping[str, Decimal]) -> dict[str, Decimal]:
    """Adjust an explicitly supplied hypothesis family using Holm step-down.

    Inputs must be finite Decimal probabilities with unique, nonempty trimmed
    IDs. Ties use ID ordering; output keys are sorted by ID. This function does
    not generate raw p-values or validate the tests/family selection behind them.
    """
    validated: dict[str, Decimal] = {}
    for hypothesis, probability in pvalues.items():
        if (
            not isinstance(hypothesis, str)
            or not hypothesis
            or hypothesis != hypothesis.strip()
            or hypothesis in validated
        ):
            raise ValueError("hypothesis IDs must be unique nonempty trimmed strings")
        if (
            not isinstance(probability, Decimal)
            or not probability.is_finite()
            or not 0 <= probability <= 1
        ):
            raise ValueError("p-values must be finite Decimal probabilities in [0, 1]")
        validated[hypothesis] = probability
    adjusted: dict[str, Decimal] = {}
    with localcontext(_context()):
        previous = Decimal(0)
        ordered = sorted(validated.items(), key=lambda item: (item[1], item[0]))
        for index, (hypothesis, probability) in enumerate(ordered):
            product = _integer_product(probability, len(ordered) - index)
            previous = min(Decimal(1), max(previous, product))
            adjusted[hypothesis] = previous
    return {hypothesis: adjusted[hypothesis] for hypothesis in sorted(adjusted)}
