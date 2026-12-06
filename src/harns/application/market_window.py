"""Bounded descriptive or strict research over a retained daily price snapshot."""

import json
from dataclasses import asdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any, cast
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from harns.analytics.arithmetic import financial_arithmetic
from harns.analytics.chat_research import (
    StructureConfig,
    advance,
    period_return,
    simulate,
    technical_structure,
)
from harns.analytics.indicators import IndicatorConfig, calculate_indicators
from harns.application.price_research import load_price_research, read_retained_calendar
from harns.application.research import CompletedRun, ResearchRepository
from harns.application.snapshots import ArtifactStore, canonical_json
from harns.application.verification import (
    RetainedArtifacts,
    read_json,
    require_decimal,
    require_fields,
    require_string,
    retain_verified,
)
from harns.domain.calendar import MarketCalendar
from harns.domain.prices import PriceBar
from harns.domain.reference import identifier

MARKET_WINDOW_TOOL = "measure_market_window"
_WINDOW_SCHEMA = "harns.market-window/1"
_FIELDS = {
    "snapshot_id": {"type": "string", "format": "uuid"},
    "start": {"type": "string", "format": "date"},
    "end": {"type": "string", "format": "date"},
    "descriptive": {"type": "boolean"},
    "measurement": {
        "enum": [
            "ohlcv",
            "performance",
            "rsi_bollinger_events",
            "technical_structure",
            "rsi_band_backtest",
        ]
    },
    "parameters": {"type": "object"},
}
_EVENT_FIELDS = {
    "rsi_period": {"type": "integer", "minimum": 1, "maximum": 250},
    "threshold": {"type": "string", "maxLength": 12},
    "crossing": {"enum": ["above", "below"]},
    "bb_period": {"type": "integer", "minimum": 2, "maximum": 250},
    "bb_multiplier": {"type": "string", "maxLength": 12},
    "band": {"enum": ["any", "touch_lower", "touch_upper"]},
    "horizons": {
        "type": "array",
        "uniqueItems": True,
        "minItems": 1,
        "maxItems": 8,
        "items": {"type": "integer", "minimum": 1, "maximum": 60},
    },
}


_STRUCTURE_FIELDS = {
    key: _EVENT_FIELDS[key] for key in ("rsi_period", "bb_period", "bb_multiplier", "horizons")
} | {
    "volume_period": {"type": "integer", "minimum": 1, "maximum": 250},
    "pivot_span": {"type": "integer", "minimum": 1, "maximum": 10},
    "minimum_rsi_difference": {"type": "string", "maxLength": 12},
    "bandwidth_ceiling": {"type": "string", "maxLength": 12},
    "squeeze_sessions": {"type": "integer", "minimum": 1, "maximum": 30},
    "reentry_sessions": {"type": "integer", "minimum": 1, "maximum": 20},
}


_BACKTEST_FIELDS = {
    key: _EVENT_FIELDS[key] for key in ("rsi_period", "bb_period", "bb_multiplier", "threshold")
} | {
    "hold_sessions": {"type": ["integer", "null"], "minimum": 1, "maximum": 60},
    "commission_bps": {"type": "string", "maxLength": 12},
    "slippage_bps": {"type": "string", "maxLength": 12},
    "maximum_drawdown": {"type": "string", "maxLength": 12},
    "holdout_starts": {
        "type": "array",
        "items": {"type": "string", "format": "date"},
        "minItems": 1,
        "maxItems": 4,
        "uniqueItems": True,
    },
}


def _object_schema(properties: dict[str, object]) -> dict[str, object]:
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


MARKET_WINDOW_SCHEMA = _object_schema(_FIELDS) | {
    "if": {"properties": {"measurement": {"const": "rsi_bollinger_events"}}},
    "then": {"properties": {"parameters": _object_schema(_EVENT_FIELDS)}},
    "else": {
        "if": {"properties": {"measurement": {"const": "technical_structure"}}},
        "then": {"properties": {"parameters": _object_schema(_STRUCTURE_FIELDS)}},
        "else": {
            "if": {"properties": {"measurement": {"const": "rsi_band_backtest"}}},
            "then": {"properties": {"parameters": _object_schema(_BACKTEST_FIELDS)}},
            "else": {"properties": {"parameters": _object_schema({})}},
        },
    },
}
MARKET_WINDOW_DESCRIPTION = (
    "Measure a retained daily price snapshot over inclusive ISO dates. Use ohlcv for up to "
    "60 scheduled sessions including gaps, performance for complete-window price return, "
    "dividend-reinvested return and closing drawdown, or rsi_bollinger_events for up to "
    "60 scheduled sessions of parameterized RSI crossings and optional intraday band touches. "
    "Use technical_structure for confirmed bullish/bearish divergence, absolute bandwidth "
    "squeezes, band breakouts, bounded reentry and breakout relative volume. "
    "Use rsi_band_backtest for fixed-RSI/Bollinger next-open rules with separate declared "
    "holdout folds, costs and drawdown limit. "
    "Forward close returns stop at end and require complete intervening sessions. "
    "Use an empty parameters object for OHLCV or performance. Descriptive mode must be "
    "authorized by the caller. Returns immutable input references and a calculation receipt."
)


