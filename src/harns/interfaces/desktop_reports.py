"""Escaped presentation of verified retained-scenario inspection values."""

import json
from collections import Counter
from collections.abc import Iterable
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


def _precise_percentage(value: object, unit: str) -> str:
    if value is None:
        return "—"
    converted = Decimal(str(value)) * 100
    if 0 < abs(converted) < Decimal("0.0001"):
        return f"{converted:.3E}{unit}"
    return f"{converted:.4f}{unit}"


def _table(columns: tuple[str, ...], rows: Iterable[tuple[object, ...]]) -> str:
    parts = ["<div class='table-scroll'><table><thead><tr>"]
    parts.extend("<th scope='col'>" + _text(label) + "</th>" for label in columns)
    parts.append("</tr></thead><tbody>")
    for label, *values in rows:
        parts.extend(("<tr><th scope='row'>", _text(label), "</th>"))
        parts.extend("<td>" + _text(value) + "</td>" for value in values)
        parts.append("</tr>")
    parts.append("</tbody></table></div>")
    return "".join(parts)


def _issuer_rows(attachments: list[dict[str, Any]]) -> Iterable[tuple[object, ...]]:
    for item in attachments:
        identity = item["disclosure_id"]
        packet = item["report"]
        if packet is None:
            yield identity, None, "Issuer evidence", None, None, None, item["exclusion_reason"]
            continue
        result = packet["result"]
        selected = [
            record
            for record in result["metrics"]
            if record["name"] == "net_debt_to_ebitda"
            or (
                record["name"] == "issuer_ebitda_margin"
                and record["context"]["period_basis"] == "quarter"
            )
        ]
        if not any(record["name"] == "issuer_ebitda_margin" for record in selected):
            yield (
                identity,
                None,
                "Standalone-quarter EBITDA margin",
                None,
                None,
                None,
                ("Standalone-quarter inputs unavailable"),
            )
        if not any(record["name"] == "net_debt_to_ebitda" for record in selected):
            yield (
                identity,
                None,
                "Computed net debt / TTM EBITDA",
                None,
                None,
                None,
                ("Comparable net debt and TTM inputs unavailable"),
            )
        for record in [*selected, *result["reported_ratios"]]:
            context = record["context"]
            name = {
                "issuer_ebitda_margin": "Standalone-quarter EBITDA margin",
                "net_debt_to_ebitda": "Computed net debt / TTM EBITDA",
                "reported_net_debt_to_ebitda": "Issuer-reported leverage",
            }[record["name"]]
            value = record["value"]
            if value is not None:
                value = (
                    _precise_percentage(value, "%")
                    if record["name"] == "issuer_ebitda_margin"
                    else f"{value}×"
                )
            basis = " · ".join(
                str(context[key] or "Unknown")
                for key in (
                    "currency",
                    "scope",
                    "accounting_basis",
                    "measurement_basis",
                    "price_level_date",
                )
            )
            pages = (
                str(record["page"])
                if "page" in record
                else ", ".join(
                    str(page) for page in sorted({source["page"] for source in record["inputs"]})
                )
            )
            yield (
                identity,
                context["period_end"],
                name,
                value,
                basis,
                pages,
                (record.get("reason") or "Descriptive source claim"),
            )


