"""Authored same-release fundamentals and point-in-time admission boundaries."""

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_UP, Decimal, DefaultContext, Inexact, localcontext

import pytest

from harns.analytics.fundamental_filter import (
    FundamentalEntryConfig,
    FundamentalEntryDecision,
    FundamentalRelease,
    evaluate_fundamental_entries,
)
from harns.domain.issuer_metrics import MeasureContext, ReportedMeasure

NOW = datetime(2026, 2, 2, 15, tzinfo=UTC)


def measures() -> tuple[ReportedMeasure, ...]:
    result = []
    for year, ebitda, debt in ((2025, "200", "400"), (2024, "150", "450")):
        flow = MeasureContext(
            "issuer",
            "consolidated",
            "TRY",
            date(year, 1, 1),
            date(year, 12, 31),
            "annual",
            "IFRS",
            "nominal",
            None,
        )
        stock = replace(flow, period_start=None, period_basis="instant")
        for name, value, context in (
            ("revenue", "1000", flow),
            ("issuer_ebitda", ebitda, flow),
            ("net_debt", debt, stock),
        ):
            result.append(
                ReportedMeasure(
                    name, Decimal(value), "TRY", "a" * 64, 1, context, "a" * 64 + "#page=1"
                )
            )
    return tuple(result)


def config() -> FundamentalEntryConfig:
    return FundamentalEntryConfig(
        "issuer", "consolidated", "TRY", "annual", Decimal(".02"), Decimal("0"), 180
    )


def release() -> FundamentalRelease:
    return FundamentalRelease("release", NOW - timedelta(days=1), measures())


def decision(
    *releases: FundamentalRelease,
    at: datetime = NOW,
    settings: FundamentalEntryConfig | None = None,
    descriptive: bool = True,
) -> FundamentalEntryDecision:
    return evaluate_fundamental_entries(
        releases or (release(),), (at,), settings or config(), descriptive=descriptive
    )[0]


def test_hand_checked_margin_and_leverage_changes_pass() -> None:
    result = decision()
    assert result.status == "pass"
    assert result.margin_change == Decimal(".05")
    assert result.leverage_change == Decimal("-1")
    assert result.period_end == date(2025, 12, 31)
    assert result.release_id == "release"
    assert result.point_in_time_eligible is result.accounting_comparable is False


def test_strict_never_promotes_assumed_availability_or_accounting() -> None:
    result = decision(descriptive=False)
    assert result.status == "unknown"
    assert result.reason == "historical_fundamental_eligibility_unverified"
    assert result.margin_change is result.leverage_change is None


@pytest.mark.parametrize(
    "field,value",
    [
        ("minimum_margin_change", Decimal(".06")),
        ("maximum_leverage_change", Decimal("-2")),
    ],
)
def test_each_declared_threshold_can_reject_entry(field: str, value: Decimal) -> None:
    settings = (
        replace(config(), minimum_margin_change=value)
        if field == "minimum_margin_change"
        else replace(config(), maximum_leverage_change=value)
    )
    assert decision(settings=settings).status == "fail"


def test_threshold_equality_is_admitted() -> None:
    assert (
        decision(
            settings=replace(
                config(),
                minimum_margin_change=Decimal(".05"),
                maximum_leverage_change=Decimal("-1"),
            )
        ).status
        == "pass"
    )


def test_unknown_or_future_availability_cannot_use_quarter_end() -> None:
    for availability in (None, NOW + timedelta(seconds=1)):
        result = decision(replace(release(), assumed_available_at=availability))
        assert result.status == "unknown" and result.reason == "no_available_release"
        assert result.release_id is None and result.margin_change is None


def test_same_instant_availability_and_timezone_equivalence() -> None:
    assert decision(replace(release(), assumed_available_at=NOW)).status == "pass"
    from datetime import timezone

    local = NOW.astimezone(timezone(timedelta(hours=3)))
    assert decision(at=local).margin_change == decision().margin_change


def test_future_release_contents_do_not_change_past_decision() -> None:
    future = FundamentalRelease("future", NOW + timedelta(days=1), ())
    assert decision(release(), future) == decision(release())
    assert decision(future, release()) == decision(release())


def test_latest_incomplete_release_does_not_fall_back() -> None:
    newer = FundamentalRelease("latest", NOW, ())
    result = decision(release(), newer)
    assert result.release_id == "latest" and result.status == "unknown"
    assert result.reason == "missing_required_metrics"


def test_equal_latest_release_times_are_ambiguous() -> None:
    second = replace(release(), release_id="other")
    assert decision(release(), second).reason == "ambiguous_latest_release"


def test_latest_reported_ratio_without_recomputable_inputs_blocks_older_period() -> None:
    latest = ReportedMeasure(
        "reported_net_debt_to_ebitda",
        Decimal("1.5"),
        "multiple",
        "a" * 64,
        1,
        MeasureContext(
            "issuer",
            "consolidated",
            "TRY",
            None,
            date(2026, 3, 31),
            "instant",
            "IFRS",
            "nominal",
            None,
        ),
    )
    cutoff = datetime(2026, 4, 30, tzinfo=UTC)
    partial = FundamentalRelease("partial", cutoff, (*measures(), latest))
    result = decision(partial, at=cutoff)
    assert result.status == "unknown"
    assert result.period_end == date(2026, 3, 31)
    assert result.reason == "missing_required_metrics"
    assert result.margin_change is result.leverage_change is None