def _integer(value: object, low: int, high: int) -> int:
    if type(value) is not int or not low <= value <= high:
        raise ValueError("indicator period or horizon outside supported range")
    return value


def _decimal(value: object, low: int, high: int, *, zero: bool = False) -> Decimal:
    text = require_string(value)
    number = require_decimal(text)
    if len(text) > 12 or not (low <= number <= high if zero else low < number <= high):
        raise ValueError("indicator decimal outside supported range")
    return number


def measure_market_window(
    value: object,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    calendar: MarketCalendar,
) -> dict[str, object]:
    document = _calculate(value, artifacts, repository, calendar)
    ref = retain_verified(canonical_json(document), artifacts)
    request = require_fields(value, set(_FIELDS))
    run = repository.save_run(
        CompletedRun(uuid4(), uuid4(), (UUID(require_string(request["snapshot_id"])),), ref)
    )
    return cast(
        dict[str, object],
        json.loads(canonical_json(document | {"receipt_id": run.run_id, "report": asdict(ref)})),
    )


def replay_market_window(
    run_id: UUID, artifacts: ArtifactStore, repository: ResearchRepository
) -> dict[str, object]:
    run = repository.get_run(run_id)
    original = artifacts.read(run.report)
    document = read_json(original)
    if not isinstance(document, dict) or document.get("schema") != _WINDOW_SCHEMA:
        raise ValueError("unsupported market window receipt")
    request = require_fields(document["request"], set(_FIELDS))
    if run.snapshot_ids != (UUID(require_string(request["snapshot_id"])),):
        raise ValueError("market window receipt source mismatch")
    calendar = read_retained_calendar(artifacts, document["calendar"])
    reproduced = _calculate(request, RetainedArtifacts(artifacts), repository, calendar)
    if canonical_json(reproduced) != original:
        raise ValueError("retained market window could not be reproduced")
    return cast(
        dict[str, object],
        json.loads(
            canonical_json(
                reproduced
                | {
                    "receipt_id": run.run_id,
                    "report": asdict(run.report),
                }
            )
        ),
    )


