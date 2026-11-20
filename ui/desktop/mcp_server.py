"""Stdio MCP adapter for the bounded HARNS desktop operations."""

from __future__ import annotations

import contextlib
import json
import sys
from typing import TYPE_CHECKING, Any

import anyio
from jsonschema import ValidationError, validate
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server
from mcp.types import CallToolResult, ListToolsResult, TextContent, Tool, ToolAnnotations

from harns.application.retained_measurements import MEASUREMENT_DESCRIPTIONS, MEASUREMENT_SCHEMAS

if TYPE_CHECKING:
    from harns.interfaces.desktop_api import DesktopAPI


def _schema(properties: dict[str, Any]) -> dict[str, Any]:
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


_STRING = {"type": "string"}
_DATE = {"type": "string", "format": "date"}
_PERIOD = {"type": "integer", "minimum": 1}
_DECIMAL = {"type": "string", "description": "Finite decimal string; core financial validation applies."}
_PERIODS = {"type": "array", "items": _PERIOD, "minItems": 1, "uniqueItems": True}
_INDICATORS = _schema({
    "bb_period": {"type": "integer", "minimum": 2}, "bb_multiplier": _DECIMAL,
    "rsi_period": _PERIOD, "atr_period": _PERIOD, "supertrend_multiplier": _DECIMAL,
    "volume_period": _PERIOD, "conversion_period": _PERIOD, "base_period": _PERIOD,
    "span_period": _PERIOD, "cloud_shift": _PERIOD,
})
_TREND = _schema({
    "sma_periods": _PERIODS, "ema_periods": _PERIODS,
    "kama_period": _PERIOD, "kama_fast": _PERIOD, "kama_slow": _PERIOD,
    "macd_fast": _PERIOD, "macd_slow": _PERIOD, "macd_signal": _PERIOD,
    "pivot_left": _PERIOD, "pivot_right": _PERIOD,
})
_WEEKDAY = _schema({
    "snapshot_id": _STRING, "descriptive": {"type": "boolean"},
    "parameters": _schema({"start": _DATE, "split": _DATE, "as_of": _DATE, "per_side_cost_bps": _DECIMAL}),
})
_TECHNICAL = _schema({
    "snapshot_id": _STRING, "descriptive": {"type": "boolean"},
    "parameters": _schema({
        "start": _DATE, "split": _DATE, "as_of": _DATE,
        "indicators": _INDICATORS, "trend": _TREND,
        "horizons": {"type": "array", "items": {"type": "integer", "minimum": 1, "maximum": 252}, "minItems": 1, "maxItems": 16, "uniqueItems": True},
        "high_volume_ratio": _DECIMAL, "min_sample": _PERIOD,
        "persistence": {"type": "integer", "minimum": 2, "maximum": 252},
    }),
})
_CATCHUP = _schema({
    "snapshot_ids": {"type": "array", "items": _STRING, "minItems": 2, "maxItems": 8, "uniqueItems": True},
    "descriptive": {"type": "boolean"},
    "parameters": _schema({
        "start": _DATE, "as_of": _DATE, "split": {"anyOf": [_DATE, {"type": "null"}]},
        "lag_threshold": _DECIMAL, "reference": {"enum": ["selected_group", "other_peers"]},
    }),
})
_SCHEMAS = {
    "get_workspace": _schema({}),
    "capture_prices": _schema({"attempt_id": _STRING, "symbol": _STRING, "start": _STRING, "end": _STRING}),
    "quarantine_prices": _schema({"attempt_id": _STRING, "snapshot_id": _STRING}),
    "start_weekday": _schema({"attempt_id": _STRING, "request": _WEEKDAY}),
    "start_technical": _schema({"attempt_id": _STRING, "request": _TECHNICAL}),
    "start_catchup": _schema({"attempt_id": _STRING, "request": _CATCHUP}),
    "review_scenario": _schema({"attempt_id": _STRING, "source_run_id": _STRING, "kind": {"enum": ["catch-up", "weekday", "technical-events", "disclosure-reaction", "fx-stock"]}, "as_of": _STRING, "descriptive": {"type": "boolean"}}),
    "inspect_run": _schema({"run_id": _STRING}),
    **MEASUREMENT_SCHEMAS,
}
_DESCRIPTIONS = {
    "get_workspace": "List retained price snapshots, studies and research runs in the configured local workspace.",
    "capture_prices": "Capture and retain BIST price history. End date is exclusive. Retry unchanged inputs with the same UUID attempt_id.",
    "quarantine_prices": "Explicitly derive a retained snapshot excluding missing OHLC rows. Preserve the original and its limitations.",
    "start_weekday": "Originate a deterministic weekday study from one retained snapshot. Request contains snapshot_id, parameters (start, split, as_of, per_side_cost_bps) and descriptive.",
    "start_technical": "Originate the deterministic full technical-event catalogue. Request contains snapshot_id, descriptive and complete TechnicalEventConfig parameters (start, split, as_of, indicators, trend, horizons, high_volume_ratio, min_sample, persistence).",
    "start_catchup": "Originate a fixed 20-session catch-up study over two to eight explicitly selected snapshots with 5/10/20-session outcomes. Preserve the same attempt UUID and input order on retry. Price-only results leave structural or temporary lag unclassified.",
    "review_scenario": "Review a retained scenario calculation using its original cutoff and explicit descriptive consent. Does not approve research.",
    "inspect_run": "Verify a saved research report and return its persisted lifecycle events without publishing a new run.",
    **MEASUREMENT_DESCRIPTIONS,
}