def _disclosure_tables(result: dict[str, Any]) -> str:
    parameters = result["parameters"]
    disclosures = result["disclosures"]
    parts = [
        "<h2>Disclosure coverage</h2><p>",
        _text(parameters["symbol"]),
        " compared with ",
        _text(parameters["benchmark"]),
        " and the median of ",
        _text(", ".join(parameters["peers"])),
        ".</p>",
        "<p>The filing clock is displayed as captured. Descriptive analysis uses the selected "
        "publication timezone and market close assumptions. Availability and revisions remain "
        "unverified for local KAP files.</p>",
        _table(
            ("KAP ID", "Captured clock", "Verified publication", "Verified availability", "Source"),
            (
                (
                    row["disclosure_id"],
                    row["reported_local_time"],
                    row["published_at"],
                    row["known_at"],
                    row["source_url"],
                )
                for row in disclosures
            ),
        ),
        "<h2>Historical price reaction</h2><p>Each return compares closing prices over the same "
        "window. Index and peer differences are in percentage points. Incomplete windows are "
        "excluded from the summary. Price moves can reflect several overlapping events.</p>",
    ]
    assumptions = result.get("assumptions")
    if assumptions is not None:
        parts.extend(
            (
                "<p>Filing timezone ",
                _text(assumptions["publication_timezone"]),
                " · Market timezone ",
                _text(result["assumed_market_timezone"]),
                " · Full-day close ",
                _text(assumptions["full_close"]),
                " · Half-day close ",
                _text(assumptions["half_close"]),
                " · Price validation through ",
                _text(result["price_validation_through"]),
                "</p>",
            )
        )
    summary = result.get("horizon_summaries")
    measurements = result.get("measurements")
    if summary is None or measurements is None:
        parts.append("<p>Price-window measurements are unavailable. See quality blocks below.</p>")
    else:
        parts.append(
            _table(
                (
                    "Sessions",
                    "Completed",
                    "Incomplete",
                    "Median stock",
                    "Median vs index",
                    "Median vs peers",
                    "Exclusions",
                ),
                (
                    (
                        row["horizon"],
                        row["completed"],
                        row["incomplete"],
                        _precise_percentage(row["median_stock_return"], "%"),
                        _precise_percentage(row["median_benchmark_difference"], " pp"),
                        _precise_percentage(row["median_sector_difference"], " pp"),
                        ", ".join(f"{reason}: {count}" for reason, count in row["exclusions"]),
                    )
                    for row in summary
                ),
            )
        )
        parts.extend(
            (
                "<details><summary>Windows by disclosure</summary>",
                _table(
                    (
                        "KAP ID",
                        "Sessions",
                        "Availability used",
                        "Anchor close",
                        "End close",
                        "Stock",
                        "Index",
                        "Peer median",
                        "Vs index",
                        "Vs peers",
                        "Exclusion",
                    ),
                    (
                        (
                            event["disclosure_id"],
                            row["horizon"],
                            event["availability_used_at"],
                            event["anchor_session"],
                            row["end_session"],
                            _precise_percentage(row["stock_return"], "%"),
                            _precise_percentage(row["benchmark_return"], "%"),
                            _precise_percentage(row["peer_median_return"], "%"),
                            _precise_percentage(row["benchmark_difference"], " pp"),
                            _precise_percentage(row["sector_difference"], " pp"),
                            " · ".join(
                                filter(
                                    None,
                                    (
                                        row["reason"] or event["reason"],
                                        ", ".join(row["missing_symbols"]),
                                    ),
                                )
                            )
                            or None,
                        )
                        for event in measurements["events"]
                        for row in event["outcomes"]
                    ),
                ),
                "</details>",
            )
        )
    parts.append(
        "<h2>Quarterly fundamentals</h2><p>Standalone margins, independently computed "
        "leverage and issuer-reported ratios use the attached source definitions. "
        "Cross-period comparisons require compatible accounting and price levels.</p>"
    )
    attachments = result.get("issuer_evidence", [])
    if attachments:
        parts.append(
            _table(
                (
                    "KAP ID",
                    "Period end",
                    "Measure",
                    "Value",
                    "Currency, scope and basis",
                    "Source pages",
                    "Evidence status",
                ),
                _issuer_rows(attachments),
            )
        )
        if result.get("issuer_period_changes_requested"):
            parts.append("<details><summary>Cross-period comparability</summary>")
            for item in attachments:
                changes = item.get("period_changes")
                parts.extend(("<h3>KAP ", _text(item["disclosure_id"]), "</h3>"))
                parts.append(_values(changes["report"] if changes else None, [100]))
            parts.append("</details>")
    else:
        parts.append(
            "<p>No issuer evidence was selected. "
            "Quarterly margin and leverage claims are unavailable.</p>"
        )
    return "".join(parts)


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


