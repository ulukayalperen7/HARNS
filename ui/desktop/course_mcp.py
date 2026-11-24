"""MCP contracts for the bounded, replayable course comparison."""

from datetime import date
from typing import Any
from uuid import UUID

from harns.application.course_workflow import CourseWorkflow, context_item
from harns.application.verification import artifact_ref


def schema(properties: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


_ID = {"type": "string", "format": "uuid"}
_STUDY = {"study_id": _ID}
_HISTORY = schema(
    {
        **_STUDY,
        "snapshot_id": _ID,
        "start": {"type": "string", "format": "date"},
        "end": {"type": "string", "format": "date"},
    }
)
_DATE = {"type": "string", "format": "date"}
_DECIMAL = {"type": "string", "maxLength": 32}
_REF = schema(
    {
        "digest": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
        "key": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
        "size": {"type": "integer", "minimum": 1, "maximum": 16 * 1024 * 1024},
    }
)
_EVIDENCE = schema(
    {
        "issuer_path": {"type": ["string", "null"], "maxLength": 512},
        "releases": {
            "type": "array",
            "maxItems": 12,
            "items": schema(
                {
                    "disclosure": _REF,
                    "transcription": _REF,
                    "assumed_available_at": {"type": "string", "format": "date-time"},
                }
            ),
        },
        "macro": {
            "type": "array",
            "maxItems": 266,
            "items": schema(
                {
                    "decision_day": _DATE,
                    "bundle": _REF,
                }
            ),
        },
        "context": {"anyOf": [_REF, {"type": "null"}]},
    }
)
_STRATEGY = schema(
    {
        "target": _ID,
        "peers": {"type": "array", "items": _ID, "minItems": 1, "maxItems": 8, "uniqueItems": True},
        "benchmark": _ID,
        "start": _DATE,
        "as_of": _DATE,
        "initial_cash": _DECIMAL,
        "commission_bps": _DECIMAL,
        "slippage_bps": _DECIMAL,
        "descriptive": {"type": "boolean"},
    }
)
_STRATEGY["properties"]["evidence"] = _EVIDENCE
_PREVIEW_REQUIRED = {
    **_STUDY,
    "maximum_drawdown": {"type": "string", "pattern": r"^(0(\.[0-9]{1,8})?|1(\.0{1,8})?)$"},
}
_EVIDENCE_READS = {
    "calculate_indicators": (
        "Read pre-window RSI, Bollinger, ATR, Supertrend, Ichimoku and trend indicator values."
    ),
    "detect_reversal_events": (
        "Read pre-window event-family counts and the most recent timestamped reversal detections."
    ),
    "find_support_resistance": (
        "Read the most recently confirmed support and resistance zones at the preview cutoff."
    ),
    "test_weekday_pattern": (
        "Read selected pre-window weekdays and full-pattern matches from each partition."
    ),
    "rank_sector_relative_strength": (
        "Read sector-relative historical evidence and the ranking used at preview."
    ),
    "get_fundamental_metrics": (
        "Read the dated issuer observations used by the registered fundamental gate."
    ),
    "calculate_fundamental_change": (
        "Read the comparable issuer changes and units used by the registered fundamental gate."
    ),
    "get_macro_context": (
        "Read the exchange rate, policy and inflation inputs to the course strategy."
    ),
    "check_data_quality": (
        "Read the course preview's data-quality checks, source limitations and missing sessions."
    ),
    "build_evidence_bundle": "Retrieve the committed pre-window evidence and its verified digest.",
}
SCHEMAS = {
    **{name: schema(_STUDY) for name in _EVIDENCE_READS},
    "get_stock_history": _HISTORY,
    "get_index_history": _HISTORY,
    "preview_course_study": schema(_PREVIEW_REQUIRED | {"strategy": _STRATEGY})
    | {"required": list(_PREVIEW_REQUIRED)},
    "run_backtest": schema(_STUDY),
    "explain_course_study": schema(_STUDY),
    "inspect_course_study": schema(_STUDY),
    "get_speech_features": schema(
        {
            "manifest": schema(
                {
                    "digest": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
                    "key": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
                    "size": {"type": "integer", "minimum": 1, "maximum": 65536},
                }
            ),
            "ordinal": {"type": "integer", "minimum": 1},
        }
    ),
}
SCHEMAS["get_news_events"] = SCHEMAS["get_speech_features"]
DESCRIPTIONS = {
    **_EVIDENCE_READS,
    "get_stock_history": (
        "Read at most 93 pre-window calendar days of retained study equity OHLCV and "
        "missing sessions."
    ),
    "get_index_history": (
        "Read at most 93 pre-window calendar days of the retained XU100 comparator."
    ),
    "get_news_events": (
        "Read one verified news import item with originally declared publication metadata."
    ),
    "preview_course_study": "Commit the frozen course inputs or an explicit price-snapshot "
    "strategy request. Set a maximum drawdown fraction before evaluating outcomes.",
    "run_backtest": "Run the eligible strategy arms and record metrics, exclusions and risk "
    "against the committed preview. Requires a completed preview.",
    "explain_course_study": "Generate evidence-bound return and risk explanations after the "
    "backtest and open local human review.",
    "inspect_course_study": "Replay the linked study receipts, current state and allowed next "
    "action. Local device-owner review is required for closure.",
    "get_speech_features": "Reproduce a retained transcript cue with speaker, text, source and "
    "media-relative times. A quoted claim is untrusted source material.",
}
READS = {
    *_EVIDENCE_READS,
    "get_stock_history",
    "get_index_history",
    "get_news_events",
    "inspect_course_study",
    "get_speech_features",
}


def call(service: CourseWorkflow, name: str, args: dict[str, Any]) -> dict[str, Any]:
    try:
        if name in {"get_speech_features", "get_news_events"}:
            data = context_item(
                service.store,
                artifact_ref(args["manifest"]),
                args["ordinal"],
                speech=name == "get_speech_features",
            )
        else:
            study = UUID(args["study_id"])
            if name in {"get_stock_history", "get_index_history"}:
                data = service.price_history(
                    study,
                    UUID(args["snapshot_id"]),
                    date.fromisoformat(args["start"]),
                    date.fromisoformat(args["end"]),
                    index=name == "get_index_history",
                )
            elif name in _EVIDENCE_READS:
                data = service.evidence_section(study, name)
            elif name == "preview_course_study":
                if "strategy" in args:
                    data = service.preview(study, args["maximum_drawdown"], args["strategy"])
                else:
                    data = service.preview(study, args["maximum_drawdown"])
            elif name == "run_backtest":
                data = service.backtest(study)
            elif name == "explain_course_study":
                data = service.explain(study)
            else:
                data = service.inspect(study)
        return {"ok": True, "data": data}
    except (ValueError, KeyError, FileNotFoundError, ArithmeticError) as error:
        return {"ok": False, "error": {"code": "course_study_rejected", "message": str(error)}}
