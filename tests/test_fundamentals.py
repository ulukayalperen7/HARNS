"""Authored margin values with filing/context boundaries independent of source data."""

from dataclasses import replace
from datetime import date
from decimal import ROUND_DOWN, Decimal, DefaultContext, Inexact, localcontext

import pytest

from harns.analytics.fundamentals import calculate_reported_metrics
from harns.data.financial_facts import ReportedFact, normalize_reported_facts
from tests.test_financial_facts import fixture


def facts() -> tuple[ReportedFact, ...]:
    template = normalize_reported_facts(fixture()).facts[0]
    result = []
    for previous, values in ((False, (100, 20, 10)), (True, (200, 30, 10))):
        year = 2025 if previous else 2026
        label = "Önceki Dönem" if previous else "Cari Dönem"
        for index, (concept, value) in enumerate(
            zip(
                (
                    "ifrs-full_Revenue",
                    "ifrs-full_ProfitLossFromOperatingActivities",
                    "ifrs-full_ProfitLoss",
                ),
                values,
                strict=True,
            )
        ):
            result.append(
                replace(
                    template,
                    concept=concept,
                    source_taxonomy_key=concept + "|",
                    source_row_index=index + 1,
                    source_column_index=5 if previous else 4,
                    context_column=5 if previous else 4,
                    context_header=f"{label} 01.01.{year} - 30.06.{year}",
                    period_start=date(year, 1, 1),
                    period_end=date(year, 6, 30),
                    raw_unit="TL",
                    scale=1,
                    raw_text=str(value),
                    reported_value=Decimal(value),
                    value=Decimal(value),
                )
            )
    return tuple(result)


def test_independent_reported_margins_and_default_comparison_gate() -> None:
    result = calculate_reported_metrics(facts())
    assert len(result.metrics) == 4 and len(result.comparisons) == 2
    actual = {(m.name, m.context.period_end.year): m.value for m in result.metrics}
    assert actual == {
        ("operating_margin", 2026): Decimal(".20"),
        ("operating_margin", 2025): Decimal(".15"),
        ("net_profit_margin", 2026): Decimal(".10"),
        ("net_profit_margin", 2025): Decimal(".05"),
    }
    assert all(m.unit == "fraction" and not m.point_in_time_eligible for m in result.metrics)
    assert all(len(m.inputs) == 2 for m in result.metrics)
    assert all(
        c.difference is None and c.reason == "accounting_comparability_unverified"
        for c in result.comparisons
    )
    assert set(result.unsupported_metrics) == {"ebitda_margin", "net_debt_to_ebitda"}


def test_descriptive_margin_difference_is_not_growth_or_verified_comparability() -> None:
    result = calculate_reported_metrics(facts(), descriptive=True)
    assert all(c.difference == Decimal(".05") for c in result.comparisons)
    assert all(
        c.unit == "fraction_points" and not c.accounting_comparable for c in result.comparisons
    )
    assert all(
        c.reason == "descriptive_unverified_accounting_comparability" for c in result.comparisons
    )
    assert all(
        c.current.source_disclosure_id == c.previous.source_disclosure_id == 123
        for c in result.comparisons
        if c.previous is not None
    )


@pytest.mark.parametrize("value", [Decimal(0), Decimal(-1), Decimal("NaN"), Decimal("Infinity")])
def test_invalid_or_nonpositive_revenue_never_produces_a_margin(value: Decimal) -> None:
    data = tuple(
        replace(f, value=value) if f.concept == "ifrs-full_Revenue" else f for f in facts()
    )
    result = calculate_reported_metrics(data, descriptive=True)
    assert all(m.value is None and m.reason is not None for m in result.metrics)
    assert all(c.difference is None for c in result.comparisons)


def test_negative_profit_is_valid_and_zero_profit_is_not_missing() -> None:
    data = tuple(
        replace(f, value=Decimal(-20 if f.period_end.year == 2026 else 0))
        if f.concept == "ifrs-full_ProfitLossFromOperatingActivities"
        else f
        for f in facts()
    )
    values = {
        m.context.period_end.year: m.value
        for m in calculate_reported_metrics(data).metrics
        if m.name == "operating_margin"
    }
    assert values == {2026: Decimal("-.20"), 2025: Decimal(0)}


