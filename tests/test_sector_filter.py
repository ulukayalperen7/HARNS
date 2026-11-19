"""Authored relative-entry predicates require complete selected peer coverage."""

from dataclasses import FrozenInstanceError, replace
from datetime import date, timedelta
from decimal import ROUND_UP, Decimal, DefaultContext, Inexact, localcontext

import pytest

from harns.analytics.sector_filter import SectorEntryConfig, evaluate_sector_entries


def fixture() -> tuple[tuple[date, ...], dict[date, Decimal], dict[str, dict[date, Decimal]]]:
    days = tuple(date(2026, 1, 5) + timedelta(days=i) for i in range(4))
    target = dict(zip(days, map(Decimal, (100, 100, 101, 103)), strict=True))
    peers = {"P": dict(zip(days, map(Decimal, (100, 105, 110, 111)), strict=True))}
    return days, target, peers


@pytest.mark.parametrize(
    "target_end,status,gap",
    [(101, "pass", "-0.09"), (106, "fail", "-0.04"), (105, "pass", "-0.05")],
)
def test_authored_positive_strength_lag_predicate(target_end: int, status: str, gap: str) -> None:
    days, target, peers = fixture()
    target[days[2]] = Decimal(target_end)
    result = evaluate_sector_entries(
        target, peers, days, (days[2],), days[-1], SectorEntryConfig(2, Decimal("0.05"))
    )[0]
    assert result.status == status and result.lag_gap == Decimal(gap)
    assert result.peer_median_return == Decimal("0.1")
    assert result.selected_peer_count == 1
    assert result.target_return == Decimal(target_end - 100) / 100
    assert result.peers[0].return_fraction == Decimal("0.1")
    assert "single_observed_peer_not_sector_wide_confirmation" in result.warnings


def test_falling_or_flat_peer_group_cannot_pass_even_with_sufficient_lag() -> None:
    days, target, peers = fixture()
    target[days[2]] = Decimal(80)
    for peer_end in (90, 100):
        peers["P"][days[2]] = Decimal(peer_end)
        result = evaluate_sector_entries(
            target, peers, days, (days[2],), days[-1], SectorEntryConfig(2, Decimal("0.05"))
        )[0]
        assert result.status == "fail" and result.reason == "nonpositive_peer_median"


@pytest.mark.parametrize("missing_series", ["target", "peer"])
def test_missing_intermediate_session_prevents_endpoint_bridging(missing_series: str) -> None:
    days, target, peers = fixture()
    del (target if missing_series == "target" else peers["P"])[days[1]]
    result = evaluate_sector_entries(
        target, peers, days, (days[2],), days[-1], SectorEntryConfig(2, Decimal("0.05"))
    )[0]
    assert result.status == "unknown" and result.lag_gap is None
    if missing_series == "target":
        assert result.target_return is None and result.target_missing_sessions == (days[1],)
    else:
        assert result.peer_median_return is None
        assert result.peers[0].return_fraction is None
        assert result.peers[0].missing_sessions == (days[1],)
        assert result.peers[0].observed_session_count == 2


def test_every_selected_peer_is_retained_when_one_is_missing() -> None:
    days, target, peers = fixture()
    peers["Q"] = {days[0]: Decimal(100), days[2]: Decimal(120)}
    result = evaluate_sector_entries(
        target, peers, days, (days[2],), days[-1], SectorEntryConfig(2, Decimal("0.05"))
    )[0]
    assert result.status == "unknown" and result.reason == "missing_peer_history"
    assert result.selected_peer_count == 2 and [peer.peer_id for peer in result.peers] == ["P", "Q"]
    assert result.peers[0].complete and not result.peers[1].complete
    assert result.peer_median_return is None


def test_insufficient_grid_history_and_empty_cohort_have_explicit_unknown_reasons() -> None:
    days, target, peers = fixture()
    results = evaluate_sector_entries(
        target, peers, days, (days[0], days[1]), days[-1], SectorEntryConfig(2, Decimal("0.05"))
    )
    assert [result.reason for result in results] == ["insufficient_history", "insufficient_history"]
    assert all(result.status == "unknown" and result.target_return is None for result in results)
    result = evaluate_sector_entries(
        target, {}, days, (days[2],), days[-1], SectorEntryConfig(2, Decimal("0.05"))
    )[0]
    assert result.status == "unknown" and result.reason == "no_within_cohort_peer"
    assert result.selected_peer_count == 0 and result.peers == ()


def test_single_session_grid_does_not_invent_prior_observation() -> None:
    day = date(2026, 1, 5)
    result = evaluate_sector_entries(
        {day: Decimal(100)},
        {"P": {day: Decimal(110)}},
        (day,),
        (day,),
        day,
        SectorEntryConfig(1, Decimal("0.05")),
    )[0]
    assert result.status == "unknown" and result.reason == "insufficient_history"
    assert result.peers[0].expected_session_count == 2


