"""Authored company-defined measurements, never downloaded financial fixtures."""

from dataclasses import replace
from datetime import date
from decimal import ROUND_DOWN, Decimal, DefaultContext, Inexact, localcontext

import pytest

from harns.analytics.issuer_metrics import analyze_issuer_measures
from harns.domain.issuer_metrics import MeasureContext, ReportedMeasure


def measures() -> tuple[ReportedMeasure, ...]:
    source = "a" * 64
    quarter = MeasureContext(
        "synthetic:issuer",
        "consolidated",
        "TRY",
        date(2026, 4, 1),
        date(2026, 6, 30),
        "quarter",
        "TFRS",
        "inflation_adjusted",
        date(2026, 6, 30),
    )
    trailing = replace(
        quarter, period_start=date(2025, 7, 1), period_basis="trailing_twelve_months"
    )
    instant = replace(quarter, period_start=None, period_basis="instant")
    return (
        ReportedMeasure("revenue", Decimal(100), "TRY", source, 2, quarter),
        ReportedMeasure(
            "issuer_ebitda", Decimal(20), "TRY", source, 2, quarter, source + "#page=2"
        ),
        ReportedMeasure("revenue", Decimal(600), "TRY", source, 3, trailing),
        ReportedMeasure(
            "issuer_ebitda", Decimal(120), "TRY", source, 3, trailing, source + "#page=3"
        ),
        ReportedMeasure("net_debt", Decimal(60), "TRY", source, 4, instant),
        ReportedMeasure(
            "reported_net_debt_to_ebitda", Decimal(".7"), "multiple", source, 4, instant
        ),
    )


def test_independent_margins_and_trailing_leverage_keep_reported_ratio_separate() -> None:
    result = analyze_issuer_measures(measures())
    margins = [m for m in result.metrics if m.name == "issuer_ebitda_margin"]
    leverage = [m for m in result.metrics if m.name == "net_debt_to_ebitda"]
    assert len(margins) == 2 and all(m.value == Decimal(".2") for m in margins)
    assert len(leverage) == 1 and leverage[0].value == Decimal(".5")
    assert leverage[0].unit == "multiple"
    assert result.reported_ratios == (measures()[-1],)
    assert result.reported_ratios[0].value == Decimal(".7")
    assert all(not m.point_in_time_eligible and not m.definition_reconciled for m in result.metrics)
    assert all(m.inputs and m.reason is None for m in result.metrics)


def test_negative_net_debt_is_valid_net_cash_under_the_declared_source_measure() -> None:
    data = tuple(replace(m, value=Decimal(-60)) if m.name == "net_debt" else m for m in measures())
    assert next(
        m for m in analyze_issuer_measures(data).metrics if m.name == "net_debt_to_ebitda"
    ).value == Decimal("-.5")


@pytest.mark.parametrize(
    "basis,start", [("quarter", date(2026, 4, 1)), ("year_to_date", date(2026, 1, 1))]
)
def test_quarter_and_ytd_ebitda_are_never_annualized(basis: str, start: date) -> None:
    data = tuple(
        replace(m, context=replace(m.context, period_basis=basis, period_start=start))
        if m.context.period_basis == "trailing_twelve_months"
        else m
        for m in measures()
    )
    ratio = next(m for m in analyze_issuer_measures(data).metrics if m.name == "net_debt_to_ebitda")
    assert ratio.value is None and ratio.reason == "twelve_month_ebitda_unavailable"


@pytest.mark.parametrize(
    "change",
    [
        "source",
        "issuer",
        "scope",
        "currency",
        "end",
        "accounting",
        "measurement",
        "price_level",
        "unknown_accounting",
    ],
)
def test_incompatible_debt_and_ebitda_contexts_cannot_be_joined(change: str) -> None:
    data = list(measures())
    debt = data[4]
    updates = {
        "issuer": {"issuer_ref": "other:issuer"},
        "scope": {"scope": "standalone"},
        "currency": {"currency": "USD"},
        "end": {"period_end": date(2026, 9, 30)},
        "accounting": {"accounting_basis": "OTHER"},
        "measurement": {"measurement_basis": None},
        "price_level": {"price_level_date": date(2026, 9, 30)},
        "unknown_accounting": {"accounting_basis": None},
    }
    if change == "source":
        debt = replace(debt, source_ref="b" * 64)
    else:
        debt = replace(
            debt,
            context=replace(debt.context, **updates[change]),  # type: ignore[arg-type]
            unit="USD" if change == "currency" else debt.unit,
        )
    data[4] = debt
    ratio = next(
        m for m in analyze_issuer_measures(tuple(data)).metrics if m.name == "net_debt_to_ebitda"
    )
    assert ratio.value is None and ratio.reason is not None


