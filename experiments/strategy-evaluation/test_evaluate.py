from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

from harns.domain.prices import PriceBar

from .evaluate import prior_stock_conditions, scenario_sensitivity


def test_prior_conditions_use_only_completed_sessions_and_preserve_volume_gaps():
    days = tuple(date(2024, 1, 1) + timedelta(days=i) for i in range(23))
    bars = {
        day: PriceBar(
            UUID(int=1),
            day,
            None,
            "Europe/Istanbul",
            Decimal(100),
            Decimal(130),
            Decimal(90),
            Decimal(100 + i),
            Decimal(10),
            "TRY",
            "shares",
            "normalized",
        )
        for i, day in enumerate(days)
    }
    bars[days[20]] = replace(bars[days[20]], close=Decimal(110), volume=Decimal(5))
    assert prior_stock_conditions(bars, days, 21) == ("low", "opposing")
    bars.pop(days[21])
    assert prior_stock_conditions(bars, days, 21) == ("low", "opposing")
    assert prior_stock_conditions(bars, days, 22) == ("unknown", "unknown")
    bars[days[10]] = replace(bars[days[10]], volume=None)
    assert prior_stock_conditions(bars, days, 21) == ("unknown", "opposing")


def test_quarter_deletion_retains_empty_sample_and_respects_period():
    result = scenario_sensitivity(
        "weekday",
        {
            "measurements": {
                "events": [
                    {
                        "period": "out_of_sample",
                        "detected_on": "2024-02-01",
                        "full_pattern_match": True,
                    },
                    {
                        "period": "out_of_sample",
                        "detected_on": "2024-06-03",
                        "full_pattern_match": None,
                    },
                ]
            }
        },
    )
    assert result["out_of_sample:full_pattern_rate"]["without_quarter"] == {
        "2024-Q1": {"n": 0, "value": None}
    }
    assert result["in_sample:full_pattern_rate"]["all"] == {"n": 0, "value": None}
    assert scenario_sensitivity("weekday", {"measurements": None}) is None
