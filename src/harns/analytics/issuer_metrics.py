"""Ratios from reported issuer measures; observed leverage is kept separately."""

from collections import defaultdict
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

from harns.domain.issuer_metrics import MeasureContext, ReportedMeasure

CALCULATION_VERSION = "1"


@dataclass(frozen=True)
class IssuerMetric:
    name: str
    context: MeasureContext
    source_ref: str
    value: Decimal | None
    unit: str
    inputs: tuple[ReportedMeasure, ...]
    reason: str | None = None
    definition_reconciled: bool = False
    point_in_time_eligible: bool = False


@dataclass(frozen=True)
class IssuerMetrics:
    metrics: tuple[IssuerMetric, ...]
    reported_ratios: tuple[ReportedMeasure, ...]
    warnings: tuple[str, ...] = (
        "transcribed_source_claims_not_automatically_verified",
        "page_references_and_source_authenticity_unverified",
        "publication_revisions_and_historical_vintages_unverified",
        "issuer_definitions_not_independently_reconciled",
        "reported_leverage_denominator_not_inferred_or_endorsed",
        "no_quarter_ytd_annualization_or_cross_source_splice",
    )


def _divide(numerator: Decimal, denominator: Decimal) -> tuple[Decimal | None, str | None]:
    try:
        return numerator / denominator, None
    except (Overflow, Underflow, InvalidOperation, DivisionByZero):
        return None, "numeric_range_exceeded"


def same_measurement_basis(left: MeasureContext, right: MeasureContext) -> bool:
    if not left.accounting_basis or left.accounting_basis != right.accounting_basis:
        return False
    if left.accounting_basis.casefold() in {
        "unknown",
        "undisclosed",
        "unverified",
        "not_disclosed",
        "n/a",
        "-",
    }:
        return False
    if left.measurement_basis != right.measurement_basis or left.measurement_basis is None:
        return False
    if left.measurement_basis == "inflation_adjusted" and left.price_level_date is None:
        return False
    return left.price_level_date == right.price_level_date


def analyze_issuer_measures(measures: tuple[ReportedMeasure, ...]) -> IssuerMetrics:
    groups: dict[tuple[str, MeasureContext], dict[str, list[ReportedMeasure]]] = {}
    trailing: dict[tuple[str, str, str, str, object], list[ReportedMeasure]] = defaultdict(list)
    for measure in measures:
        key = (measure.source_ref, measure.context)
        group = groups.setdefault(key, defaultdict(list))
        group[measure.name].append(measure)
        if measure.name == "issuer_ebitda" and measure.context.period_basis in {
            "annual",
            "trailing_twelve_months",
        }:
            c = measure.context
            trailing[(measure.source_ref, c.issuer_ref, c.scope, c.currency, c.period_end)].append(
                measure
            )
    metrics = []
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
        for (source, context), group in groups.items():
            revenue, ebitda = group.get("revenue", []), group.get("issuer_ebitda", [])
            if revenue or ebitda:
                reason = None
                value = None
                if not revenue or not ebitda:
                    reason = "missing_margin_inputs"
                elif len(revenue) != 1 or len(ebitda) != 1:
                    reason = "ambiguous_margin_inputs"
                elif ebitda[0].definition_ref is None:
                    reason = "ebitda_definition_unavailable"
                elif revenue[0].value <= 0:
                    reason = "nonpositive_revenue"
                else:
                    value, reason = _divide(ebitda[0].value, revenue[0].value)
                metrics.append(
                    IssuerMetric(
                        "issuer_ebitda_margin",
                        context,
                        source,
                        value,
                        "fraction",
                        tuple(ebitda + revenue),
                        reason,
                    )
                )
            debt = group.get("net_debt", [])
            if debt:
                candidates = trailing.get(
                    (
                        source,
                        context.issuer_ref,
                        context.scope,
                        context.currency,
                        context.period_end,
                    ),
                    [],
                )
                compatible = [
                    item for item in candidates if same_measurement_basis(context, item.context)
                ]
                reason = None
                value = None
                if len(debt) != 1:
                    reason = "ambiguous_net_debt"
                elif not candidates:
                    reason = "twelve_month_ebitda_unavailable"
                elif not compatible:
                    reason = "accounting_basis_unverified_or_incompatible"
                elif len(compatible) != 1:
                    reason = "ambiguous_twelve_month_ebitda"
                elif compatible[0].definition_ref is None:
                    reason = "ebitda_definition_unavailable"
                elif compatible[0].value <= 0:
                    reason = "nonpositive_ebitda"
                else:
                    value, reason = _divide(debt[0].value, compatible[0].value)
                metrics.append(
                    IssuerMetric(
                        "net_debt_to_ebitda",
                        context,
                        source,
                        value,
                        "multiple",
                        tuple(debt + compatible),
                        reason,
                    )
                )
    return IssuerMetrics(
        tuple(metrics), tuple(m for m in measures if m.name == "reported_net_debt_to_ebitda")
    )
