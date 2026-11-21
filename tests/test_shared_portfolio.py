from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal, localcontext
from uuid import UUID

import pytest

from harns.analytics.order_risk import PortfolioBuy, PortfolioOrder, SharedOrderRiskPolicy
from harns.analytics.shared_portfolio import run_shared_portfolio
from harns.domain.prices import BASIS, PriceBar
from harns.domain.strategies import DailyBacktestConfig

A, B = UUID(int=1), UUID(int=2)
DAYS = tuple(date(2026, 1, 5) + timedelta(days=offset) for offset in range(3))
CONFIG = DailyBacktestConfig(DAYS[0], DAYS[-1], Decimal(1000), Decimal(0), Decimal(0), None)
POLICY = SharedOrderRiskPolicy(2, Decimal(1))


def prices() -> dict[UUID, dict[date, PriceBar]]:
    return {
        instrument: {
            day: PriceBar(
                instrument,
                day,
                None,
                "Europe/Istanbul",
                Decimal(100),
                Decimal(100),
                Decimal(100),
                Decimal(100),
                None,
                "TRY",
                "shares",
                BASIS,
            )
            for day in DAYS
        }
        for instrument in (A, B)
    }


def test_simultaneous_buys_use_one_pool_and_canonical_priority() -> None:
    bars = prices()
    orders = (PortfolioBuy(B, DAYS[0], 4), PortfolioBuy(A, DAYS[0], 6))
    result = run_shared_portfolio(bars, orders, DAYS, CONFIG, POLICY)
    assert result == run_shared_portfolio(
        dict(reversed(tuple(bars.items()))), orders[::-1], DAYS, CONFIG, POLICY
    )
    assert [decision.order.instrument_id for decision in result.decisions] == [A, B]
    assert [decision.available_cash for decision in result.decisions] == [1000, 400]
    assert [(decision.status, decision.reason) for decision in result.decisions] == [
        ("accepted", "within_limits"),
        ("accepted", "within_limits"),
    ]
    assert [execution.session_date for execution in result.executions] == [DAYS[1], DAYS[1]]
    assert [execution.fill.quantity for execution in result.executions if execution.fill] == [6, 4]
    assert [(mark.cash, mark.position_count, mark.equity) for mark in result.equity] == [
        (Decimal(1000), 0, Decimal(1000)),
        (Decimal(0), 2, Decimal(1000)),
        (Decimal(0), 2, Decimal(1000)),
    ]


def test_cash_includes_costs_and_rejected_buy_is_never_resized() -> None:
    config = replace(CONFIG, commission_bps=Decimal(100), slippage_bps=Decimal(100))
    orders = (PortfolioBuy(A, DAYS[0], 6), PortfolioBuy(B, DAYS[0], 4))
    result = run_shared_portfolio(prices(), orders, DAYS, config, POLICY)
    first, second = result.decisions
    assert first.estimated_debit == Decimal("612.06")
    assert first.status == "accepted"
    assert second.available_cash == Decimal("387.94")
    assert second.estimated_debit == Decimal("408.04")
    assert second.reason == "insufficient_cash" and second.status == "rejected"
    assert len(result.executions) == 1
    assert result.equity[-1].cash == Decimal("387.94")


def test_position_count_and_concentration_limits_are_inclusive() -> None:
    orders = (PortfolioBuy(A, DAYS[0], 6), PortfolioBuy(B, DAYS[0], 4))
    result = run_shared_portfolio(
        prices(), orders, DAYS, CONFIG, SharedOrderRiskPolicy(1, Decimal("0.6"))
    )
    first, second = result.decisions
    assert first.status == "accepted" and first.projected_largest_fraction == Decimal("0.6")
    assert second.reason == "max_open_positions"
    assert second.projected_position_count == 2
    result = run_shared_portfolio(
        prices(), orders, DAYS, CONFIG, SharedOrderRiskPolicy(2, Decimal("0.5"))
    )
    assert [decision.reason for decision in result.decisions] == [
        "max_position_fraction",
        "within_limits",
    ]