@pytest.mark.parametrize(
    "change", ["missing", "duplicate", "currency", "scope", "column", "period", "issuer", "filing"]
)
def test_unmatched_or_ambiguous_numerator_cannot_join_revenue(change: str) -> None:
    data = list(facts())
    index = 1
    if change == "missing":
        del data[index]
    elif change == "duplicate":
        data.append(data[index])
    else:
        updates = {
            "currency": {"currency": "USD"},
            "scope": {"statement_scope": "Bireysel"},
            "column": {"context_column": 99},
            "period": {"period_end": date(2026, 9, 30)},
            "issuer": {"issuer_source_path": "/other"},
            "filing": {"source_disclosure_id": 124},
        }
        data[index] = replace(data[index], **updates[change])  # type: ignore[arg-type]
    current = [
        m
        for m in calculate_reported_metrics(tuple(data)).metrics
        if m.name == "operating_margin" and m.context.period_end.year == 2026
    ]
    assert current and all(m.value is None for m in current)


@pytest.mark.parametrize("change", ["filing", "issuer", "window", "currency", "scope"])
def test_prior_year_comparison_never_splices_incompatible_contexts(change: str) -> None:
    updates = {
        "filing": {"source_disclosure_id": 124},
        "issuer": {"issuer_source_path": "/other"},
        "window": {"period_start": date(2025, 4, 1), "period_basis": "quarter"},
        "currency": {"currency": "USD"},
        "scope": {"statement_scope": "Bireysel"},
    }
    data = tuple(replace(f, **updates[change]) if f.period_end.year == 2025 else f for f in facts())  # type: ignore[arg-type]
    result = calculate_reported_metrics(data, descriptive=True)
    assert all(
        c.difference is None and c.reason == "missing_comparable_prior_period"
        for c in result.comparisons
    )


def test_multiple_prior_contexts_are_not_resolved_by_order_or_value() -> None:
    data = facts() + tuple(
        replace(f, context_column=99, source_column_index=99)
        for f in facts()
        if f.period_end.year == 2025
    )
    result = calculate_reported_metrics(data, descriptive=True)
    assert all(c.reason == "ambiguous_comparable_prior_period" for c in result.comparisons)
    assert all(c.difference is None for c in result.comparisons)


def test_quarter_and_ytd_comparisons_are_separate() -> None:
    data = facts() + tuple(
        replace(
            f,
            period_start=date(f.period_end.year, 4, 1),
            period_basis="quarter",
            context_column=f.context_column + 2,
            source_column_index=f.source_column_index + 2,
            context_header=f.context_header.replace("01.01", "01.04").replace(
                "Dönem ", "Dönem 3 Aylık "
            ),
        )
        for f in facts()
    )
    result = calculate_reported_metrics(data, descriptive=True)
    assert len(result.metrics) == 8 and len(result.comparisons) == 4
    assert all(
        c.previous is not None and c.current.period_basis == c.previous.period_basis
        for c in result.comparisons
    )


def test_arithmetic_is_independent_of_ambient_and_process_defaults(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    data = tuple(
        replace(f, value=Decimal(3)) if f.concept == "ifrs-full_Revenue" else f for f in facts()
    )
    expected = calculate_reported_metrics(data, descriptive=True)
    monkeypatch.setattr(DefaultContext, "rounding", ROUND_DOWN)
    monkeypatch.setattr(DefaultContext, "Emax", 1)
    monkeypatch.setitem(DefaultContext.traps, Inexact, True)
    with localcontext() as context:
        context.prec = 2
        assert calculate_reported_metrics(data, descriptive=True) == expected


@pytest.mark.parametrize("value", [Decimal("1E+1000002"), Decimal("1E-1000030")])
def test_out_of_range_margin_is_unavailable_without_losing_other_metrics(value: Decimal) -> None:
    data = tuple(
        replace(f, value=value)
        if f.concept == "ifrs-full_ProfitLossFromOperatingActivities" and f.period_end.year == 2026
        else f
        for f in facts()
    )
    result = calculate_reported_metrics(data, descriptive=True)
    selected = [
        m
        for m in result.metrics
        if m.name == "operating_margin" and m.context.period_end.year == 2026
    ]
    assert len(selected) == 1 and selected[0].value is None
    assert selected[0].reason == "numeric_range_exceeded"
    assert sum(m.value is not None for m in result.metrics) == 3


def test_out_of_range_difference_does_not_erase_valid_margin_values() -> None:
    data = tuple(
        replace(f, value=Decimal(1))
        if f.concept == "ifrs-full_Revenue"
        else replace(
            f, value=Decimal("9E+999999") if f.period_end.year == 2026 else Decimal("-9E+999999")
        )
        if f.concept == "ifrs-full_ProfitLossFromOperatingActivities"
        else f
        for f in facts()
    )
    result = calculate_reported_metrics(data, descriptive=True)
    assert all(m.value is not None for m in result.metrics)
    comparison = next(c for c in result.comparisons if c.name == "operating_margin")
    assert comparison.difference is None and comparison.reason == "numeric_range_exceeded"
    assert next(c for c in result.comparisons if c.name == "net_profit_margin").difference == 0
