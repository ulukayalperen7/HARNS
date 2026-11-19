from dataclasses import FrozenInstanceError, replace
from datetime import date
from decimal import Decimal

import pytest

from harns.domain.strategies import CloseSignal, DailyBacktestConfig


def config() -> DailyBacktestConfig:
    return DailyBacktestConfig(
        date(2026, 1, 1), date(2026, 1, 5), Decimal(1000), Decimal(0), Decimal(0), None
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"initial_cash": Decimal(0)},
        {"initial_cash": Decimal("NaN")},
        {"commission_bps": Decimal(-1)},
        {"commission_bps": Decimal(10000)},
        {"slippage_bps": Decimal(10000)},
        {"stop_loss_fraction": Decimal(1)},
        {"stop_loss_fraction": Decimal(0)},
        {"as_of": date(2025, 1, 1)},
        {"initial_cash": 1000},
    ],
)
def test_invalid_financial_contracts_rejected(changes: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        replace(config(), **changes)  # type: ignore[arg-type]


def test_signals_require_unambiguous_boolean_actions_and_frozen_config() -> None:
    with pytest.raises(ValueError):
        CloseSignal(True, True)
    with pytest.raises(ValueError):
        CloseSignal(enter=1)  # type: ignore[arg-type]
    with pytest.raises(FrozenInstanceError):
        config().initial_cash = Decimal(1)  # type: ignore[misc]
