"""Same-source prior-year differences without inferred accounting comparability."""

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

from harns.analytics.issuer_metrics import IssuerMetric, same_measurement_basis

CALCULATION_VERSION = "1"


@dataclass(frozen=True)
class IssuerMetricChange:
    current: IssuerMetric
    previous: IssuerMetric | None
    difference: Decimal | None
    unit: str
    reason: str
    accounting_comparable: bool = False
    definition_reconciled: bool = False
    point_in_time_eligible: bool = False


def _window(metric: IssuerMetric, offset: int = 0) -> tuple[object, ...]:
    c = metric.context
    start = c.period_start
    return (
        metric.name,
        metric.source_ref,
        c.issuer_ref,
        c.scope,
        c.currency,
        c.period_basis,
        (start.year + offset, start.month, start.day) if start else None,
        (c.period_end.year + offset, c.period_end.month, c.period_end.day),
    )


def compare_issuer_metrics(
    metrics: tuple[IssuerMetric, ...],
    *,
    descriptive: bool = False,
) -> tuple[IssuerMetricChange, ...]:
    index: dict[tuple[object, ...], list[IssuerMetric]] = defaultdict(list)
    for metric in metrics:
        if metric.name not in {"issuer_ebitda_margin", "net_debt_to_ebitda"}:
            raise ValueError("unsupported issuer comparison metric")
        index[_window(metric)].append(metric)
    changes = []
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
        for current in metrics:
            candidates = index.get(_window(current, -1), [])
            prior = candidates[0] if len(candidates) == 1 else None
            unit = (
                "fraction_points" if current.name == "issuer_ebitda_margin" else "multiple_points"
            )
            input_unit = "fraction" if current.name == "issuer_ebitda_margin" else "multiple"
            difference = None
            if len(index[_window(current)]) != 1:
                reason = "ambiguous_current_window"
            elif not candidates:
                reason = "missing_prior_year_window"
            elif prior is None:
                reason = "ambiguous_prior_year_window"
            elif current.unit != input_unit or prior.unit != input_unit:
                reason = "incompatible_metric_units"
            elif not same_measurement_basis(current.context, prior.context):
                reason = "accounting_basis_unverified_or_incompatible"
            elif any(
                not isinstance(item.value, Decimal) or not item.value.is_finite()
                for item in (current, prior)
            ):
                reason = "unavailable_metric_inputs"
            elif not descriptive:
                reason = "accounting_comparability_unverified"
            else:
                reason = "descriptive_unverified_accounting_comparability"
                assert current.value is not None and prior.value is not None
                try:
                    difference = current.value - prior.value
                except (Overflow, Underflow, InvalidOperation, DivisionByZero):
                    reason = "numeric_range_exceeded"
            changes.append(IssuerMetricChange(current, prior, difference, unit, reason))
    return tuple(changes)
