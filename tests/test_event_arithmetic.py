"""Event study results cannot inherit mutable process-wide Decimal policy."""

from dataclasses import replace
from decimal import ROUND_UP, Decimal, DefaultContext, Inexact

import pytest

from harns.analytics.catchup import CatchUpConfig, analyze_catchup
from harns.analytics.reversal import analyze_reversals
from harns.analytics.weekday import analyze_weekday
from tests.test_catchup import fixture as catchup_fixture
from tests.test_reversal import inputs as reversal_fixture
from tests.test_weekday import fixture as weekday_fixture


@pytest.mark.parametrize("study", ["catchup", "weekday", "reversal"])
def test_default_decimal_context_does_not_change_event_results(study: str) -> None:
    def measure() -> object:
        if study == "catchup":
            days, prices = catchup_fixture()
            prices["A"][days[2]] = Decimal(107)
            return analyze_catchup(
                prices, days, CatchUpConfig(days[0], days[-1], lookback=1, horizons=(1, 2))
            )
        if study == "weekday":
            days, values, config = weekday_fixture()
            return analyze_weekday(values, days, replace(config, per_side_cost_bps=Decimal(7)))
        days, bars, reversal = reversal_fixture()
        return analyze_reversals(bars, days, reversal)

    expected = measure()
    saved = DefaultContext.copy()
    try:
        DefaultContext.rounding = ROUND_UP
        DefaultContext.Emax = 1
        DefaultContext.traps[Inexact] = True
        assert measure() == expected
    finally:
        DefaultContext.prec, DefaultContext.rounding = saved.prec, saved.rounding
        DefaultContext.Emin, DefaultContext.Emax = saved.Emin, saved.Emax
        DefaultContext.capitals, DefaultContext.clamp = saved.capitals, saved.clamp
        DefaultContext.traps, DefaultContext.flags = saved.traps, saved.flags


@pytest.mark.parametrize("study", ["catchup", "weekday"])
def test_extreme_event_returns_raise_controlled_value_error(study: str) -> None:
    with pytest.raises(ValueError, match="supported decimal arithmetic range"):
        if study == "catchup":
            days, prices = catchup_fixture()
            prices["A"][days[0]], prices["A"][days[1]] = Decimal("1E-999999"), Decimal("1E999999")
            analyze_catchup(
                prices, days, CatchUpConfig(days[0], days[-1], lookback=1, horizons=(1,))
            )
        else:
            days, values, config = weekday_fixture()
            values[config.start.replace(day=7)] = Decimal("1E-999999")
            analyze_weekday(values, days, config)