def _calculate(
    value: object,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    calendar: MarketCalendar,
) -> dict[str, object]:
    request = require_fields(value, set(_FIELDS))
    snapshot = UUID(require_string(request["snapshot_id"]))
    identifier(snapshot)
    bounds = [require_string(request[k]) for k in ("start", "end")]
    start, end = (date.fromisoformat(bound) for bound in bounds)
    if bounds != [start.isoformat(), end.isoformat()]:
        raise ValueError("market window requires canonical ISO dates")
    descriptive = request["descriptive"]
    mode = require_string(request["measurement"])
    if type(descriptive) is not bool or mode not in {
        "ohlcv",
        "performance",
        "rsi_bollinger_events",
        "technical_structure",
        "rsi_band_backtest",
    }:
        raise ValueError("unsupported market window mode")
    if (
        start > end
        or (end - start).days > 3700
        or not calendar.coverage.contains(start)
        or not calendar.coverage.contains(end)
    ):
        raise ValueError("invalid or oversized market window")
    fields = {
        "rsi_bollinger_events": _EVENT_FIELDS,
        "technical_structure": _STRUCTURE_FIELDS,
        "rsi_band_backtest": _BACKTEST_FIELDS,
    }
    params = require_fields(request["parameters"], set(fields.get(mode, {})))
    sessions = tuple(calendar.sessions(start, end + timedelta(days=1)))
    if not sessions or (mode not in {"performance", "rsi_band_backtest"} and len(sessions) > 60):
        raise ValueError("measurement requires a nonempty window within its session limit")
    events = None
    if mode == "rsi_bollinger_events":
        config = IndicatorConfig(
            rsi_period=_integer(params["rsi_period"], 1, 250),
            bb_period=_integer(params["bb_period"], 2, 250),
            bb_multiplier=_decimal(params["bb_multiplier"], 0, 10),
        )
        threshold = _decimal(params["threshold"], 0, 100, zero=True)
        direction, band = (require_string(params[k]) for k in ("crossing", "band"))
        horizons = params["horizons"]
        if (
            direction not in {"above", "below"}
            or band not in {"any", "touch_lower", "touch_upper"}
            or not isinstance(horizons, list)
            or not 1 <= len(horizons) <= 8
        ):
            raise ValueError("invalid event selection")
        horizons = [_integer(n, 1, 60) for n in horizons]
        if len(set(horizons)) != len(horizons):
            raise ValueError("forward horizons must be unique")
        events = (config, threshold, direction, band, horizons)
    structure = None
    if mode == "technical_structure":
        config = IndicatorConfig(
            rsi_period=_integer(params["rsi_period"], 1, 250),
            bb_period=_integer(params["bb_period"], 2, 250),
            bb_multiplier=_decimal(params["bb_multiplier"], 0, 10),
            volume_period=_integer(params["volume_period"], 1, 250),
        )
        forward = params["horizons"]
        if not isinstance(forward, list) or not 1 <= len(forward) <= 8:
            raise ValueError("invalid structure forward horizons")
        horizons = [_integer(n, 1, 60) for n in forward]
        if len(set(horizons)) != len(horizons):
            raise ValueError("forward horizons must be unique")
        structure = (
            config,
            StructureConfig(
                _integer(params["pivot_span"], 1, 10),
                _decimal(params["minimum_rsi_difference"], 0, 100, zero=True),
                _decimal(params["bandwidth_ceiling"], 0, 10),
                _integer(params["squeeze_sessions"], 1, 30),
                _integer(params["reentry_sessions"], 1, 20),
                tuple(horizons),
            ),
        )
    pinned = repository.get_snapshot(snapshot)
    if pinned.snapshot_id != snapshot:
        raise ValueError("snapshot identity mismatch")
    if pinned.prices is not None and pinned.prices.size > 16 * 1024 * 1024:
        raise ValueError("snapshot artifact size limit")
    inputs = load_price_research(
        snapshot, start, end, artifacts, repository, calendar=calendar, descriptive=descriptive
    )
    bars = {bar.session_date: bar for bar in inputs.bars}
    missing = [day for day in sessions if day not in bars]
    blocked = list(inputs.blocked)
    if not descriptive and not blocked:
        timezone = ZoneInfo(calendar.timezone)
        if any(
            not bar.visible(
                datetime.combine(bar.session_date, time.max, timezone),
                adjustment_verified=pinned.point_in_time_eligible,
            )
            for bar in inputs.bars
        ):
            blocked.append("historical_bar_availability_unverified")
    if mode == "performance" and (missing or len(sessions) < 2):
        blocked.append("performance_requires_complete_sessions")
    result: Any = None
    assessment = "INVESTIGATE" if blocked or missing else "PASS_WITH_WARNINGS"
    if not blocked:
        with financial_arithmetic():
            if mode == "performance":
                stats = period_return([bars[day] for day in sessions])
                result = dict(
                    zip(
                        (
                            "price_return",
                            "dividend_reinvested_return",
                            "max_drawdown_signed",
                            "drawdown_peak",
                            "drawdown_trough",
                            "highest_close_date",
                        ),
                        stats,
                        strict=True,
                    )
                )
                if any(bars[day].dividend is None for day in sessions[1:]):
                    result["dividend_reinvested_return"] = None
            elif events is not None:
                result = _event_windows(bars, inputs.sessions, start, end, *events)
            elif mode == "rsi_band_backtest":
                result = _strategy_folds(params, bars, inputs.sessions, start, end)
                if any(fold["risk"] != "within_declared_limit" for fold in result["folds"]):
                    assessment = "INVESTIGATE"
            elif structure is not None:
                indicator_config, structure_config = structure
                points = calculate_indicators(bars, inputs.sessions, end, indicator_config)
                result = technical_structure(bars, points, start, structure_config)
            else:
                result = [
                    {"session_date": day, "bar": asdict(bars[day]) if day in bars else None}
                    for day in sessions
                ]
    return {
        "schema": _WINDOW_SCHEMA,
        "request": request,
        "symbol": inputs.snapshot.symbol,
        "price_semantics": {
            key: inputs.source_quality[key]
            for key in ("provider", "basis", "currency", "price_unit")
        },
        "prices": asdict(inputs.snapshot.prices) if inputs.snapshot.prices else None,
        "calendar": asdict(inputs.calendar_ref),
        "state": assessment,
        "blocked": blocked,
        "warnings": inputs.warnings,
        "missing_sessions": missing,
        "measurements": result,
    }