@pytest.mark.parametrize(
    "change", ["missing_revenue", "duplicate_revenue", "missing_definition", "duplicate_trailing"]
)
def test_missing_or_ambiguous_inputs_keep_reasons(change: str) -> None:
    data = list(measures())
    if change == "missing_revenue":
        del data[0]
    elif change == "duplicate_revenue":
        data.append(data[0])
    elif change == "missing_definition":
        data[1] = replace(data[1], definition_ref=None)
    else:
        data.append(data[3])
    result = analyze_issuer_measures(tuple(data))
    if change == "duplicate_trailing":
        ratio = next(m for m in result.metrics if m.name == "net_debt_to_ebitda")
    else:
        ratio = next(
            m
            for m in result.metrics
            if m.name == "issuer_ebitda_margin" and m.context.period_basis == "quarter"
        )
    assert ratio.value is None and ratio.reason is not None


def test_loss_ebitda_is_a_margin_but_not_a_positive_leverage_denominator() -> None:
    data = tuple(replace(m, value=-m.value) if m.name == "issuer_ebitda" else m for m in measures())
    result = analyze_issuer_measures(data)
    assert all(
        m.value == Decimal("-.2") for m in result.metrics if m.name == "issuer_ebitda_margin"
    )
    leverage = next(m for m in result.metrics if m.name == "net_debt_to_ebitda")
    assert leverage.value is None and leverage.reason == "nonpositive_ebitda"


def test_full_annual_ebitda_is_a_twelve_month_denominator_at_year_end() -> None:
    data = tuple(
        replace(
            m,
            context=replace(
                m.context,
                period_start=None if m.context.period_basis == "instant" else date(2025, 1, 1),
                period_end=date(2025, 12, 31),
                period_basis="instant" if m.context.period_basis == "instant" else "annual",
                price_level_date=date(2025, 12, 31),
            ),
        )
        for m in measures()[2:]
    )
    assert next(
        m for m in analyze_issuer_measures(data).metrics if m.name == "net_debt_to_ebitda"
    ).value == Decimal(".5")


def test_explicit_matching_nominal_basis_does_not_require_a_price_level_date() -> None:
    data = tuple(
        replace(m, context=replace(m.context, measurement_basis="nominal", price_level_date=None))
        for m in measures()
    )
    assert next(
        m for m in analyze_issuer_measures(data).metrics if m.name == "net_debt_to_ebitda"
    ).value == Decimal(".5")


@pytest.mark.parametrize("value", [Decimal("NaN"), Decimal("Infinity")])
def test_nonfinite_reported_values_are_rejected(value: Decimal) -> None:
    with pytest.raises(ValueError, match="finite"):
        replace(measures()[0], value=value)


@pytest.mark.parametrize(
    "basis,start,end",
    [
        ("instant", date(2026, 1, 1), date(2026, 6, 30)),
        ("quarter", date(2026, 1, 1), date(2026, 6, 30)),
        ("trailing_twelve_months", date(2026, 1, 1), date(2026, 6, 30)),
    ],
)
def test_invalid_declared_periods_are_rejected(basis: str, start: date, end: date) -> None:
    with pytest.raises(ValueError, match="period"):
        replace(measures()[0].context, period_basis=basis, period_start=start, period_end=end)


def test_decimal_settings_and_range_failures_are_isolated(monkeypatch: pytest.MonkeyPatch) -> None:
    data = tuple(replace(m, value=Decimal(3)) if m.name == "revenue" else m for m in measures())
    expected = analyze_issuer_measures(data)
    monkeypatch.setattr(DefaultContext, "rounding", ROUND_DOWN)
    monkeypatch.setitem(DefaultContext.traps, Inexact, True)
    with localcontext() as context:
        context.prec = 2
        assert analyze_issuer_measures(data) == expected
    extreme = tuple(
        replace(m, value=Decimal("1E+1000002"))
        if m.name == "issuer_ebitda" and m.context.period_basis == "quarter"
        else m
        for m in measures()
    )
    result = analyze_issuer_measures(extreme)
    assert any(m.reason == "numeric_range_exceeded" for m in result.metrics)
    assert next(m for m in result.metrics if m.name == "net_debt_to_ebitda").value == Decimal(".5")


@pytest.mark.parametrize("basis", ["unknown", "undisclosed", "UNVERIFIED", "n/a", "-"])
def test_explicit_unknown_accounting_markers_do_not_allow_leverage(basis: str) -> None:
    data = tuple(replace(m, context=replace(m.context, accounting_basis=basis)) for m in measures())
    leverage = next(
        m for m in analyze_issuer_measures(data).metrics if m.name == "net_debt_to_ebitda"
    )
    assert leverage.value is None
    assert leverage.reason == "accounting_basis_unverified_or_incompatible"
