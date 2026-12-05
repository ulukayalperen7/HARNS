"""Bounded descriptive or strict research over a retained daily price snapshot."""

import json
from dataclasses import asdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any, cast
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from harns.analytics.arithmetic import financial_arithmetic
from harns.analytics.chat_research import advance, period_return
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
    "measurement": {"enum": ["ohlcv", "performance", "rsi_bollinger_events"]},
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
    "else": {"properties": {"parameters": _object_schema({})}},
}
MARKET_WINDOW_DESCRIPTION = (
    "Measure a retained daily price snapshot over inclusive ISO dates. Use ohlcv for up to "
    "60 scheduled sessions including gaps, performance for complete-window price return, "
    "dividend-reinvested return and closing drawdown, or rsi_bollinger_events for up to "
    "60 scheduled sessions of parameterized RSI crossings and optional intraday band touches. "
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
    }:
        raise ValueError("unsupported market window mode")
    if (
        start > end
        or (end - start).days > 3700
        or not calendar.coverage.contains(start)
        or not calendar.coverage.contains(end)
    ):
        raise ValueError("invalid or oversized market window")
    params = require_fields(
        request["parameters"], set(_EVENT_FIELDS) if mode == "rsi_bollinger_events" else set()
    )
    sessions = tuple(calendar.sessions(start, end + timedelta(days=1)))
    if not sessions or (mode != "performance" and len(sessions) > 60):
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
        "state": "INVESTIGATE" if blocked or missing else "PASS_WITH_WARNINGS",
        "blocked": blocked,
        "warnings": inputs.warnings,
        "missing_sessions": missing,
        "measurements": result,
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