def test_duplicate_release_identity_is_invalid() -> None:
    with pytest.raises(ValueError, match="duplicate"):
        decision(release(), release())


def test_staleness_uses_statement_end_not_recent_release_clock() -> None:
    assert decision(at=NOW + timedelta(days=150)).reason == "stale_statement"
    boundary = datetime(2026, 6, 29, 15, tzinfo=UTC)
    assert decision(at=boundary).status == "pass"
    assert decision(at=boundary + timedelta(days=1)).reason == "stale_statement"


def test_missing_latest_metric_does_not_select_older_complete_period() -> None:
    incomplete = replace(
        measures()[0],
        context=replace(
            measures()[0].context, period_start=date(2026, 1, 1), period_end=date(2026, 12, 31)
        ),
    )
    late = datetime(2027, 2, 1, tzinfo=UTC)
    source = FundamentalRelease("newer-period", late, (*measures(), incomplete))
    result = decision(source, at=late)
    assert result.status == "unknown" and result.period_end == date(2026, 12, 31)
    assert result.reason == "missing_required_metrics"


@pytest.mark.parametrize(
    "case",
    [
        "issuer",
        "scope",
        "currency",
        "source",
        "basis",
        "margin_period",
        "missing_prior",
        "duplicate_metric",
    ],
)
def test_incompatible_or_missing_evidence_stays_unknown(case: str) -> None:
    data = list(measures())
    if case in {"issuer", "scope", "currency"}:
        value = {"issuer": "other", "scope": "standalone", "currency": "USD"}[case]
        data = [
            replace(
                item,
                context=replace(
                    item.context,
                    issuer_ref=value if case == "issuer" else item.context.issuer_ref,
                    scope=value if case == "scope" else item.context.scope,
                    currency=value if case == "currency" else item.context.currency,
                ),
                unit=value if case == "currency" else item.unit,
            )
            for item in data
        ]
    elif case == "source":
        data = [
            replace(item, source_ref="b" * 64, definition_ref="b" * 64 + "#page=1")
            if item.name == "net_debt"
            else item
            for item in data
        ]
    elif case == "basis":
        data = [
            replace(item, context=replace(item.context, accounting_basis="other"))
            if item.name == "net_debt"
            else item
            for item in data
        ]
    elif case == "margin_period":
        data = [
            replace(
                item,
                context=replace(
                    item.context,
                    period_start=date(item.context.period_end.year, 10, 1),
                    period_basis="quarter",
                ),
            )
            if item.context.period_basis == "annual"
            else item
            for item in data
        ]
    elif case == "missing_prior":
        data = [item for item in data if item.context.period_end.year == 2025]
    else:
        data.append(data[0])
    result = decision(replace(release(), measures=tuple(data)))
    assert result.status == "unknown"


def test_observations_after_assumed_release_are_excluded() -> None:
    early = datetime(2025, 12, 30, tzinfo=UTC)
    result = decision(replace(release(), assumed_available_at=early))
    assert result.reason == "observation_after_assumed_availability"


def test_decisions_are_chronological_and_input_order_independent() -> None:
    later = NOW + timedelta(days=1)
    result = evaluate_fundamental_entries((release(),), (later, NOW), config(), descriptive=True)
    assert tuple(item.decision_at for item in result) == (NOW, later)
    assert decision(replace(release(), measures=tuple(reversed(measures())))) == decision()


def test_fixed_decimal_context() -> None:
    expected = decision()
    saved = DefaultContext.copy()
    try:
        DefaultContext.prec, DefaultContext.rounding, DefaultContext.Emax = 2, ROUND_UP, 1
        with localcontext() as context:
            context.prec, context.rounding, context.Emax = 2, ROUND_UP, 1
            context.traps[Inexact] = True
            assert decision() == expected
    finally:
        DefaultContext.prec, DefaultContext.rounding, DefaultContext.Emax = (
            saved.prec,
            saved.rounding,
            saved.Emax,
        )
        DefaultContext.traps = saved.traps


@pytest.mark.parametrize(
    "field,value",
    [
        ("minimum_margin_change", Decimal("NaN")),
        ("minimum_margin_change", Decimal("-.1")),
        ("maximum_leverage_change", Decimal(".1")),
        ("max_age_days", True),
        ("max_age_days", 0),
        ("margin_period_basis", "instant"),
    ],
)
def test_invalid_configuration_is_rejected(field: str, value: object) -> None:
    with pytest.raises(ValueError):
        replace(config(), **{field: value})  # type: ignore[arg-type]


def test_naive_clock_and_duplicate_decision_times_are_invalid() -> None:
    with pytest.raises(ValueError):
        decision(at=NOW.replace(tzinfo=None))
    with pytest.raises(ValueError):
        evaluate_fundamental_entries((release(),), (NOW, NOW), config(), descriptive=True)
