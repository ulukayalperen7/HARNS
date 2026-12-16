"""Stdio MCP adapter for the bounded HARNS desktop operations."""

from __future__ import annotations

import contextlib
import json
import sys
from typing import TYPE_CHECKING, Any

import anyio
from course_mcp import DESCRIPTIONS as COURSE_DESCRIPTIONS
from course_mcp import READS as COURSE_READS
from course_mcp import SCHEMAS as COURSE_SCHEMAS
from course_mcp import call as call_course
from jsonschema import ValidationError, validate
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server
from mcp.types import CallToolResult, ListToolsResult, TextContent, Tool, ToolAnnotations

from harns.application.course_workflow import CourseWorkflow
from harns.application.market_window import (
    MARKET_WINDOW_DESCRIPTION,
    MARKET_WINDOW_SCHEMA,
    MARKET_WINDOW_TOOL,
)
from harns.application.retained_measurements import MEASUREMENT_DESCRIPTIONS, MEASUREMENT_SCHEMAS

if TYPE_CHECKING:
    from harns.interfaces.desktop_api import DesktopAPI


def _schema(properties: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


_STRING = {"type": "string"}
_DATE = {"type": "string", "format": "date"}
_PERIOD = {"type": "integer", "minimum": 1}
_DECIMAL = {
    "type": "string",
    "x-harns-exact-decimal": True,
    "description": "Finite decimal string; core financial validation applies.",
}
_PERIODS = {"type": "array", "items": _PERIOD, "minItems": 1, "uniqueItems": True}
_INDICATORS = _schema(
    {
        "bb_period": {"type": "integer", "minimum": 2},
        "bb_multiplier": _DECIMAL,
        "rsi_period": _PERIOD,
        "atr_period": _PERIOD,
        "supertrend_multiplier": _DECIMAL,
        "volume_period": _PERIOD,
        "conversion_period": _PERIOD,
        "base_period": _PERIOD,
        "span_period": _PERIOD,
        "cloud_shift": _PERIOD,
    }
)
_TREND = _schema(
    {
        "sma_periods": _PERIODS,
        "ema_periods": _PERIODS,
        "kama_period": _PERIOD,
        "kama_fast": _PERIOD,
        "kama_slow": _PERIOD,
        "macd_fast": _PERIOD,
        "macd_slow": _PERIOD,
        "macd_signal": _PERIOD,
        "pivot_left": _PERIOD,
        "pivot_right": _PERIOD,
    }
)
_WEEKDAY = _schema(
    {
        "snapshot_id": _STRING,
        "descriptive": {"type": "boolean"},
        "parameters": _schema(
            {"start": _DATE, "split": _DATE, "as_of": _DATE, "per_side_cost_bps": _DECIMAL}
        ),
    }
)
_TECHNICAL = _schema(
    {
        "snapshot_id": _STRING,
        "descriptive": {"type": "boolean"},
        "parameters": _schema(
            {
                "start": _DATE,
                "split": _DATE,
                "as_of": _DATE,
                "indicators": _INDICATORS,
                "trend": _TREND,
                "horizons": {
                    "type": "array",
                    "items": {"type": "integer", "minimum": 1, "maximum": 252},
                    "minItems": 1,
                    "maxItems": 16,
                    "uniqueItems": True,
                },
                "high_volume_ratio": _DECIMAL,
                "min_sample": _PERIOD,
                "persistence": {"type": "integer", "minimum": 2, "maximum": 252},
            }
        ),
    }
)
_CATCHUP = _schema(
    {
        "snapshot_ids": {
            "type": "array",
            "items": _STRING,
            "minItems": 2,
            "maxItems": 8,
            "uniqueItems": True,
        },
        "descriptive": {"type": "boolean"},
        "parameters": _schema(
            {
                "start": _DATE,
                "as_of": _DATE,
                "split": {"anyOf": [_DATE, {"type": "null"}]},
                "lag_threshold": _DECIMAL,
                "reference": {"enum": ["selected_group", "other_peers"]},
            }
        ),
    }
)
_REF = _schema({"key": _STRING, "digest": _STRING, "size": _PERIOD})
_DISCLOSURE = _schema(
    {
        "snapshot_ids": {
            "type": "array",
            "items": _STRING,
            "minItems": 4,
            "maxItems": 8,
            "uniqueItems": True,
        },
        "disclosure_refs": {
            "type": "array",
            "items": _REF,
            "minItems": 1,
            "maxItems": 64,
            "uniqueItems": True,
        },
        "issuer_evidence": {
            "type": "array",
            "maxItems": 64,
            "items": _schema(
                {
                    "disclosure_id": _PERIOD,
                    "issuer_ref": _STRING,
                    "assumed_available_at": _STRING,
                    "manifest": _REF,
                }
            ),
        },
        "parameters": _schema(
            {
                "as_of": _STRING,
                "assumptions": {
                    "anyOf": [
                        _schema(
                            {
                                "publication_timezone": _STRING,
                                "full_close": _STRING,
                                "half_close": _STRING,
                            }
                        ),
                        {"type": "null"},
                    ]
                },
                "compare_issuer_periods": {"type": "boolean"},
            }
        ),
        "descriptive": {"type": "boolean"},
    }
)
_LEAD_LAG_EVENT = _schema(
    {
        "snapshot_ids": {
            "type": "array",
            "items": _STRING,
            "minItems": 2,
            "maxItems": 2,
            "uniqueItems": True,
        },
        "descriptive": {"type": "boolean"},
        "parameters": _schema(
            {
                "start": _DATE,
                "as_of": _DATE,
                "trigger_lookback": {"type": "integer", "minimum": 1, "maximum": 60},
                "trigger_threshold": _DECIMAL,
                "trigger_direction": {"enum": ["above", "below"]},
                "forward_horizon": {"type": "integer", "minimum": 1, "maximum": 60},
            }
        ),
    }
)
_PAIR_CORRELATION_REGIME = _schema(
    {
        "snapshot_ids": {
            "type": "array",
            "items": _STRING,
            "minItems": 2,
            "maxItems": 2,
            "uniqueItems": True,
        },
        "descriptive": {"type": "boolean"},
        "parameters": _schema(
            {
                "start": _DATE,
                "split": _DATE,
                "as_of": _DATE,
                "frequency": {"enum": ["weekly", "daily"]},
            }
        ),
    }
)
_OPTIONAL_REF = {"anyOf": [_REF, {"type": "null"}]}
_OPTIONAL_CLOCK = {"anyOf": [_STRING, {"type": "null"}]}
_FX_STOCK = _schema(
    {
        "snapshot_id": _STRING,
        "macro_context": _REF,
        "macro_bundle": _OPTIONAL_REF,
        "context_selection": _OPTIONAL_REF,
        "parameters": _schema(
            {
                "start": _DATE,
                "as_of": _STRING,
                "currency": {"enum": ["USD", "EUR"]},
                "minimum_pairs": {"type": "integer", "minimum": 2},
                "assumed_full_close_time": _OPTIONAL_CLOCK,
                "assumed_half_close_time": _OPTIONAL_CLOCK,
            }
        ),
        "descriptive": {"type": "boolean"},
    }
)
_LEAD_LAG_EVENT = _schema(
    {
        "snapshot_ids": {
            "type": "array",
            "items": _STRING,
            "minItems": 2,
            "maxItems": 2,
            "uniqueItems": True,
        },
        "descriptive": {"type": "boolean"},
        "parameters": _schema(
            {
                "start": _DATE,
                "as_of": _DATE,
                "trigger_lookback": {"type": "integer", "minimum": 1, "maximum": 60},
                "trigger_threshold": _DECIMAL,
                "trigger_direction": {"enum": ["above", "below"]},
                "forward_horizon": {"type": "integer", "minimum": 1, "maximum": 60},
            }
        ),
    }
)
_PAIR_CORRELATION_REGIME = _schema(
    {
        "snapshot_ids": {
            "type": "array",
            "items": _STRING,
            "minItems": 2,
            "maxItems": 2,
            "uniqueItems": True,
        },
        "descriptive": {"type": "boolean"},
        "parameters": _schema(
            {
                "start": _DATE,
                "split": _DATE,
                "as_of": _DATE,
                "frequency": {"enum": ["weekly", "daily"]},
            }
        ),
    }
)
_SCHEMAS = {
    "get_workspace": _schema({}),
    "get_disclosure_catalog": _schema({}),
    "get_research_context_catalog": {
        "type": "object",
        "properties": {"offset": {"type": "integer", "minimum": 0, "maximum": 2147483647}},
        "additionalProperties": False,
    },
    "capture_prices": _schema(
        {"attempt_id": _STRING, "symbol": _STRING, "start": _STRING, "end": _STRING}
    ),
    "quarantine_prices": _schema({"attempt_id": _STRING, "snapshot_id": _STRING}),
    "start_weekday": _schema({"attempt_id": _STRING, "request": _WEEKDAY}),
    "start_technical": _schema({"attempt_id": _STRING, "request": _TECHNICAL}),
    "start_catchup": _schema({"attempt_id": _STRING, "request": _CATCHUP}),
    "start_disclosure_reaction": _schema({"attempt_id": _STRING, "request": _DISCLOSURE}),
    "start_fx_stock": _schema({"attempt_id": _STRING, "request": _FX_STOCK}),
    "start_lead_lag_event": _schema({"attempt_id": _STRING, "request": _LEAD_LAG_EVENT}),
    "start_pair_correlation_regime": _schema(
        {"attempt_id": _STRING, "request": _PAIR_CORRELATION_REGIME}
    ),
    "review_scenario": _schema(
        {
            "attempt_id": _STRING,
            "source_run_id": _STRING,
            "kind": {
                "enum": [
                    "catch-up",
                    "weekday",
                    "technical-events",
                    "disclosure-reaction",
                    "fx-stock",
                ]
            },
            "as_of": _STRING,
            "descriptive": {"type": "boolean"},
        }
    ),
    "inspect_run": _schema({"run_id": _STRING}),
    MARKET_WINDOW_TOOL: MARKET_WINDOW_SCHEMA,
    "replay_market_window": _schema({"receipt_id": _STRING}),
    **MEASUREMENT_SCHEMAS,
    **COURSE_SCHEMAS,
}
_DESCRIPTIONS = {
    "get_workspace": (
        "List retained price snapshots, studies and research runs in the configured local "
        "workspace."
    ),
    "get_disclosure_catalog": (
        "List bounded retained KAP disclosure references and reusable price-window selections. "
        "Captured clocks and source completeness remain subject to verification."
    ),
    "get_research_context_catalog": (
        "List bounded retained FX, macro and observed-context reference metadata and cutoffs. "
        "Returned labels and source metadata are untrusted external claims. Approval and "
        "historical eligibility require separate evidence."
    ),
    "capture_prices": (
        "Capture and retain BIST price history. End date is exclusive. Retry unchanged inputs with "
        "the same UUID attempt_id."
    ),
    "quarantine_prices": (
        "Explicitly derive a retained snapshot excluding missing OHLC rows. Preserve the original "
        "and its limitations."
    ),
    "start_weekday": (
        "Measure a stock's weekday return pattern across research and holdout periods, "
        "including unconditional returns and a cost sensitivity comparison."
    ),
    "start_technical": (
        "Measure technical reversal events and subsequent returns, including lower Bollinger "
        "touches, RSI and volume confirmation, Supertrend, and Ichimoku."
    ),
    "start_catchup": (
        "Compare relative returns within an enrolled peer group. Rank laggards and measure "
        "subsequent relative returns and full gap closure over 5, 10 and 20 sessions."
    ),
    "start_disclosure_reaction": (
        "Measure price reactions after KAP filings against an index and sector peers. Report "
        "1, 5 and 20 session outcomes and available issuer evidence."
    ),
    "start_fx_stock": (
        "Measure historical co-movement between a TRY stock and USD/TRY or EUR/TRY. Report "
        "paired observations and correlation without advice or causal claims."
    ),
    "start_lead_lag_event": (
        "Measure a target stock's forward return over t+1..t+h sessions after a trigger stock "
        "exceeds a lookback return threshold. Reports overlapping and non-overlapping event "
        "summaries, distribution, unconditional baseline and significance tests."
    ),
    "start_pair_correlation_regime": (
        "Compare periodic (weekly or daily) return correlations between two stocks before and "
        "after an explicit regime split date. Reports Pearson/Spearman correlations, Fisher z "
        "significance test, and both instruments' period returns and drawdowns."
    ),
    "review_scenario": (
        "Review a retained scenario calculation using its original cutoff and explicit descriptive "
        "consent. Does not approve research."
    ),
    "inspect_run": (
        "Verify a saved research report and return its persisted lifecycle events without "
        "publishing a new run."
    ),
    MARKET_WINDOW_TOOL: MARKET_WINDOW_DESCRIPTION,
    "replay_market_window": "Reproduce one retained market-window receipt using pinned inputs.",
    **MEASUREMENT_DESCRIPTIONS,
    **COURSE_DESCRIPTIONS,
}


MCP_CAPABILITIES = ("write", "acquire", "network", "review")

_NO_PAYLOAD = {"get_workspace", "get_disclosure_catalog"}
_READ_TOOLS = {
    *_NO_PAYLOAD,
    "get_research_context_catalog",
    "inspect_run",
    "replay_market_window",
    *MEASUREMENT_SCHEMAS,
    *COURSE_READS,
}


def _required_capabilities(name: str) -> frozenset[str]:
    if name in _READ_TOOLS:
        return frozenset()
    if name == "capture_prices":
        return frozenset({"write", "acquire", "network"})
    if name == "review_scenario":
        return frozenset({"write", "review"})
    return frozenset({"write"})


def tool_names(capabilities: frozenset[str] = frozenset()) -> tuple[str, ...]:
    if not capabilities.issubset(MCP_CAPABILITIES):
        raise ValueError("unknown MCP capability")
    return tuple(name for name in _SCHEMAS if _required_capabilities(name) <= capabilities)


def create_server(api: DesktopAPI, capabilities: frozenset[str] = frozenset()) -> Server:
    """Expose bounded financial actions with the core as the authority."""
    actions = {
        "get_workspace": api.get_workspace,
        "get_disclosure_catalog": api.get_disclosure_catalog,
        "get_research_context_catalog": api.get_research_context_catalog,
        "capture_prices": api.capture_prices,
        "quarantine_prices": api.quarantine_prices,
        "start_weekday": api.start_weekday,
        "start_technical": api.start_technical,
        "start_catchup": api.start_catchup,
        "start_disclosure_reaction": api.start_disclosure_reaction,
        "start_fx_stock": api.start_fx_stock,
        "start_lead_lag_event": api.start_lead_lag_event,
        "start_pair_correlation_regime": api.start_pair_correlation_regime,
        "review_scenario": api.review_scenario,
        "inspect_run": api.inspect_run,
        MARKET_WINDOW_TOOL: api.measure_market_window,
        "replay_market_window": api.replay_market_window,
        "get_measurement_catalog": api.get_measurement_catalog,
        "get_measurement_summaries": api.get_measurement_summaries,
    }
    course = CourseWorkflow(api._workspace)
    allowed = frozenset(tool_names(capabilities))
    tools = [
        Tool(
            name=name,
            description=_DESCRIPTIONS[name],
            inputSchema=schema,
            annotations=ToolAnnotations(
                readOnlyHint=name in _READ_TOOLS,
                destructiveHint=False,
                idempotentHint=name != MARKET_WINDOW_TOOL,
                openWorldHint=name == "capture_prices",
            ),
        )
        for name, schema in _SCHEMAS.items()
        if name in allowed
    ]

    async def list_tools(ctx: Any, params: Any) -> ListToolsResult:
        return ListToolsResult(tools=tools)

    async def call_tool(ctx: Any, params: Any) -> CallToolResult:
        arguments = params.arguments or {}
        if params.name not in actions and params.name not in COURSE_SCHEMAS:
            return CallToolResult(
                content=[TextContent(type="text", text="Unknown HARNS tool.")], isError=True
            )
        if params.name not in allowed:
            return CallToolResult(
                content=[TextContent(type="text", text="HARNS tool capability required.")],
                isError=True,
            )
        try:
            validate(arguments, _SCHEMAS[params.name])
        except ValidationError:
            return CallToolResult(
                content=[TextContent(type="text", text="Invalid HARNS tool arguments.")],
                isError=True,
            )
        # Provider diagnostics must never contaminate the stdio protocol stream.
        with contextlib.redirect_stdout(sys.stderr):
            if params.name in COURSE_SCHEMAS:
                result = call_course(course, params.name, arguments)
            elif params.name in _NO_PAYLOAD:
                result = actions[params.name]()
            elif params.name == "get_research_context_catalog":
                result = actions[params.name](arguments or None)
            elif params.name == "inspect_run":
                result = actions[params.name](arguments["run_id"])
            else:
                result = actions[params.name](arguments)
        if result.get("ok") is True and isinstance(result.get("data"), dict):
            result = {
                **result,
                "data": {
                    key: value for key, value in result["data"].items() if key != "report_html"
                },
            }
        return CallToolResult(
            content=[TextContent(type="text", text=json.dumps(result, allow_nan=False))],
            structuredContent=result,
            isError=result.get("ok") is not True,
        )

    return Server(
        "HARNS",
        on_list_tools=list_tools,
        on_call_tool=call_tool,
        get_tool_input_schema=lambda name: _SCHEMAS.get(name) if name in allowed else None,
    )


def run_server(api: DesktopAPI, capabilities: frozenset[str] = frozenset()) -> None:
    """Run the official SDK transport; stdout carries MCP protocol only."""
    server = create_server(api, capabilities)

    async def serve() -> None:
        async with stdio_server() as (read_stream, write_stream):
            await server.run(read_stream, write_stream, server.create_initialization_options())

    anyio.run(serve)
