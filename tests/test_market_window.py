"""Window measurements use admitted prices, scheduled sessions and pinned replay."""

from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest

from harns.analytics.chat_research import advance
from harns.application.market_window import measure_market_window, replay_market_window
from harns.data.bist_calendar import bist_calendar
from tests.test_weekday_research import inputs


def request(snapshot_id: UUID, *, descriptive: bool) -> dict[str, Any]:
    return {
        "snapshot_id": str(snapshot_id),
        "start": "2026-01-05",
        "end": "2026-01-09",
        "descriptive": descriptive,
        "measurement": "performance",
        "parameters": {},
    }


def test_reproduces_window_and_withholds_uncertified_strict_prices(tmp_path: Path) -> None:
    artifacts, repository, snapshot, _ = inputs(tmp_path)
    args = request(snapshot.snapshot_id, descriptive=True)
    calendar = bist_calendar()
    result = measure_market_window(args, artifacts, repository, calendar)
    assert result["state"] == "PASS_WITH_WARNINGS"
    assert not result["missing_sessions"]
    bars_result = measure_market_window(
        args | {"measurement": "ohlcv"},
        artifacts,
        repository,
        calendar,
    )
    bars: Any = bars_result["measurements"]
    closes = [Decimal(row["bar"]["close"]) for row in bars]
    measures: Any = result["measurements"]
    assert Decimal(measures["price_return"]) == closes[-1] / closes[0] - 1
    declines = [value / max(closes[: i + 1]) - 1 for i, value in enumerate(closes)]
    assert Decimal(measures["max_drawdown_signed"]) == min(declines)
    assert measures["dividend_reinvested_return"] is None
    assert replay_market_window(UUID(str(result["receipt_id"])), artifacts, repository) == result

    blocked = measure_market_window(args | {"descriptive": False}, artifacts, repository, calendar)
    assert blocked["measurements"] is None
    reasons = blocked["blocked"]
    assert isinstance(reasons, list) and "point_in_time_eligibility_unverified" in reasons


def test_gap_is_not_a_valid_forward_path_and_is_explicit_in_bars(tmp_path: Path) -> None:
    artifacts, repository, snapshot, _ = inputs(tmp_path)
    calendar = bist_calendar()
    args = request(snapshot.snapshot_id, descriptive=True) | {
        "start": "2026-01-19",
        "end": "2026-01-29",
    }
    result = measure_market_window(args, artifacts, repository, calendar)
    assert result["measurements"] is None
    bars: Any = measure_market_window(
        args | {"measurement": "ohlcv"},
        artifacts,
        repository,
        calendar,
    )["measurements"]
    assert any(row["bar"] is None for row in bars)
    from harns.application.price_research import read_snapshot_bars

    stored = {bar.session_date: bar for bar in read_snapshot_bars(snapshot, artifacts)}
    days = (date(2026, 1, 5), date(2026, 1, 6), date(2026, 1, 7))
    assert advance(stored, days, 0, 2) is not None
    del stored[days[1]]
    assert advance(stored, days, 0, 2) is None


def test_crossings_honor_non_default_parameters_and_bound_forward_horizon(tmp_path: Path) -> None:
    artifacts, repository, snapshot, _ = inputs(tmp_path)
    args = request(snapshot.snapshot_id, descriptive=True) | {
        "measurement": "rsi_bollinger_events",
        "parameters": {
            "rsi_period": 1,
            "threshold": "75",
            "crossing": "above",
            "bb_period": 2,
            "bb_multiplier": "1.5",
            "band": "any",
            "horizons": [1, 9],
        },
    }
    result = measure_market_window(args, artifacts, repository, bist_calendar())
    measures: Any = result["measurements"]
    assert measures["eligible_crossing_sessions"] > 0
    assert measures["events"]
    assert all(row["forward_returns"]["9"] is None for row in measures["events"])
    args["parameters"]["rsi_period"] = True
    with pytest.raises(ValueError, match="outside supported range"):
        measure_market_window(args, artifacts, repository, bist_calendar())


