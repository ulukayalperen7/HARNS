"""A sleeve portfolio sums raw wealth and preserves actual capital and costs."""

from dataclasses import replace
from datetime import date
from decimal import Decimal, localcontext
from uuid import uuid4

import pytest

from harns.analytics.performance import PerformanceInput


def test_unequal_paths_are_summed_without_averaging_returns_or_share_counts() -> None:
    from harns.analytics.portfolio import PortfolioSleeve, combine_sleeves

    days = (date(2026, 1, 5), date(2026, 1, 6))
    first = PortfolioSleeve(
        uuid4(),
        "TRY",
        days,
        PerformanceInput(
            Decimal(100),
            (Decimal(120), Decimal(60)),
            (3, 0),
            (Decimal(-40),),
            (Decimal("-.4"),),
            (Decimal(1), Decimal(2)),
        ),
    )
    second = PortfolioSleeve(
        uuid4(),
        "TRY",
        days,
        PerformanceInput(
            Decimal(100),
            (Decimal(80), Decimal(140)),
            (0, 5),
            (Decimal(40),),
            (Decimal(".4"),),
            (Decimal(3),),
        ),
    )
    combined = combine_sleeves((first, second))
    assert combined.initial_cash == 200 and combined.equity == (Decimal(200), Decimal(200))
    assert combined.quantities == (1, 1)
    assert combined.trade_pnls == (Decimal(-40), Decimal(40))
    assert combined.commissions == (Decimal(1), Decimal(2), Decimal(3))
    with localcontext() as context:
        context.prec = 2
        assert combine_sleeves((first, second)) == combined


@pytest.mark.parametrize("change", ["identity", "currency", "dates", "capital"])
def test_incompatible_sleeves_cannot_be_implicitly_reweighted(change: str) -> None:
    from harns.analytics.portfolio import PortfolioSleeve, combine_sleeves

    first = PortfolioSleeve(
        uuid4(),
        "TRY",
        (date(2026, 1, 5),),
        PerformanceInput(
            Decimal(100),
            (Decimal(100),),
            (0,),
            (),
            (),
            (),
        ),
    )
    second = replace(first, instrument_id=uuid4())
    if change == "identity":
        second = first
    elif change == "currency":
        second = replace(second, currency="USD")
    elif change == "dates":
        second = replace(second, sessions=(date(2026, 1, 6),))
    else:
        second = replace(second, ledger=replace(second.ledger, initial_cash=Decimal(200)))
    with pytest.raises(ValueError):
        combine_sleeves((first, second))


def test_bounds_and_invalid_session_alignment() -> None:
    from harns.analytics.portfolio import PortfolioSleeve, combine_sleeves

    data = PerformanceInput(Decimal(100), (Decimal(100),), (0,), (), (), ())
    with pytest.raises(ValueError):
        PortfolioSleeve(uuid4(), "TRY", (), data)
    with pytest.raises(ValueError):
        combine_sleeves(())
    with pytest.raises(ValueError):
        combine_sleeves(
            tuple(PortfolioSleeve(uuid4(), "TRY", (date(2026, 1, 5),), data) for _ in range(31))
        )


def test_holdings_are_marked_in_capital_units_and_flat_cash_is_not_exposure() -> None:
    from harns.analytics.portfolio import MarkedPortfolioSleeve, PortfolioSleeve, measure_holdings

    days = (date(2026, 1, 5), date(2026, 1, 6))
    first = PortfolioSleeve(
        uuid4(),
        "TRY",
        days,
        PerformanceInput(Decimal(100), (Decimal(120), Decimal(60)), (3, 0), (), (), ()),
    )
    second = PortfolioSleeve(
        uuid4(),
        "TRY",
        days,
        PerformanceInput(Decimal(100), (Decimal(80), Decimal(140)), (0, 5), (), (), ()),
    )
    sleeves = (
        MarkedPortfolioSleeve(first, (Decimal(30), Decimal(60)), (Decimal(30), Decimal(30))),
        MarkedPortfolioSleeve(second, (Decimal(80), Decimal(40)), (Decimal(20), Decimal(20))),
    )
    actual = measure_holdings(sleeves)
    assert actual.closing_cash == (Decimal(110), Decimal(100))
    assert actual.closing_market_value == (Decimal(90), Decimal(100))
    assert actual.closing_invested_fraction == (Decimal(".45"), Decimal(".5"))
    assert actual.closing_largest_position_fraction == (Decimal(".45"), Decimal(".5"))
    assert actual.closing_position_count == (1, 1)
    assert actual.max_closing_position_count == 1
    with localcontext() as context:
        context.prec = 2
        assert measure_holdings(sleeves) == actual
    assert measure_holdings(tuple(reversed(sleeves))) == actual


