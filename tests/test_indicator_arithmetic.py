"""Technical evidence uses fixed arithmetic independently of Decimal defaults."""

from dataclasses import replace
from decimal import ROUND_UP, Decimal, DefaultContext, Inexact

import pytest

from harns.analytics.indicators import calculate_indicators
from tests.test_indicators import fixture


@pytest.mark.parametrize("fault", ["rounding", "range", "traps"])
def test_indicator_values_ignore_mutated_decimal_defaults(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    sessions, bars, config = fixture((10, 11, 12, 11, 15, 14, 16))
    expected = calculate_indicators(bars, sessions, sessions[-1], config)
    if fault == "rounding":
        monkeypatch.setattr(DefaultContext, "rounding", ROUND_UP)
    elif fault == "range":
        monkeypatch.setattr(DefaultContext, "Emax", 0)
    else:
        monkeypatch.setitem(DefaultContext.traps, Inexact, True)
    assert calculate_indicators(bars, sessions, sessions[-1], config) == expected


def test_indicator_arithmetic_range_error_is_a_validation_failure() -> None:
    sessions, bars, config = fixture((10, 11))
    for day, value in zip(sessions, (Decimal("1E+999999"), Decimal("2E+999999")), strict=True):
        bars[day] = replace(bars[day], open=value, high=value, low=value, close=value)
    with pytest.raises(ValueError, match="arithmetic range"):
        calculate_indicators(bars, sessions, sessions[-1], config)