def test_peer_median_and_decision_order_are_deterministic_under_input_permutations() -> None:
    days, target, peers = fixture()
    peers["A"] = dict(zip(days, map(Decimal, (100, 100, 120, 130)), strict=True))
    config = SectorEntryConfig(2, Decimal("0.05"))
    before = evaluate_sector_entries(target, peers, days, (days[3], days[2]), days[-1], config)
    after = evaluate_sector_entries(
        dict(reversed(tuple(target.items()))),
        dict(reversed(tuple(peers.items()))),
        days,
        (days[2], days[3]),
        days[-1],
        config,
    )
    assert before == after
    assert before[0].peer_median_return == Decimal("0.15")
    assert before[0].lag_gap == Decimal("-0.14")
    assert [peer.peer_id for peer in before[0].peers] == ["A", "P"]
    with pytest.raises(FrozenInstanceError):
        before[0].reason = "changed"  # type: ignore[misc]


def test_future_values_are_ignored_before_validation_and_future_decisions_omitted() -> None:
    days, target, peers = fixture()
    config = SectorEntryConfig(2, Decimal("0.05"))
    expected = evaluate_sector_entries(target, peers, days, (days[2],), days[2], config)
    target[days[3]] = Decimal("NaN")
    peers["P"][days[3]] = object()  # type: ignore[assignment]
    target[days[3] + timedelta(days=5)] = Decimal(-100)
    assert (
        evaluate_sector_entries(target, peers, days, (days[2], days[3]), days[2], config)
        == expected
    )


@pytest.mark.parametrize(
    "change",
    [
        {"lookback": 0},
        {"lookback": True},
        {"minimum_lag": Decimal(-1)},
        {"minimum_lag": Decimal("NaN")},
        {"minimum_lag": 0.05},
    ],
)
def test_invalid_config_rejected(change: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        replace(SectorEntryConfig(2, Decimal("0.05")), **change)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "value", [Decimal(0), Decimal(-1), Decimal("NaN"), Decimal("Infinity"), 100]
)
def test_invalid_nonfuture_levels_rejected(value: Decimal) -> None:
    days, target, peers = fixture()
    peers["P"][days[0]] = value
    with pytest.raises(ValueError):
        evaluate_sector_entries(
            target, peers, days, (days[2],), days[-1], SectorEntryConfig(2, Decimal("0.05"))
        )


def test_invalid_grid_decision_and_nonfuture_unscheduled_keys_rejected() -> None:
    days, target, peers = fixture()
    config = SectorEntryConfig(2, Decimal("0.05"))
    for grid, decisions in (
        (days[::-1], (days[2],)),
        (days + (days[-1],), (days[2],)),
        (days, (days[2], days[2])),
        (days, (days[0] - timedelta(days=1),)),
    ):
        with pytest.raises(ValueError):
            evaluate_sector_entries(target, peers, grid, decisions, days[-1], config)
    target[days[0] - timedelta(days=1)] = Decimal(100)
    with pytest.raises(ValueError):
        evaluate_sector_entries(target, peers, days, (days[2],), days[-1], config)


def test_fixed_context_ignores_ambient_and_default_arithmetic_changes() -> None:
    days, target, peers = fixture()
    target[days[0]], peers["P"][days[0]] = Decimal(99), Decimal(97)
    config = SectorEntryConfig(2, Decimal("0.05"))
    expected = evaluate_sector_entries(target, peers, days, (days[2],), days[-1], config)
    saved = DefaultContext.copy()
    try:
        DefaultContext.prec, DefaultContext.rounding, DefaultContext.Emax = 2, ROUND_UP, 1
        DefaultContext.clear_traps()
        with localcontext() as context:
            context.prec, context.rounding, context.Emax = 2, ROUND_UP, 1
            context.traps[Inexact] = True
            assert (
                evaluate_sector_entries(target, peers, days, (days[2],), days[-1], config)
                == expected
            )
    finally:
        DefaultContext.prec, DefaultContext.rounding, DefaultContext.Emax = (
            saved.prec,
            saved.rounding,
            saved.Emax,
        )
        DefaultContext.traps = saved.traps


def test_unsupported_decimal_range_raises_controlled_validation_error() -> None:
    days, target, peers = fixture()
    target[days[0]], target[days[2]] = Decimal("1e-999999"), Decimal("1e999999")
    with pytest.raises(ValueError, match="arithmetic range"):
        evaluate_sector_entries(
            target, peers, days, (days[2],), days[-1], SectorEntryConfig(2, Decimal("0.05"))
        )
