"""Causal admission from declared issuer releases, without eligibility certification."""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from harns.analytics.issuer_changes import compare_issuer_metrics
from harns.analytics.issuer_metrics import analyze_issuer_measures, same_measurement_basis
from harns.domain.issuer_metrics import ReportedMeasure
from harns.domain.reference import code, instant, text


@dataclass(frozen=True)
class FundamentalEntryConfig:
    issuer_ref: str
    scope: str
    currency: str
    margin_period_basis: str
    minimum_margin_change: Decimal
    maximum_leverage_change: Decimal
    max_age_days: int

    def __post_init__(self) -> None:
        text(self.issuer_ref, "issuer_ref")
        text(self.scope, "scope")
        code(self.currency, "currency")
        if self.margin_period_basis not in {
            "quarter",
            "year_to_date",
            "annual",
            "trailing_twelve_months",
        }:
            raise ValueError("unsupported margin period basis")
        for value in (self.minimum_margin_change, self.maximum_leverage_change):
            if not isinstance(value, Decimal) or not value.is_finite():
                raise ValueError("fundamental thresholds require finite Decimals")
        if self.minimum_margin_change < 0 or self.maximum_leverage_change > 0:
            raise ValueError(
                "admission requires nonnegative margin and nonpositive leverage thresholds"
            )
        if type(self.max_age_days) is not int or self.max_age_days <= 0:
            raise ValueError("maximum statement age must be a positive integer")


@dataclass(frozen=True)
class FundamentalRelease:
    release_id: str
    assumed_available_at: datetime | None
    measures: tuple[ReportedMeasure, ...]

    def __post_init__(self) -> None:
        text(self.release_id, "release_id")
        if self.assumed_available_at is not None:
            instant(self.assumed_available_at)
        if not isinstance(self.measures, tuple) or any(
            not isinstance(item, ReportedMeasure) for item in self.measures
        ):
            raise ValueError("release measures require an immutable typed tuple")


@dataclass(frozen=True)
class FundamentalEntryDecision:
    decision_at: datetime
    status: str
    reason: str
    release_id: str | None = None
    assumed_available_at: datetime | None = None
    period_end: date | None = None
    margin_change: Decimal | None = None
    leverage_change: Decimal | None = None
    margin_reason: str | None = None
    leverage_reason: str | None = None
    point_in_time_eligible: bool = False
    accounting_comparable: bool = False
    warnings: tuple[str, ...] = (
        "explicit_availability_assumption_not_verified_publication",
        "transcription_identity_definitions_and_accounting_comparability_unverified",
        "prior_year_changes_not_sequential_quarter_growth_or_causal_evidence",
        "experimental_entry_rule_not_investment_advice",
    )


def evaluate_fundamental_entries(
    releases: tuple[FundamentalRelease, ...],
    decision_times: tuple[datetime, ...],
    config: FundamentalEntryConfig,
    *,
    descriptive: bool = False,
) -> tuple[FundamentalEntryDecision, ...]:
    """Select only already-available releases and recompute guarded same-source changes."""
    if len({item.release_id for item in releases}) != len(releases):
        raise ValueError("duplicate release identity")
    for point in decision_times:
        instant(point)
    if len(set(decision_times)) != len(decision_times):
        raise ValueError("duplicate decision instant")
    return tuple(
        _evaluate(releases, point, config, descriptive=descriptive)
        for point in sorted(decision_times)
    )


def _evaluate(
    releases: tuple[FundamentalRelease, ...],
    point: datetime,
    config: FundamentalEntryConfig,
    *,
    descriptive: bool,
) -> FundamentalEntryDecision:
    if not descriptive:
        return FundamentalEntryDecision(
            point, "unknown", "historical_fundamental_eligibility_unverified"
        )
    available = [
        item
        for item in releases
        if item.assumed_available_at is not None and item.assumed_available_at <= point
    ]
    if not available:
        return FundamentalEntryDecision(point, "unknown", "no_available_release")
    latest = max(
        item.assumed_available_at for item in available if item.assumed_available_at is not None
    )
    selected = [item for item in available if item.assumed_available_at == latest]
    if len(selected) != 1:
        return FundamentalEntryDecision(point, "unknown", "ambiguous_latest_release")
    release = selected[0]
    measures = tuple(
        item
        for item in release.measures
        if (item.context.issuer_ref, item.context.scope, item.context.currency)
        == (config.issuer_ref, config.scope, config.currency)
    )
    if any(
        day is not None and day > latest.date()
        for item in measures
        for day in (item.context.period_end, item.context.price_level_date)
    ):
        return FundamentalEntryDecision(
            point,
            "unknown",
            "observation_after_assumed_availability",
            release_id=release.release_id,
            assumed_available_at=latest,
        )
    changes = compare_issuer_metrics(analyze_issuer_measures(measures).metrics, descriptive=True)
    if not measures:
        return FundamentalEntryDecision(
            point,
            "unknown",
            "missing_required_metrics",
            release_id=release.release_id,
            assumed_available_at=latest,
        )
    end = max(item.context.period_end for item in measures)
    age = (point.astimezone(latest.tzinfo).date() - end).days
    if age > config.max_age_days:
        return FundamentalEntryDecision(
            point,
            "unknown",
            "stale_statement",
            period_end=end,
            release_id=release.release_id,
            assumed_available_at=latest,
        )
    margins = [
        item
        for item in changes
        if item.current.context.period_end == end
        and item.current.name == "issuer_ebitda_margin"
        and item.current.context.period_basis == config.margin_period_basis
    ]
    leverage = [
        item
        for item in changes
        if item.current.context.period_end == end and item.current.name == "net_debt_to_ebitda"
    ]
    if len(margins) != 1 or len(leverage) != 1:
        return FundamentalEntryDecision(
            point,
            "unknown",
            "missing_required_metrics",
            period_end=end,
            release_id=release.release_id,
            assumed_available_at=latest,
        )
    margin, debt = margins[0], leverage[0]
    if margin.current.source_ref != debt.current.source_ref or not same_measurement_basis(
        margin.current.context, debt.current.context
    ):
        return FundamentalEntryDecision(
            point,
            "unknown",
            "incompatible_required_metric_basis",
            period_end=end,
            release_id=release.release_id,
            assumed_available_at=latest,
        )
    if margin.difference is None or debt.difference is None:
        return FundamentalEntryDecision(
            point,
            "unknown",
            "unavailable_required_changes",
            period_end=end,
            margin_reason=margin.reason,
            leverage_reason=debt.reason,
            release_id=release.release_id,
            assumed_available_at=latest,
        )
    passed = (
        margin.difference >= config.minimum_margin_change
        and debt.difference <= config.maximum_leverage_change
    )
    return FundamentalEntryDecision(
        point,
        "pass" if passed else "fail",
        "thresholds_satisfied" if passed else "thresholds_not_satisfied",
        period_end=end,
        margin_change=margin.difference,
        leverage_change=debt.difference,
        margin_reason=margin.reason,
        leverage_reason=debt.reason,
        release_id=release.release_id,
        assumed_available_at=latest,
    )