def test_holdings_reject_inconsistent_cash_and_marked_equity() -> None:
    from harns.analytics.portfolio import MarkedPortfolioSleeve, PortfolioSleeve

    sleeve = PortfolioSleeve(
        uuid4(),
        "TRY",
        (date(2026, 1, 5),),
        PerformanceInput(Decimal(100), (Decimal(100),), (2,), (), (), ()),
    )
    with pytest.raises(ValueError, match="equity"):
        MarkedPortfolioSleeve(sleeve, (Decimal(1),), (Decimal(20),))


def test_holdings_distinguish_simultaneous_positions_from_flat_sessions() -> None:
    from harns.analytics.portfolio import MarkedPortfolioSleeve, PortfolioSleeve, measure_holdings

    days = (date(2026, 1, 5), date(2026, 1, 6))
    inputs = tuple(
        MarkedPortfolioSleeve(
            PortfolioSleeve(
                uuid4(),
                "TRY",
                days,
                PerformanceInput(Decimal(100), (Decimal(100), Decimal(100)), (q, 0), (), (), ()),
            ),
            (Decimal(100) - q * Decimal(10), Decimal(100)),
            (Decimal(10), Decimal(10)),
        )
        for q in (3, 5)
    )
    actual = measure_holdings(inputs)
    assert actual.closing_position_count == (2, 0)
    assert actual.max_closing_position_count == 2
    assert actual.closing_invested_fraction == (Decimal(".4"), Decimal(0))
    assert actual.closing_largest_position_fraction == (Decimal(".25"), Decimal(0))
    assert actual.closing_cash == (Decimal(120), Decimal(200))


@pytest.mark.parametrize(
    "cash,closes",
    [
        ((), (Decimal(20),)),
        ((Decimal(-1),), (Decimal(20),)),
        ((Decimal(100),), (Decimal(0),)),
        ((Decimal("NaN"),), (Decimal(20),)),
        ((Decimal(100),), (Decimal("Infinity"),)),
    ],
)
def test_holdings_reject_invalid_marks(
    cash: tuple[Decimal, ...], closes: tuple[Decimal, ...]
) -> None:
    from harns.analytics.portfolio import MarkedPortfolioSleeve, PortfolioSleeve

    sleeve = PortfolioSleeve(
        uuid4(),
        "TRY",
        (date(2026, 1, 5),),
        PerformanceInput(Decimal(100), (Decimal(100),), (0,), (), (), ()),
    )
    with pytest.raises(ValueError):
        MarkedPortfolioSleeve(sleeve, cash, closes)


def test_risk_limits_use_closing_equity_and_initial_cash_peak() -> None:
    from harns.analytics.portfolio import (
        MarkedPortfolioSleeve,
        PortfolioRiskPolicy,
        PortfolioSleeve,
        assess_portfolio_risk,
    )

    days = (date(2026, 1, 5), date(2026, 1, 6))
    sleeve = MarkedPortfolioSleeve(
        PortfolioSleeve(
            uuid4(),
            "TRY",
            days,
            PerformanceInput(Decimal(100), (Decimal(80), Decimal(100)), (2, 0), (), (), ()),
        ),
        (Decimal(40), Decimal(100)),
        (Decimal(20), Decimal(20)),
    )
    policy = PortfolioRiskPolicy(0, Decimal(".5"), Decimal(".4"), Decimal(".1"))
    result = assess_portfolio_risk((sleeve,), policy)
    assert result.status == "BREACHED"
    assert [(b.session_date, b.metric, b.observed, b.limit) for b in result.breaches] == [
        (days[0], "closing_positions", 1, 0),
        (days[0], "position_fraction", Decimal(".5"), Decimal(".4")),
        (days[0], "drawdown_fraction", Decimal(".2"), Decimal(".1")),
    ]
    with localcontext() as context:
        context.prec = 2
        assert assess_portfolio_risk((sleeve,), policy) == result
    assert (
        assess_portfolio_risk(
            (sleeve,), PortfolioRiskPolicy(1, Decimal(".5"), Decimal(".5"), Decimal(".2"))
        ).status
        == "WITHIN_LIMITS"
    )


@pytest.mark.parametrize("value", [Decimal("NaN"), Decimal("Infinity"), Decimal(-1), Decimal(2)])
def test_risk_policy_requires_bounded_explicit_limits(value: Decimal) -> None:
    from harns.analytics.portfolio import PortfolioRiskPolicy

    with pytest.raises(ValueError):
        PortfolioRiskPolicy(max_invested_fraction=value)
    with pytest.raises(ValueError):
        PortfolioRiskPolicy()
    with pytest.raises(ValueError):
        PortfolioRiskPolicy(max_closing_positions=True)
