"""Source-reported margins and guarded same-filing descriptive differences."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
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

from harns.domain.financials import ReportedFact

CALCULATION_VERSION = "1"
_ROLE = "tbl_general_role_310000"
_REVENUE = "ifrs-full_Revenue"
_NUMERATORS = {
    "operating_margin": "ifrs-full_ProfitLossFromOperatingActivities",
    "net_profit_margin": "ifrs-full_ProfitLoss",
}


@dataclass(frozen=True)
class MetricContext:
    source_disclosure_id: int
    issuer_source_path: str
    reported_local_time: str
    statement_role: str
    statement_scope: str
    currency: str
    period_start: date | None
    period_end: date
    period_basis: str
    context_column: int
    context_header: str
    label: str


@dataclass(frozen=True)
class ReportedMetric:
    name: str
    context: MetricContext
    value: Decimal | None
    inputs: tuple[ReportedFact, ...]
    reason: str | None = None
    unit: str = "fraction"
    point_in_time_eligible: bool = False


@dataclass(frozen=True)
class MetricComparison:
    name: str
    current: MetricContext
    previous: MetricContext | None
    difference: Decimal | None
    reason: str
    unit: str = "fraction_points"
    accounting_comparable: bool = False


@dataclass(frozen=True)
class ReportedMetrics:
    metrics: tuple[ReportedMetric, ...]
    comparisons: tuple[MetricComparison, ...]
    unsupported_metrics: tuple[str, ...] = ("ebitda_margin", "net_debt_to_ebitda")
    warnings: tuple[str, ...] = (
        "source_reported_derived_not_verified_canonical_metrics",
        "publication_revisions_and_historical_eligibility_unverified",
        "accounting_and_inflation_comparability_unverified",
        "operating_profit_is_not_ebitda",
        "ebitda_and_net_debt_definitions_and_inputs_unavailable",
        "no_cross_filing_growth_ytd_subtraction_or_improvement_classification",
        "margin_difference_is_not_relative_percentage_growth",
    )


def _context(fact: ReportedFact) -> MetricContext:
    label = "unknown"
    if fact.context_header.startswith("Cari Dönem "):
        label = "current"
    elif fact.context_header.startswith("Önceki Dönem "):
        label = "previous"
    return MetricContext(
        fact.source_disclosure_id,
        fact.issuer_source_path,
        fact.reported_local_time,
        fact.statement_role,
        fact.statement_scope,
        fact.currency,
        fact.period_start,
        fact.period_end,
        fact.period_basis,
        fact.context_column,
        fact.context_header,
        label,
    )


def _valid_period(context: MetricContext) -> bool:
    start, end = context.period_start, context.period_end
    if start is None or start.year != end.year or context.label == "unknown":
        return False
    window = (start.month, start.day, end.month, end.day)
    if context.period_basis == "quarter":
        return window in {(1, 1, 3, 31), (4, 1, 6, 30), (7, 1, 9, 30), (10, 1, 12, 31)}
    if context.period_basis == "year_to_date":
        return window in {(1, 1, 6, 30), (1, 1, 9, 30)}
    return context.period_basis == "annual" and window == (1, 1, 12, 31)


def _metric(name: str, context: MetricContext, facts: tuple[ReportedFact, ...]) -> ReportedMetric:
    numerator = tuple(f for f in facts if f.concept == _NUMERATORS[name])
    denominator = tuple(f for f in facts if f.concept == _REVENUE)
    inputs = numerator + denominator
    reason = None
    if context.statement_scope != "Konsolide":
        reason = "unsupported_statement_scope"
    elif not _valid_period(context):
        reason = "unsupported_period_context"
    elif not numerator or not denominator:
        reason = "missing_metric_inputs"
    elif len(numerator) != 1 or len(denominator) != 1:
        reason = "ambiguous_metric_inputs"
    elif any(not isinstance(f.value, Decimal) or not f.value.is_finite() for f in inputs):
        reason = "invalid_numeric_input"
    elif denominator[0].value <= 0:
        reason = "nonpositive_revenue"
    value = None
    if reason is None:
        try:
            value = numerator[0].value / denominator[0].value
        except (Overflow, Underflow, InvalidOperation, DivisionByZero):
            reason = "numeric_range_exceeded"
    return ReportedMetric(name, context, value, inputs, reason)


def _matches(current: MetricContext, prior: MetricContext) -> bool:
    assert current.period_start is not None
    if prior.period_start is None:
        return False
    return (
        prior.label == "previous"
        and (
            current.source_disclosure_id,
            current.issuer_source_path,
            current.reported_local_time,
            current.statement_role,
            current.statement_scope,
            current.currency,
            current.period_basis,
        )
        == (
            prior.source_disclosure_id,
            prior.issuer_source_path,
            prior.reported_local_time,
            prior.statement_role,
            prior.statement_scope,
            prior.currency,
            prior.period_basis,
        )
        and current.period_end.year == prior.period_end.year + 1
        and current.period_start.year == prior.period_start.year + 1
        and (
            current.period_start.month,
            current.period_start.day,
            current.period_end.month,
            current.period_end.day,
        )
        == (
            prior.period_start.month,
            prior.period_start.day,
            prior.period_end.month,
            prior.period_end.day,
        )
    )


def calculate_reported_metrics(
    facts: tuple[ReportedFact, ...], *, descriptive: bool = False
) -> ReportedMetrics:
    groups: dict[MetricContext, list[ReportedFact]] = defaultdict(list)
    for fact in facts:
        if fact.statement_role == _ROLE and fact.concept in {_REVENUE, *_NUMERATORS.values()}:
            groups[_context(fact)].append(fact)
    with localcontext(
        Context(
            prec=28,
            rounding=ROUND_HALF_EVEN,
            Emin=-999999,
            Emax=999999,
            capitals=1,
            clamp=0,
            flags=[],
            traps=[InvalidOperation, DivisionByZero, Overflow, Underflow],
        )
    ):
        metrics = tuple(
            _metric(name, context, tuple(group))
            for context, group in groups.items()
            for name in _NUMERATORS
        )
        comparisons = []
        for metric in metrics:
            context = metric.context
            if context.label != "current":
                continue
            previous = [
                candidate
                for candidate in metrics
                if candidate.name == metric.name
                and _valid_period(context)
                and _matches(context, candidate.context)
            ]
            prior_context = previous[0].context if len(previous) == 1 else None
            difference = None
            if not previous:
                reason = "missing_comparable_prior_period"
            elif len(previous) != 1:
                reason = "ambiguous_comparable_prior_period"
            elif metric.value is None or previous[0].value is None:
                reason = "unavailable_metric_inputs"
            elif not descriptive:
                reason = "accounting_comparability_unverified"
            else:
                reason = "descriptive_unverified_accounting_comparability"
                try:
                    difference = metric.value - previous[0].value
                except (Overflow, Underflow, InvalidOperation, DivisionByZero):
                    reason = "numeric_range_exceeded"
            comparisons.append(
                MetricComparison(metric.name, context, prior_context, difference, reason)
            )
    return ReportedMetrics(metrics, tuple(comparisons))
