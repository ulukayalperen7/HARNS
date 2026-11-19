"""Hand-checked period differences with explicit source/accounting exclusions."""

from dataclasses import replace
from datetime import date
from decimal import ROUND_DOWN, Decimal, localcontext

import pytest

from harns.analytics.issuer_changes import compare_issuer_metrics
from harns.analytics.issuer_metrics import IssuerMetric, analyze_issuer_measures
from tests.test_issuer_metrics import measures


def metrics() -> tuple[IssuerMetric, ...]:
    current = analyze_issuer_measures(measures()).metrics[0]
    prior = replace(
        current,
        value=Decimal(".15"),
        context=replace(
            current.context, period_start=date(2025, 4, 1), period_end=date(2025, 6, 30)
        ),
    )
    return current, prior


def test_descriptive_same_vintage_margin_difference_is_fraction_points() -> None:
    changes = compare_issuer_metrics(metrics(), descriptive=True)
    first = changes[0]
    assert first.difference == Decimal(".05")
    assert first.unit == "fraction_points"
    assert first.previous == metrics()[1]
    assert first.reason == "descriptive_unverified_accounting_comparability"
    assert first.accounting_comparable is first.point_in_time_eligible is False
    assert changes[1].difference is None and changes[1].reason == "missing_prior_year_window"
    assert compare_issuer_metrics(metrics())[0].difference is None
    assert compare_issuer_metrics(metrics())[0].reason == "accounting_comparability_unverified"


def test_leverage_difference_is_multiple_points_not_relative_growth() -> None:
    current, prior = metrics()
    data = tuple(
        replace(item, name="net_debt_to_ebitda", unit="multiple") for item in (current, prior)
    )
    assert compare_issuer_metrics(data, descriptive=True)[0].difference == Decimal(".05")
    assert compare_issuer_metrics(data, descriptive=True)[0].unit == "multiple_points"


@pytest.mark.parametrize(
    "case,reason",
    [
        ("source", "missing_prior_year_window"),
        ("issuer", "missing_prior_year_window"),
        ("scope", "missing_prior_year_window"),
        ("currency", "missing_prior_year_window"),
        ("window", "missing_prior_year_window"),
        ("basis", "accounting_basis_unverified_or_incompatible"),
        ("unknown", "accounting_basis_unverified_or_incompatible"),
        ("price_level", "accounting_basis_unverified_or_incompatible"),
        ("missing_price_level", "accounting_basis_unverified_or_incompatible"),
        ("missing_value", "unavailable_metric_inputs"),
        ("duplicate_prior", "ambiguous_prior_year_window"),
        ("duplicate_current", "ambiguous_current_window"),
    ],
)
def test_incompatible_and_ambiguous_inputs_exclude_numeric_change(case: str, reason: str) -> None:
    current, prior = metrics()
    if case == "source":
        prior = replace(prior, source_ref="b" * 64)
    elif case == "issuer":
        prior = replace(prior, context=replace(prior.context, issuer_ref="other"))
    elif case == "scope":
        prior = replace(prior, context=replace(prior.context, scope="standalone"))
    elif case == "currency":
        prior = replace(prior, context=replace(prior.context, currency="USD"))
    elif case == "window":
        prior = replace(
            prior,
            context=replace(
                prior.context, period_start=date(2025, 1, 1), period_basis="year_to_date"
            ),
        )
    elif case == "basis":
        prior = replace(prior, context=replace(prior.context, accounting_basis="IFRS"))
    elif case == "unknown":
        current = replace(current, context=replace(current.context, accounting_basis="unknown"))
        prior = replace(prior, context=replace(prior.context, accounting_basis="unknown"))
    elif case == "price_level":
        prior = replace(prior, context=replace(prior.context, price_level_date=date(2025, 6, 30)))
    elif case == "missing_price_level":
        current = replace(current, context=replace(current.context, price_level_date=None))
        prior = replace(prior, context=replace(prior.context, price_level_date=None))
    elif case == "missing_value":
        prior = replace(prior, value=None, reason="missing_margin_inputs")
    data = (current, prior, prior) if case == "duplicate_prior" else (current, prior)
    if case == "duplicate_current":
        data = (current, prior, current)
    result = compare_issuer_metrics(data, descriptive=True)[0]
    assert result.difference is None and result.reason == reason


def test_fixed_decimal_context_and_range_exclusion() -> None:
    current, prior = metrics()
    data = (replace(current, value=Decimal(".1234567891234567891234567891")), prior)
    before = compare_issuer_metrics(data, descriptive=True)
    with localcontext() as context:
        context.prec = 3
        context.rounding = ROUND_DOWN
        assert compare_issuer_metrics(data, descriptive=True) == before
    extreme = (
        replace(current, value=Decimal("9E+999999")),
        replace(prior, value=Decimal("-9E+999999")),
    )
    result = compare_issuer_metrics(extreme, descriptive=True)
    assert result[0].difference is None and result[0].reason == "numeric_range_exceeded"
