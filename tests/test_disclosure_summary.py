"""Horizon summaries keep incomplete outcomes outside descriptive denominators."""

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal, localcontext

from harns.analytics import disclosure
from harns.analytics.disclosure import analyze_disclosure_reactions
from tests.test_disclosure import clock, config, event, grid, prices


def test_summary_counts_censoring_and_means_without_zero_filling() -> None:
    assert hasattr(disclosure, "summarize_disclosure_reactions")
    cfg = replace(config(), as_of=clock(date(2026, 9, 8)))
    late = replace(event(), disclosure_id=2, published_at=cfg.as_of, known_at=cfg.as_of)
    result = analyze_disclosure_reactions(prices(), grid(), (event(), late), cfg)
    summaries = disclosure.summarize_disclosure_reactions(result, cfg.horizons)
    short, medium, long = summaries
    assert short.horizon == 1 and short.event_count == 2
    assert short.completed == short.incomplete == 1
    assert short.exclusions == (("incomplete_horizon", 1),)
    assert short.positive_stock_returns == 1
    assert short.positive_benchmark_differences == short.positive_sector_differences == 1
    assert short.mean_stock_return == short.median_stock_return == Decimal(".1")
    assert short.mean_benchmark_difference == short.median_benchmark_difference == Decimal(".05")
    assert short.mean_sector_difference == short.median_sector_difference == Decimal(".05")
    for row in (medium, long):
        assert row.completed == 0 and row.incomplete == 2
        assert (
            row.mean_stock_return
            is row.mean_benchmark_difference
            is row.median_sector_difference
            is None
        )


def test_summary_missing_prices_and_unknown_time_keep_distinct_reasons() -> None:
    assert hasattr(disclosure, "summarize_disclosure_reactions")
    data = prices()
    del data["P1"][date(2026, 9, 8)]
    unknown = replace(event(), disclosure_id=2, known_at=None)
    result = analyze_disclosure_reactions(data, grid(), (event(), unknown), config())
    rows = disclosure.summarize_disclosure_reactions(result, config().horizons)
    assert rows[0].completed == 1 and rows[0].exclusions == (("unknown_disclosure_time", 1),)
    assert rows[1].completed == 0 and rows[1].exclusions == (
        ("missing_price", 1),
        ("unknown_disclosure_time", 1),
    )


def test_summary_nonpositive_returns_and_decimal_context_are_explicit() -> None:
    assert hasattr(disclosure, "summarize_disclosure_reactions")
    result = analyze_disclosure_reactions(prices(), grid(), (event(),), config())
    first = result.events[0]
    losses = tuple(
        replace(
            o,
            stock_return=Decimal("-.2"),
            benchmark_difference=Decimal(0),
            sector_difference=Decimal("-.1"),
        )
        for o in first.outcomes
    )
    flat = tuple(
        replace(
            o,
            stock_return=Decimal(0),
            benchmark_difference=Decimal("-.2"),
            sector_difference=Decimal(0),
        )
        for o in first.outcomes
    )
    result = replace(
        result,
        events=(
            first,
            replace(first, disclosure_id=2, outcomes=losses),
            replace(first, disclosure_id=3, outcomes=flat),
        ),
    )
    expected = disclosure.summarize_disclosure_reactions(result, config().horizons)
    row = expected[0]
    assert row.completed == 3 and row.positive_stock_returns == 1
    assert (
        row.median_stock_return
        == row.median_benchmark_difference
        == row.median_sector_difference
        == 0
    )
    with localcontext() as context:
        context.prec = 3
        assert disclosure.summarize_disclosure_reactions(result, config().horizons) == expected


def test_no_events_retains_requested_horizons_with_unavailable_statistics() -> None:
    assert hasattr(disclosure, "summarize_disclosure_reactions")
    result = analyze_disclosure_reactions(prices(), grid(), (), config())
    rows = disclosure.summarize_disclosure_reactions(result, config().horizons)
    assert tuple(row.horizon for row in rows) == (1, 5, 20)
    assert all(row.event_count == row.completed == row.incomplete == 0 for row in rows)
    assert all(row.mean_stock_return is None and row.exclusions == () for row in rows)


def test_unavailable_numeric_values_never_become_zero_returns() -> None:
    result = analyze_disclosure_reactions(prices(), grid(), (event(),), config())
    first = result.events[0]
    result = replace(
        result,
        events=(
            replace(
                first, outcomes=tuple(replace(item, stock_return=None) for item in first.outcomes)
            ),
        ),
    )
    rows = disclosure.summarize_disclosure_reactions(result, config().horizons)
    assert all(row.completed == 0 and row.mean_stock_return is None for row in rows)
    assert all(row.exclusions == (("unavailable_outcome_values", 1),) for row in rows)


def test_overlap_sensitivity_excludes_shared_endpoints_and_preserves_incomplete_windows() -> None:
    result = analyze_disclosure_reactions(prices(), grid(), (event(),), config())
    first = result.events[0]
    outcome = first.outcomes[0]
    assert outcome.end_session is not None
    end = outcome.end_session
    same_anchor = replace(first, disclosure_id=2)
    shared_endpoint = replace(
        first,
        disclosure_id=3,
        anchor_session=end,
        outcomes=(replace(outcome, end_session=end + timedelta(days=1)),),
    )
    separate_window = replace(
        first,
        disclosure_id=4,
        anchor_session=end + timedelta(days=1),
        outcomes=(
            replace(
                outcome,
                end_session=end + timedelta(days=2),
                stock_return=Decimal("-.1"),
            ),
        ),
    )
    incomplete = replace(
        first,
        disclosure_id=5,
        outcomes=(replace(outcome, reason="missing_price"),),
    )
    result = replace(
        result, events=(separate_window, shared_endpoint, same_anchor, incomplete, first)
    )
    (row,) = disclosure.disclosure_overlap_sensitivity(result, (1,))
    assert row.retained_disclosure_ids == (first.disclosure_id, 4)
    assert row.overlapping_disclosure_ids == (2, 3)
    assert row.all_windows.completed == 4
    assert row.all_windows.exclusions == (("missing_price", 1),)
    assert row.nonoverlapping_windows.completed == 2
    assert row.nonoverlapping_windows.mean_stock_return == Decimal(0)
