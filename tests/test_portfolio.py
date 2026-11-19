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