def create_server(api: DesktopAPI) -> Server:
    """Expose bounded financial actions with the core as the authority."""
    actions = {
        "get_workspace": api.get_workspace,
        "capture_prices": api.capture_prices,
        "quarantine_prices": api.quarantine_prices,
        "start_weekday": api.start_weekday,
        "start_technical": api.start_technical,
        "start_catchup": api.start_catchup,
        "review_scenario": api.review_scenario,
        "inspect_run": api.inspect_run,
        "get_measurement_catalog": api.get_measurement_catalog,
        "get_measurement_summaries": api.get_measurement_summaries,
    }
    reads = {"get_workspace", "inspect_run", *MEASUREMENT_SCHEMAS}
    tools = [Tool(name=name, description=_DESCRIPTIONS[name], inputSchema=schema,
                  annotations=ToolAnnotations(readOnlyHint=name in reads,
                                              destructiveHint=False, idempotentHint=True,
                                              openWorldHint=name == "capture_prices"))
             for name, schema in _SCHEMAS.items()]

    async def list_tools(ctx: Any, params: Any) -> ListToolsResult:
        return ListToolsResult(tools=tools)

    async def call_tool(ctx: Any, params: Any) -> CallToolResult:
        arguments = params.arguments or {}
        if params.name not in actions:
            return CallToolResult(content=[TextContent(type="text", text="Unknown HARNS tool.")], isError=True)
        try:
            validate(arguments, _SCHEMAS[params.name])
        except ValidationError:
            return CallToolResult(content=[TextContent(type="text", text="Invalid HARNS tool arguments.")], isError=True)
        # Provider diagnostics must never contaminate the stdio protocol stream.
        with contextlib.redirect_stdout(sys.stderr):
            if params.name == "get_workspace":
                result = actions[params.name]()
            elif params.name == "inspect_run":
                result = actions[params.name](arguments["run_id"])
            else:
                result = actions[params.name](arguments)
        if result.get("ok") is True and isinstance(result.get("data"), dict):
            result = {**result, "data": {key: value for key, value in result["data"].items() if key != "report_html"}}
        return CallToolResult(content=[TextContent(type="text", text=json.dumps(result, allow_nan=False))],
                              structuredContent=result, isError=result.get("ok") is not True)

    return Server("HARNS", on_list_tools=list_tools, on_call_tool=call_tool,
                  get_tool_input_schema=lambda name: _SCHEMAS.get(name))


def run_server(api: DesktopAPI) -> None:
    """Run the official SDK transport; stdout carries MCP protocol only."""
    server = create_server(api)

    async def serve() -> None:
        async with stdio_server() as (read_stream, write_stream):
            await server.run(read_stream, write_stream, server.create_initialization_options())

    anyio.run(serve)
