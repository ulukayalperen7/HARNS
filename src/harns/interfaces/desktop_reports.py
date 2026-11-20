"""Escaped presentation of verified retained-scenario inspection values."""

import json
from collections import Counter
from decimal import Decimal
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


def _percentage(value: object, unit: str) -> str:
    if value is None:
        return "—"
    return f"{Decimal(str(value)) * 100:.2f}{unit}"


def _catchup_tables(measurements: dict[str, Any]) -> str:
    sections: list[str] = []
    periods = measurements.get("periods")
    samples = (
        [
            ("In sample" if part["period"] == "in_sample" else "Out of sample", part["result"])
            for part in periods
        ]
        if isinstance(periods, list)
        else [("Selected range", measurements)]
    )
    for label, sample in samples:
        sections.extend(
            (
                "<h2>",
                _text(label),
                "</h2>",
                "<p>Ranking session ",
                _text(sample.get("latest_session")),
                "</p>",
            )
        )
        sections.append("<h3>20-session ranking</h3>")
        if sample["ranking"]:
            sections.append(
                "<div class='table-scroll'><table><thead><tr><th scope='col'>Ticker</th>"
                "<th scope='col'>Stock return</th><th scope='col'>Median reference return</th>"
                "<th scope='col'>Gap</th></tr></thead><tbody>"
            )
            for row in sample["ranking"]:
                sections.append(
                    "<tr><th scope='row'>"
                    + _text(row["symbol"])
                    + "</th><td>"
                    + _percentage(row["stock_return"], "%")
                    + "</td><td>"
                    + _percentage(row["reference_return"], "%")
                    + "</td><td>"
                    + _percentage(row["gap"], " pp")
                    + "</td></tr>"
                )
            sections.append("</tbody></table></div>")
        else:
            sections.append("<p>No ranking was available for this range.</p>")
        sections.append("<h3>5, 10 and 20-session outcomes</h3>")
        if not sample["events"]:
            sections.append("<p>No eligible lag events in this range.</p>")
        if not sample["summaries"]:
            continue
        continued_underperformance = Counter(
            (event["symbol"], outcome["horizon"])
            for event in sample["events"]
            for outcome in event["outcomes"]
            if outcome["relative_return"] is not None and Decimal(outcome["relative_return"]) < 0
        )
        sections.append(
            "<div class='table-scroll'><table><thead><tr><th scope='col'>Ticker</th>"
            "<th scope='col'>Sessions</th><th scope='col'>Completed</th>"
            "<th scope='col'>Incomplete</th><th scope='col'>Positive relative return</th>"
            "<th scope='col'>Full gap closure</th><th scope='col'>Gap stayed open</th>"
            "<th scope='col'>Continued underperformance</th>"
            "</tr></thead><tbody>"
        )
        for row in sample["summaries"]:
            cells = (
                _text(row["horizon"]),
                _text(row["completed"]),
                _text(row["incomplete"]),
                _text(row["positive"])
                + " · "
                + _percentage(row["positive_relative_return_rate"], "%"),
                _text(row["closed_gaps"]) + " · " + _percentage(row["gap_closure_rate"], "%"),
                _text(row["unclosed_gaps"]) + " · " + _percentage(row["unclosed_gap_rate"], "%"),
                _text(continued_underperformance[(row["symbol"], row["horizon"])]),
            )
            sections.extend(
                (
                    "<tr><th scope='row'>",
                    _text(row["symbol"]),
                    "</th><td>",
                    "</td><td>".join(cells),
                    "</td></tr>",
                )
            )
        sections.append("</tbody></table></div>")
    return "".join(sections)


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
    if study_kind == "catch-up":
        title = "Sector catch-up study"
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
    if study_kind == "catch-up":
        reference = request["parameters"]["reference"]
        reference_label = (
            "Median of the selected group, including the target"
            if reference == "selected_group"
            else "Median of the other selected peers, excluding the target"
        )
        parts.extend(
            (
                "<h2>Reference</h2><p>",
                reference_label,
                ".</p>",
                "<p>Eligible historical events are selected by the pinned lag threshold and "
                "a positive median reference return. Counts separate positive relative return "
                "from full closure of the original gap. Continued underperformance counts "
                "completed windows with a negative relative return. This describes the "
                "selected events and does not estimate a population false-positive rate.</p>",
                "<aside>Lag cause and candidate status remain unclassified. "
                "Comparable fundamentals and macro evidence are required to assess them.</aside>",
            )
        )
        if isinstance(result, dict) and isinstance(result.get("measurements"), dict):
            parts.append(_catchup_tables(result["measurements"]))
    if result is None:
        parts.append(
            "<p>No verified financial conclusion is available for this operational state.</p>"
        )
    else:
        budget = [800]
        blocks: tuple[tuple[str, str], ...] = (
            ("Pinned parameters", "parameters"),
            ("Quality blocks", "blocked_reasons"),
        )
        if study_kind == "catch-up":
            blocks += (
                ("Session coverage", "calendar_coverage"),
                ("Retained sources", "source_quality"),
                ("Warnings", "warnings"),
            )
        else:
            blocks += (
                ("Source diagnostics", "quality_diagnostics"),
                ("Warnings", "warnings"),
                ("Measurements", "measurements"),
            )
        for label, key in blocks:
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