def test_held_positions_count_and_are_revalued_at_the_decision_close() -> None:
    bars = prices()
    bars[A][DAYS[1]] = replace(bars[A][DAYS[1]], high=Decimal(200), close=Decimal(200))
    orders = (PortfolioBuy(A, DAYS[0], 5), PortfolioBuy(A, DAYS[1], 1), PortfolioBuy(B, DAYS[1], 1))
    result = run_shared_portfolio(
        bars, orders, DAYS, CONFIG, SharedOrderRiskPolicy(2, Decimal("0.5"))
    )
    assert [decision.reason for decision in result.decisions] == [
        "within_limits",
        "position_open",
        "max_position_fraction",
    ]
    assert result.decisions[-1].projected_largest_fraction == Decimal(2) / Decimal(3)


def test_later_candidate_costs_cannot_push_a_reserved_position_over_limit() -> None:
    config = replace(CONFIG, initial_cash=Decimal(1005), commission_bps=Decimal(100))
    orders = (PortfolioBuy(A, DAYS[0], 5), PortfolioBuy(B, DAYS[0], 1))
    result = run_shared_portfolio(
        prices(), orders, DAYS, config, SharedOrderRiskPolicy(2, Decimal("0.5"))
    )
    first, second = result.decisions
    assert first.status == "accepted" and first.projected_largest_fraction == Decimal("0.5")
    assert second.reason == "max_position_fraction"
    assert second.projected_largest_fraction == Decimal(500) / Decimal(999)


def test_next_open_changes_execution_only_without_promoting_rejected_buy() -> None:
    orders = (PortfolioBuy(A, DAYS[0], 10), PortfolioBuy(B, DAYS[0], 1))
    bars = prices()
    flat = run_shared_portfolio(bars, orders, DAYS, CONFIG, POLICY)
    bars[A][DAYS[1]] = replace(bars[A][DAYS[1]], open=Decimal(120), high=Decimal(120))
    gap = run_shared_portfolio(bars, orders, DAYS, CONFIG, POLICY)
    assert gap.decisions == flat.decisions
    assert len(gap.executions) == 1
    assert gap.executions[0].reason == "open_exceeds_reservation"
    assert gap.executions[0].fill is None
    assert gap.equity[-1].cash == 1000
    bars[A][DAYS[1]] = replace(bars[A][DAYS[1]], open=Decimal(80), low=Decimal(80))
    cheaper = run_shared_portfolio(bars, orders, DAYS, CONFIG, POLICY)
    assert cheaper.decisions == flat.decisions
    assert cheaper.equity[-1].cash == 200
    assert len(cheaper.executions) == 1


def test_missing_decision_prices_yield_unknown_without_a_partial_batch() -> None:
    bars = prices()
    del bars[B][DAYS[0]]
    orders = (PortfolioBuy(A, DAYS[0], 1), PortfolioBuy(B, DAYS[0], 1))
    result = run_shared_portfolio(bars, orders, DAYS, CONFIG, POLICY)
    assert result.status == "incomplete"
    assert result.missing_prices == ((DAYS[0], B),)
    assert [(decision.status, decision.reason) for decision in result.decisions] == [
        ("unknown", "missing_session_price"),
        ("unknown", "missing_session_price"),
    ]
    assert result.equity == ()
    assert result.executions == ()
    assert result.final_equity is None


def test_missing_execution_price_keeps_prior_decision_but_withholds_execution() -> None:
    bars = prices()
    orders = (PortfolioBuy(A, DAYS[0], 1), PortfolioBuy(B, DAYS[1], 1))
    expected = run_shared_portfolio(bars, orders, DAYS, CONFIG, POLICY)
    del bars[A][DAYS[1]]
    result = run_shared_portfolio(bars, orders, DAYS, CONFIG, POLICY)
    assert result.decisions[0] == expected.decisions[0]
    assert result.decisions[1].status == "unknown"
    assert result.executions[0].status == "unknown" and result.executions[0].fill is None
    assert result.final_equity is None
    assert [mark.session_date for mark in result.equity] == [DAYS[0]]


def test_duplicate_same_instrument_makes_the_whole_close_batch_unknown() -> None:
    orders = (
        PortfolioBuy(A, DAYS[0], 4),
        PortfolioBuy(B, DAYS[0], 1),
        PortfolioBuy(A, DAYS[0], 10),
        PortfolioBuy(B, DAYS[1], 1),
    )
    result = run_shared_portfolio(prices(), orders, DAYS, CONFIG, POLICY)
    assert result == run_shared_portfolio(prices(), orders[::-1], DAYS, CONFIG, POLICY)
    assert result.status == "incomplete" and result.final_equity is None
    assert len(result.decisions) == 4
    assert all(
        (decision.status, decision.reason) == ("unknown", "ambiguous_order_sequence")
        for decision in result.decisions[:3]
    )
    assert result.decisions[-1].status == "unknown"
    assert result.decisions[-1].reason == "portfolio_state_unavailable"
    assert result.executions == ()