def test_conversation_market_window_enforces_selected_source_bounds_and_mode() -> None:
    from types import SimpleNamespace

    from harns.application.chat_context import ChatSelection
    from harns.application.local_chat import LocalChat

    identity = uuid4()
    args = request(identity, descriptive=True)
    selection = ChatSelection((str(identity),), ())
    calls: list[object] = []

    def tool(input: object) -> dict[str, Any]:
        calls.append(input)
        return {"ok": True, "data": "measured"}

    scope: Any = SimpleNamespace(
        context={
            "request": {
                "parameters": {"start": "2026-01-05", "as_of": "2026-01-09"},
                "descriptive": True,
            }
        }
    )
    call = LocalChat._window_call
    assert call(args | {"snapshot_id": str(uuid4())}, selection, scope, tool) == {
        "error": {"code": "snapshot_not_selected"},
    }
    assert call(args | {"end": "2026-01-12"}, selection, scope, tool) == {
        "error": {"code": "outside_study_window"},
    }
    assert call(args, selection, None, tool) == {
        "error": {"code": "descriptive_mode_not_authorized"}
    }
    assert not calls
    assert call(args, selection, scope, tool) == "measured"
    assert calls == [args]


def test_model_tool_json_rejects_ambiguous_argument_keys() -> None:
    from harns.application.local_chat import LocalChat
    from harns.application.market_window import MARKET_WINDOW_SCHEMA, MARKET_WINDOW_TOOL

    with pytest.raises(ValueError, match="duplicate JSON key"):
        LocalChat._tool_call(
            {
                "id": "test",
                "type": "function",
                "function": {
                    "name": MARKET_WINDOW_TOOL,
                    "arguments": '{"descriptive":false,"descriptive":true}',
                },
            },
            {MARKET_WINDOW_TOOL: MARKET_WINDOW_SCHEMA},
        )


def test_fixed_rules_reset_between_costed_holdout_folds(tmp_path: Path) -> None:
    artifacts, repository, snapshot, _ = inputs(tmp_path)
    args = request(snapshot.snapshot_id, descriptive=True) | {
        "end": "2026-01-16",
        "measurement": "rsi_band_backtest",
        "parameters": {
            "rsi_period": 1,
            "bb_period": 2,
            "bb_multiplier": "1.5",
            "threshold": "50",
            "hold_sessions": None,
            "commission_bps": "10",
            "slippage_bps": "5",
            "maximum_drawdown": "0.25",
            "holdout_starts": ["2026-01-09", "2026-01-13"],
        },
    }
    result = measure_market_window(args, artifacts, repository, bist_calendar())
    report: Any = result["measurements"]
    folds = report["folds"]
    assert [fold["period"] for fold in folds] == ["in_sample", "holdout", "holdout"]
    assert folds[0]["end"] == "2026-01-08"
    for fold in folds:
        assert "annualized_sharpe" in fold["strategy"]
        assert "largest_absolute_closed_trade_pnl_share" in fold
        assert "total_return" in fold["buy_and_hold"]
    assert replay_market_window(UUID(str(result["receipt_id"])), artifacts, repository) == result


def test_structure_reports_numeric_indicators_and_validates_parameters(tmp_path: Path) -> None:
    artifacts, repository, snapshot, _ = inputs(tmp_path)
    args = request(snapshot.snapshot_id, descriptive=True) | {
        "end": "2026-01-16",
        "measurement": "technical_structure",
        "parameters": {
            "rsi_period": 1,
            "bb_period": 2,
            "bb_multiplier": "0.5",
            "volume_period": 2,
            "pivot_span": 1,
            "minimum_rsi_difference": "3",
            "bandwidth_ceiling": "0.3",
            "squeeze_sessions": 1,
            "reentry_sessions": 2,
            "horizons": [1, 3],
        },
    }
    result = measure_market_window(args, artifacts, repository, bist_calendar())
    report: Any = result["measurements"]
    assert report["squeeze_breakouts"]
    assert set(report["squeeze_breakouts"][0]["forward_returns"]) == {"1", "3"}
    assert report["squeeze_breakouts"][-1]["reentered_band"] is None
    assert replay_market_window(UUID(str(result["receipt_id"])), artifacts, repository) == result
    with pytest.raises(ValueError):
        measure_market_window(
            args | {"parameters": args["parameters"] | {"horizons": [1, 1]}},
            artifacts,
            repository,
            bist_calendar(),
        )
