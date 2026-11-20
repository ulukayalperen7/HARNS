"""Escaped presentation of verified retained-scenario inspection values."""

import json
from html import escape
from typing import Any


def _text(value: object) -> str:
    return escape("—" if value is None else str(value))


def _label(value: str) -> str:
    return escape(value.replace("_", " "))


def _values(value: object, budget: list[int], depth: int = 0) -> str:
    if budget[0] <= 0 or depth > 6:
        return "<p>Additional values are retained in complete source data below.</p>"
    budget[0] -= 1
    if isinstance(value, dict):
        parts = []
        for key, item in value.items():
            if budget[0] <= 0:
                parts.append("<p>Additional fields are retained in complete source data.</p>")
                break
            budget[0] -= 1
            if isinstance(item, (list, dict)):
                parts.extend(("<h3>", _label(key), "</h3>", _values(item, budget, depth + 1)))
            else:
                parts.extend(("<dl><dt>", _label(key), "</dt><dd>", _text(item), "</dd></dl>"))
        return "".join(parts) or "<p>No values recorded.</p>"
    if isinstance(value, list):
        if not value:
            return "<p>No entries recorded.</p>"
        rows = value[:40]
        if all(isinstance(row, dict) for row in rows):
            columns = list(dict.fromkeys(key for row in rows for key in row))[:12]
            parts = ["<div class='table-scroll'><table><thead><tr>"]
            parts.extend("<th scope='col'>" + _label(key) + "</th>" for key in columns)
            parts.append("</tr></thead><tbody>")
            shown = 0
            for row in rows:
                if budget[0] <= 0:
                    break
                budget[0] -= 1
                parts.append("<tr>")
                for key in columns:
                    item = row.get(key)
                    parts.extend(("<td>", _values(item, budget, depth + 1), "</td>"))
                parts.append("</tr>")
                shown += 1
            parts.append("</tbody></table></div>")
            if shown < len(value) or any(len(row) > len(columns) for row in rows):
                parts.append(
                    "<p>Table preview is bounded. All entries are in complete source data.</p>"
                )
            return "".join(parts)
        parts = ["<ul>"]
        shown = 0
        for item in rows:
            if budget[0] <= 0:
                break
            parts.extend(("<li>", _values(item, budget, depth + 1), "</li>"))
            shown += 1
        parts.append("</ul>")
        if shown < len(value):
            parts.append("<p>Additional entries are retained in complete source data.</p>")
        return "".join(parts)
    return _text(value)


def render_scenario_report(view: dict[str, Any], *, study_kind: str | None = None) -> str:
    request, run = view["request"], view["run"]
    result = view.get("result")
    kind = request["kind"] if study_kind is None else study_kind
    source_id = (
        request["source_run_id"]
        if study_kind is None
        else (view.get("source_run") or {}).get("run_id")
    )
    cutoff = request["as_of"] if study_kind is None else request["parameters"]["as_of"]
    title = "Retained study review" if study_kind is None else "Technical event study"
    source_json = json.dumps(result, indent=2, ensure_ascii=False)
    transcript_json = json.dumps(view.get("transcript"), indent=2, ensure_ascii=False)
    if (
        len(source_json.encode()) > 16 * 1024 * 1024
        or len(transcript_json.encode()) > 4 * 1024 * 1024
    ):
        raise ValueError("desktop report size limit")
    parts = [
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width, initial-scale=1'>",
        "<title>HARNS retained study</title><style>",
        "body{font:15px/1.6 -apple-system,sans-serif;color:#27342f;background:#faf9f5;"
        "padding:28px;max-width:1100px;margin:auto}",
        "h1,h2,h3{line-height:1.3}h1{font-family:Georgia,serif}"
        "h2{margin-top:32px}h3{font-size:15px;text-transform:capitalize}"
        "pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#efeee8;padding:16px}",
        "dt{font-weight:700}dd{margin:0 0 12px}aside{padding:16px;"
        "border-left:3px solid #987327;background:#fcf8eb}",
        "dl{display:grid;grid-template-columns:minmax(120px,1fr) 2fr;gap:12px;"
        "padding:8px 0;border-bottom:1px solid #e2e3da}dd{overflow-wrap:anywhere}"
        "table{border-collapse:collapse;width:100%;font-size:13px}th,td{padding:10px;"
        "border-bottom:1px solid #d7ddd5;text-align:left;vertical-align:top}"
        "th{background:#eaf0e9;text-transform:capitalize}.table-scroll{overflow:auto}"
        "details{margin:20px 0;border-top:1px solid #d7ddd5;padding-top:16px}"
        "summary{cursor:pointer}",
        "</style></head><body><h1>",
        escape(title),
        " · ",
        escape(str(kind)),
        "</h1>",
        "<aside>This document presents verified retained measurements. "
        "Historical source eligibility and human review are not established. "
        "This is not investment advice.</aside><dl>",
    ]
    for label, value in (
        ("Run", run["run_id"]),
        ("Source study", source_id),
        ("Analysis cutoff", cutoff),
        ("Lifecycle", run["state"]),
        ("Assessment", run["assessment"]),
        ("Analytical state", view.get("analytical_state")),
        ("Verification scope", view["verification_scope"]),
    ):
        parts.extend(("<dt>", escape(label), "</dt><dd>", escape(str(value)), "</dd>"))
    parts.append("</dl>")
    if result is None:
        parts.append(
            "<p>No verified financial conclusion is available for this operational state.</p>"
        )
    else:
        budget = [800]
        for label, key in (
            ("Pinned parameters", "parameters"),
            ("Quality blocks", "blocked_reasons"),
            ("Source diagnostics", "quality_diagnostics"),
            ("Warnings", "warnings"),
            ("Measurements", "measurements"),
        ):
            parts.extend(
                (
                    "<h2>",
                    label,
                    "</h2>",
                    _values(result.get(key), budget),
                )
            )
    parts.extend(
        (
            "<details><summary>Complete verified source data</summary><pre>",
            escape(source_json),
            "</pre></details><details><summary>Registered tool receipts</summary><pre>",
            escape(transcript_json),
            "</pre></details></body></html>",
        )
    )
    return "".join(parts)
