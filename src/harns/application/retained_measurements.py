"""Select intact measurement summaries from a reproduced research report."""

import json
import re
from typing import Any
from uuid import UUID

from harns.application.verification import artifact_ref, require_fields, require_string
from harns.domain.reference import identifier

CATALOG_TOOL = "get_measurement_catalog"
SUMMARIES_TOOL = "get_measurement_summaries"
MAX_PAGE_ROWS = 20
MAX_PAGE_BYTES = 16 * 1024
_FILTERS = {"family", "cohort", "period", "horizon"}
_WEEKDAY = "weekday_pattern_event_study"
_TECHNICAL = "technical_event_catalog_study"


def _schema(properties: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


MEASUREMENT_SCHEMAS = {
    CATALOG_TOOL: _schema({"run_id": {"type": "string"}}),
    SUMMARIES_TOOL: _schema(
        {
            "run_id": {"type": "string"},
            "report_digest": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
            "filters": _schema(
                {
                    "family": {"type": ["string", "null"], "maxLength": 128},
                    "cohort": {"type": ["string", "null"], "maxLength": 128},
                    "period": {"type": ["string", "null"], "maxLength": 128},
                    "horizon": {"type": ["integer", "null"], "minimum": 1, "maximum": 252},
                }
            ),
            "offset": {"type": "integer", "minimum": 0},
            "limit": {"type": "integer", "minimum": 1, "maximum": MAX_PAGE_ROWS},
        }
    ),
}
MEASUREMENT_DESCRIPTIONS = {
    CATALOG_TOOL: (
        "Read measurement selectors and the report digest from a saved weekday or technical "
        "analysis. Use the lifecycle run ID. Check availability and select only listed values."
    ),
    SUMMARIES_TOOL: (
        "Read exact saved measurement rows with the catalog's report digest. Use null for "
        "each unfiltered field. For weekday only filter period. Preserve units and counts; "
        "follow next_offset for another page."
    ),
}


class MeasurementQueryError(ValueError):
    """A measurement selector error with a safe client-facing message."""


def _run_id(value: object) -> UUID:
    run_id = UUID(require_string(value))
    identifier(run_id)
    return run_id


def catalog_request(value: object) -> UUID:
    return _run_id(require_fields(value, {"run_id"})["run_id"])


def summary_request(value: object) -> tuple[UUID, str, dict[str, object], int, int]:
    fields = require_fields(value, {"run_id", "report_digest", "filters", "offset", "limit"})
    run_id = _run_id(fields["run_id"])
    digest = require_string(fields["report_digest"])
    if re.fullmatch(r"[0-9a-f]{64}", digest) is None:
        raise MeasurementQueryError("Use the report digest returned by the measurement catalog.")
    filters = require_fields(fields["filters"], _FILTERS)
    for key in ("family", "cohort", "period"):
        item = filters[key]
        if item is not None and (not isinstance(item, str) or not 1 <= len(item) <= 128):
            raise MeasurementQueryError("Use exact filter values from the measurement catalog.")
    horizon = filters["horizon"]
    if horizon is not None and (type(horizon) is not int or not 1 <= horizon <= 252):
        raise MeasurementQueryError("The horizon must be a session count from the catalog.")
    offset, limit = fields["offset"], fields["limit"]
    if (
        type(offset) is not int
        or offset < 0
        or type(limit) is not int
        or not 1 <= limit <= MAX_PAGE_ROWS
    ):
        raise MeasurementQueryError("Use a nonnegative offset and a page size from 1 to 20.")
    return run_id, digest, filters, offset, limit


def _measurements(view: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    result = view["result"]
    source = view.get("source_run")
    workflow = None if result is None else result["workflow"]
    if workflow not in {None, _WEEKDAY, _TECHNICAL}:
        raise MeasurementQueryError("Measurement lookup supports weekday and technical studies.")
    digest = None if source is None else artifact_ref(source["report"]).digest
    measures = None if result is None else result["measurements"]
    analytical_state = view.get("analytical_state")
    if measures is None:
        status = "blocked" if analytical_state == "ANALYSIS_UNSAFE" else "unavailable"
        rows: list[dict[str, Any]] = []
    else:
        status = "available"
        rows = measures["summaries"]
    return {
        "status": status,
        "run_id": view["run"]["run_id"],
        "source_run_id": None if source is None else source["run_id"],
        "snapshot_ids": [] if source is None else source["snapshot_ids"],
        "report_digest": digest,
        "workflow": workflow,
        "symbol": None if result is None else result["symbol"],
        "return_unit": None if result is None else result["return_unit"],
        "analytical_state": analytical_state,
        "blocked_reasons": [] if result is None else result["blocked_reasons"],
        "full_catalog_count": len(rows),
    }, rows


def measurement_catalog(view: dict[str, Any]) -> dict[str, Any]:
    metadata, rows = _measurements(view)
    families: dict[str, set[str]] = {}
    if metadata["workflow"] == _TECHNICAL:
        for row in rows:
            families.setdefault(row["family"], set()).add(row["cohort"])
    return {
        **metadata,
        "families": [
            {"family": name, "cohorts": sorted(cohorts)}
            for name, cohorts in sorted(families.items())
        ],
        "periods": list(dict.fromkeys(row["period"] for row in rows)),
        "horizons": sorted({row["horizon"] for row in rows if "horizon" in row}),
    }


def measurement_summaries(
    view: dict[str, Any],
    digest: str,
    filters: dict[str, object],
    offset: int,
    limit: int,
) -> dict[str, Any]:
    metadata, rows = _measurements(view)
    if digest != metadata["report_digest"]:
        raise MeasurementQueryError("The report digest differs. Refresh the measurement catalog.")
    selected = {key: value for key, value in filters.items() if value is not None}
    matching = [
        (index, row)
        for index, row in enumerate(rows)
        if all(row.get(key) == value for key, value in selected.items())
    ]
    if metadata["status"] == "available" and selected and not matching:
        raise MeasurementQueryError("This filter combination is absent from the report catalog.")
    if offset > len(matching):
        raise MeasurementQueryError("The offset is outside the selected measurement rows.")
    page = [{"index": index, "summary": row} for index, row in matching[offset : offset + limit]]
    while True:
        end = offset + len(page)
        result = {
            **metadata,
            "matched_count": len(matching),
            "returned_count": len(page),
            "next_offset": end if end < len(matching) else None,
            "rows": page,
        }
        payload = json.dumps({"ok": True, "data": result}, allow_nan=False).encode()
        if len(payload) <= MAX_PAGE_BYTES:
            return result
        if len(page) <= 1:
            raise MeasurementQueryError("A saved measurement exceeds the page size limit.")
        page.pop()
