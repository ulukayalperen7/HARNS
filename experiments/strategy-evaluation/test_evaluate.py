from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

from harns.domain.prices import PriceBar

from .evaluate import event_regimes, prior_stock_conditions, scenario_sensitivity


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


def test_market_regime_censors_endpoint_across_split_and_keeps_unknown_groups():
    report = {
        "parameters": {"split": "2026-01-01"},
        "measurements": {
            "events": [
                {
                    "detected_on": "2025-12-29",
                    "family": "support_touch",
                    "outcomes": [
                        {"horizon": 1, "directional_return": "0.1", "end_on": "2025-12-30"},
                        {"horizon": 5, "directional_return": "0.2", "end_on": "2026-01-05"},
                    ],
                }
            ]
        },
    }
    groups = event_regimes("technical-events", report, {})["in_sample"]
    assert groups["support_touch:h1"]["trend:unknown"]["mean_return"] == Decimal(".1")
    assert groups["support_touch:h5"]["volatility:unknown"] == {
        "events": 1,
        "completed": 0,
        "successes": 0,
        "success_rate": None,
        "mean_return": None,
        "median_return": None,
    }


def test_weekday_regime_counts_the_full_pattern_and_preserves_incomplete_weeks():
    report = {
        "parameters": {"split": "2026-01-01"},
        "measurements": {
            "events": [
                {"detected_on": "2026-01-07", "gross_return": "0.03", "full_pattern_match": False},
                {"detected_on": "2026-01-14", "gross_return": None, "full_pattern_match": None},
            ]
        },
    }
    group = event_regimes("weekday", report, {})["out_of_sample"]["weekday"]["trend:unknown"]
    assert (group["events"], group["completed"], group["successes"]) == (2, 1, 0)
    assert group["median_return"] == Decimal(".03")