def _fx_tables(result: dict[str, Any], attachments: dict[str, Any]) -> str:
    parameters = result["parameters"]
    parts = [
        "<h2>Paired stock and FX returns</h2><p>",
        _text(result["symbol"]),
        " and ",
        _text(parameters["currency"]),
        "/TRY. Daily return pairs use adjacent completed "
        "scheduled sessions. The indicative FX buying rate and stock close use different clocks. "
        "A missing endpoint excludes the pair. This study leaves causal effects, predictions "
        "and target prices unanswered.</p>",
        _table(
            ("Input", "Retained setting"),
            (
                ("Start", parameters["start"]),
                ("Last completed session", result["last_completed_session"]),
                ("Assumed full-day close", parameters["assumed_full_close_time"]),
                ("Assumed half-day close", parameters["assumed_half_close_time"]),
                ("Minimum pairs for correlation", parameters["minimum_pairs"]),
                ("FX report digest", result["macro_context"]["digest"]),
            ),
        ),
    ]
    measurements = result["measurements"]
    if measurements is None:
        parts.append(
            "<p>Source eligibility blocks price and FX measurements. "
            "See the quality checks below.</p>"
        )
    else:
        counts = measurements["quadrant_counts"]
        correlation = measurements["correlation"]
        rows = (
            ("Usable pairs", measurements["pair_count"]),
            ("Excluded endpoints", len(measurements["exclusions"])),
            ("Average stock return", _precise_percentage(measurements["mean_stock_return"], "%")),
            ("Average FX return", _precise_percentage(measurements["mean_fx_return"], "%")),
            (
                "Pearson correlation",
                f"{Decimal(correlation):.4f}"
                if correlation is not None
                else measurements["reason"],
            ),
            ("FX up · stock up", counts["fx_up_stock_up"]),
            ("FX up · stock down", counts["fx_up_stock_down"]),
            ("FX down · stock up", counts["fx_down_stock_up"]),
            ("FX down · stock down", counts["fx_down_stock_down"]),
            ("Either return zero", counts["zero_pairs"]),
        )
        parts.append(_table(("Measure", "Value"), rows))
        parts.extend(
            (
                "<details><summary>Excluded sessions and reasons</summary>",
                _table(
                    ("Session", "Reasons"),
                    (
                        (row["date"], ", ".join(row["reasons"]))
                        for row in measurements["exclusions"]
                    ),
                ),
                "</details>",
            )
        )
    macro = attachments.get("macro_bundle")
    if macro is not None:
        parts.append(
            "<h2>Macro context at the analysis cutoff</h2><p>These source observations "
            "provide separate context for the price and FX study.</p>"
        )
        for name, row in macro["result"]["components"].items():
            parts.extend(("<h3>", _label(name), "</h3>"))
            parts.append(
                _values({key: row[key] for key in ("status", "reason", "value", "unit")}, [48])
            )
    context = attachments.get("context_selection")
    if context is not None:
        selected = context["result"]
        parts.append(
            "<h2>Observed source claims</h2><p>Source approval and historical availability "
            "remain unverified. The original quotes and excluded sources are retained. "
            "These claims do not modify the calculation.</p>"
        )
        labels = {
            row["source_report_ref"]["digest"]: row["metadata"]
            for row in selected["sources"]
            if row["metadata"] is not None
        }
        parts.append(
            _table(
                ("Kind", "Approval", "Assumed availability", "Selected", "Exclusions"),
                (
                    (
                        row["kind"],
                        row["approval_status"],
                        row["assumed_available_at"],
                        row["selected_count"],
                        ", ".join(row["exclusion_reasons"]) or None,
                    )
                    for row in selected["sources"]
                ),
            )
        )
        if selected["selected"]:
            parts.append("<details><summary>Retained source excerpts</summary>")
            for row in selected["selected"]:
                source = labels[row["source_report_digest"]]
                parts.extend(
                    (
                        "<h3>",
                        _text(source["title"]),
                        "</h3><p>",
                        _text(source["source_url"]),
                        " · item ",
                        _text(row["ordinal"]),
                        "</p><blockquote>",
                        _text(row["text"]),
                        "</blockquote>",
                    )
                )
            parts.append("</details>")
    return "".join(parts)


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
    elif study_kind == "disclosure-reaction":
        title = "Quarterly disclosure and price reaction"
    elif study_kind == "fx-stock":
        title = "Stock and exchange-rate association"
    source_json = json.dumps(result, indent=2, ensure_ascii=False)
    transcript_json = json.dumps(view.get("transcript"), indent=2, ensure_ascii=False)
    attachments = view.get("attachments") or {}
    attachments_json = json.dumps(attachments, indent=2, ensure_ascii=False)
    if (
        len(source_json.encode()) > 16 * 1024 * 1024
        or len(transcript_json.encode()) > 4 * 1024 * 1024
        or len(attachments_json.encode()) > 4 * 1024 * 1024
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
    if study_kind == "disclosure-reaction" and isinstance(result, dict):
        parts.append(_disclosure_tables(result))
    if study_kind == "fx-stock" and isinstance(result, dict):
        parts.append(_fx_tables(result, attachments))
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
        if study_kind in {"catch-up", "disclosure-reaction", "fx-stock"}:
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
    if any(attachments.values()):
        parts.extend(
            (
                "<details><summary>Complete retained context</summary><pre>",
                escape(attachments_json),
                "</pre></details>",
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