def test_terminal_acceptance_stays_pending_and_does_not_debit_cash() -> None:
    result = run_shared_portfolio(prices(), (PortfolioBuy(B, DAYS[-1], 1),), DAYS, CONFIG, POLICY)
    assert result.decisions[0].status == "accepted"
    assert result.executions[0].status == "pending"
    assert result.executions[0].session_date is None
    assert result.final_equity == result.equity[-1].cash == 1000


def test_incompatible_price_semantics_are_rejected() -> None:
    bars = prices()
    bars[B][DAYS[0]] = replace(bars[B][DAYS[0]], currency="USD")
    with pytest.raises(ValueError, match="compatible"):
        run_shared_portfolio(bars, (), DAYS, CONFIG, POLICY)


@pytest.mark.parametrize("gap,expected", [(True, 80), (False, 90)])
def test_protective_stop_precedes_signal_exit_only_on_gap(gap: bool, expected: int) -> None:
    bars = prices()
    day = DAYS[-1] if gap else DAYS[1]
    bars[A][day] = replace(bars[A][day], open=Decimal(80 if gap else 100), low=Decimal(75))
    result = run_shared_portfolio(
        bars,
        (PortfolioBuy(A, DAYS[0], 2), PortfolioOrder(A, DAYS[1], 2, "sell")),
        DAYS,
        replace(CONFIG, stop_loss_fraction=Decimal(".1")),
        POLICY,
    )
    assert result.final_equity == 800 + 2 * expected
    assert result.executions[1].reason == ("stop_gap" if gap else "stop")
    if gap:
        assert result.executions[2].reason == "position_closed_by_stop"
    else:
        assert result.decisions[-1].reason == "insufficient_position"


def test_partial_buy_and_exit_use_actual_quantity() -> None:
    bars = prices()
    bars[A][DAYS[1]] = replace(bars[A][DAYS[1]], open=Decimal(120), high=Decimal(120))
    result = run_shared_portfolio(
        bars,
        (PortfolioBuy(A, DAYS[0], 5), PortfolioOrder(A, DAYS[1], 5, "sell")),
        DAYS,
        CONFIG,
        replace(POLICY, allow_partial=True),
    )
    assert [(e.status, e.fill.quantity) for e in result.executions if e.fill] == [
        ("partial", 4),
        ("partial", 4),
    ]
    assert result.final_equity == result.equity[-1].cash == 920


def test_concentration_is_checked_without_new_signals() -> None:
    bars = prices()
    bars[A][DAYS[-1]] = replace(bars[A][DAYS[-1]], open=Decimal(200), high=Decimal(200))
    result = run_shared_portfolio(
        bars,
        (PortfolioBuy(A, DAYS[0], 5),),
        DAYS,
        CONFIG,
        replace(POLICY, max_position_fraction=Decimal(".5")),
    )
    assert [(b.session_date, b.mark, b.instrument_id) for b in result.breaches] == [
        (DAYS[-1], "open", A)
    ]


def test_decimal_context_and_exact_cash_boundary() -> None:
    cash = Decimal("99.999999999999999999999999999")
    config = replace(CONFIG, initial_cash=cash)
    orders = (PortfolioBuy(A, DAYS[0], 1),)
    expected = run_shared_portfolio(prices(), orders, DAYS, config, POLICY)
    assert expected.decisions[0].reason == "insufficient_cash"
    assert expected.final_equity == cash
    with localcontext() as context:
        context.prec = 2
        assert run_shared_portfolio(prices(), orders, DAYS, config, POLICY) == expected


def test_reservation_subtraction_cannot_round_cash_up_to_fund_another_buy() -> None:
    cash = Decimal("199.9999999999999999999999999999")
    config = replace(CONFIG, initial_cash=cash)
    orders = (PortfolioBuy(A, DAYS[0], 1), PortfolioBuy(B, DAYS[0], 1))
    result = run_shared_portfolio(prices(), orders, DAYS, config, POLICY)
    first, second = result.decisions
    assert first.status == "accepted"
    assert second.reason == "insufficient_cash"
    assert second.available_cash is not None and second.available_cash < 100
    assert result.equity[-1].cash == second.available_cash
