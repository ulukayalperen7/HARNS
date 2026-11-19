"""Macro ceilings are explicit experiment rules, never causal stock forecasts."""

from dataclasses import replace
from datetime import UTC, datetime
from decimal import ROUND_UP, Decimal, DefaultContext, Inexact, localcontext

import pytest

from harns.analytics.macro_filter import MacroEntryConfig, MacroEntryEvidence, evaluate_macro_entry


def evidence() -> MacroEntryEvidence:
    return MacroEntryEvidence(
        datetime(2026, 1, 7, 15, 10, tzinfo=UTC),
        Decimal(10),
        Decimal("10.1"),
        Decimal(20),
        Decimal("20.4"),
        Decimal(30),
        Decimal(5),
        Decimal(20),
    )


def config() -> MacroEntryConfig:
    return MacroEntryConfig(Decimal(".02"), Decimal(30), Decimal(5), Decimal(20))


def test_hand_checked_spreads_and_threshold_equality_pass() -> None:
    result = evaluate_macro_entry(evidence(), config(), descriptive=True)
    assert result.status == "pass" and result.failed_checks == ()
    assert result.usd_spread_fraction == Decimal(".01")
    assert result.eur_spread_fraction == Decimal(".02")
    assert result.point_in_time_eligible is False


@pytest.mark.parametrize(
    "field,value",
    [
        ("usd_selling", Decimal("10.3")),
        ("eur_selling", Decimal("20.5")),
        ("cbrt_percent", Decimal(31)),
        ("fed_upper_percent", Decimal(6)),
        ("cpi_yoy_percent", Decimal(21)),
    ],
)
def test_each_macro_ceiling_can_reject(field: str, value: Decimal) -> None:
    result = evaluate_macro_entry(replace(evidence(), **{field: value}), config(), descriptive=True)  # type: ignore[arg-type]
    assert result.status == "fail" and len(result.failed_checks) == 1


def test_any_missing_component_is_unknown_without_partial_numeric_decision() -> None:
    result = evaluate_macro_entry(
        replace(evidence(), cpi_yoy_percent=None), config(), descriptive=True
    )
    assert result.status == "unknown" and result.reason == "required_macro_component_unavailable"
    assert result.usd_spread_fraction is result.eur_spread_fraction is None


def test_strict_does_not_expose_numeric_decisions() -> None:
    result = evaluate_macro_entry(evidence(), config())
    assert result.status == "unknown" and result.reason == "historical_macro_eligibility_unverified"
    assert result.usd_spread_fraction is None


def test_decimal_context_does_not_change_macro_decision() -> None:
    sample = replace(evidence(), usd_buying=Decimal(3), usd_selling=Decimal("3.01"))
    expected = evaluate_macro_entry(sample, config(), descriptive=True)
    saved = DefaultContext.copy()
    try:
        DefaultContext.prec, DefaultContext.rounding, DefaultContext.Emax = 2, ROUND_UP, 1
        DefaultContext.traps[Inexact] = True
        with localcontext() as context:
            context.prec, context.rounding = 2, ROUND_UP
            assert evaluate_macro_entry(sample, config(), descriptive=True) == expected
    finally:
        DefaultContext.prec, DefaultContext.rounding, DefaultContext.Emax = (
            saved.prec,
            saved.rounding,
            saved.Emax,
        )
        DefaultContext.traps = saved.traps


@pytest.mark.parametrize(
    "case",
    [
        "negative_spread_limit",
        "nonfinite_limit",
        "zero_buy",
        "crossed_quote",
        "nonfinite_value",
        "naive_clock",
    ],
)
def test_invalid_inputs_are_rejected(case: str) -> None:
    with pytest.raises(ValueError):
        if case == "negative_spread_limit":
            replace(config(), max_fx_spread_fraction=Decimal("-.1"))
        elif case == "nonfinite_limit":
            replace(config(), max_cpi_yoy_percent=Decimal("NaN"))
        elif case == "zero_buy":
            replace(evidence(), usd_buying=Decimal(0))
        elif case == "crossed_quote":
            replace(evidence(), usd_selling=Decimal(9))
        elif case == "nonfinite_value":
            replace(evidence(), cbrt_percent=Decimal("Infinity"))
        else:
            replace(evidence(), as_of=datetime(2026, 1, 7))