def _strategy_folds(
    params: dict[str, object],
    bars: dict[date, PriceBar],
    sessions: tuple[date, ...],
    start: date,
    end: date,
) -> dict[str, Any]:
    folds = params["holdout_starts"]
    if not isinstance(folds, list) or not 1 <= len(folds) <= 4:
        raise ValueError("one to four explicitly dated forward folds required")
    raw = [require_string(value) for value in folds]
    dates = [date.fromisoformat(value) for value in raw]
    if (
        raw != [day.isoformat() for day in dates]
        or dates != sorted(set(dates))
        or not start < dates[0] <= dates[-1] <= end
        or any(day not in sessions for day in dates)
    ):
        raise ValueError("holdout starts must be distinct ascending scheduled sessions")
    hold = params["hold_sessions"]
    duration = None if hold is None else _integer(hold, 1, 60)
    cutoff = _decimal(params["threshold"], 0, 100, zero=True)
    commission = _decimal(params["commission_bps"], 0, 250, zero=True)
    slippage = _decimal(params["slippage_bps"], 0, 250, zero=True)
    maximum = _decimal(params["maximum_drawdown"], 0, 1, zero=True)
    config = IndicatorConfig(
        rsi_period=_integer(params["rsi_period"], 1, 250),
        bb_period=_integer(params["bb_period"], 2, 250),
        bb_multiplier=_decimal(params["bb_multiplier"], 0, 10),
    )
    points = calculate_indicators(bars, sessions, end, config)
    results: list[dict[str, object]] = []
    for i, (first, boundary) in enumerate(
        zip([start, *dates], [*dates, end + timedelta(days=1)], strict=True)
    ):
        last = boundary - timedelta(days=1)
        prefix: dict[str, object] = {
            "period": "in_sample" if i == 0 else "holdout",
            "start": first,
            "end": last,
        }
        if sum(first <= day <= last for day in sessions) < 2:
            raise ValueError("each strategy fold needs at least two scheduled sessions")
        if not any(
            first <= point.session_date <= last
            and point.rsi is not None
            and point.bb_middle is not None
            for point in points
        ):
            results.append(prefix | {"risk": "unavailable", "reason": "indicator_warmup"})
            continue
        measured, missing = simulate(
            bars,
            sessions,
            points,
            first,
            last,
            hold=duration,
            entry_rsi=cutoff,
            cost=commission,
            slippage=slippage,
        )
        if measured is None:
            results.append(prefix | {"risk": "unavailable", "missing_sessions": missing})
            continue
        metrics, benchmark, ledger = measured
        assert ledger.trades is not None
        pnls = [trade.pnl for trade in ledger.trades]
        absolute = sum(map(abs, pnls), Decimal(0))
        fields = (
            "total_return",
            "max_drawdown",
            "annualized_sharpe",
            "sharpe_reason",
            "closed_trades",
            "win_rate",
            "total_commission",
        )
        results.append(
            prefix
            | {
                "strategy": {field: getattr(metrics, field) for field in fields},
                "buy_and_hold": {field: getattr(benchmark, field) for field in fields},
                "benchmark_difference": metrics.total_return - benchmark.total_return,
                "largest_absolute_closed_trade_pnl_share": max(map(abs, pnls)) / absolute
                if absolute
                else None,
                "risk": (
                    "drawdown_limit_exceeded"
                    if metrics.max_drawdown > maximum
                    else "within_declared_limit"
                ),
                "warnings": metrics.warnings,
            }
        )
    return {
        "rule": (
            "lower_band_and_rsi_below_threshold_hold_n"
            if duration is not None
            else "rsi_cross_above_exit_on_middle_band_cross_below"
        ),
        "assumptions": {
            "execution": "next_scheduled_open",
            "capital": 10000,
            "sessions_per_year": 252,
            "reference_rate_per_session": "0",
            "folds": "independent fixed-rule resets; no training or re-estimation",
        },
        "folds": results,
    }


def _event_windows(
    bars: dict[date, PriceBar],
    sessions: tuple[date, ...],
    start: date,
    end: date,
    config: IndicatorConfig,
    threshold: Decimal,
    direction: str,
    band: str,
    horizons: list[int],
) -> dict[str, Any]:
    rows = []
    observed = 0
    points = calculate_indicators(bars, sessions, end, config)
    for index, (previous, point) in enumerate(zip(points, points[1:], strict=False), 1):
        day = point.session_date
        if day < start or previous.rsi is None or point.rsi is None:
            continue
        bar = bars[day]
        if band == "touch_lower" and point.bb_lower is None:
            continue
        if band == "touch_upper" and point.bb_upper is None:
            continue
        observed += 1
        crossed = (
            previous.rsi <= threshold < point.rsi
            if direction == "above"
            else previous.rsi >= threshold > point.rsi
        )
        if not crossed:
            continue
        if band == "touch_lower" and not (point.bb_lower is not None and bar.low <= point.bb_lower):
            continue
        if band == "touch_upper" and not (
            point.bb_upper is not None and bar.high >= point.bb_upper
        ):
            continue
        rows.append(
            {
                "session_date": day,
                "rsi": point.rsi,
                "bb_lower": point.bb_lower,
                "bb_upper": point.bb_upper,
                "forward_returns": {str(n): advance(bars, sessions, index, n) for n in horizons},
            }
        )
    return {"eligible_crossing_sessions": observed, "events": rows}
