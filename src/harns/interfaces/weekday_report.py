"""Standalone HTML presentation of a verified weekday study view.

Presentation only: no recomputation, no new metrics, no file writes. The parent
provides a verified ``view`` dictionary; this module renders it to a single
UTF-8 HTML document with embedded CSS and no JavaScript or external resources.
"""

from __future__ import annotations

import json
from html import escape
from typing import Any

_TURKISH_ANALYTICAL = {
    "INVESTIGATE": "INVESTIGATE — incelenmeli; kesin bir sonuç için kanıt yetersiz",
    "ANALYSIS_UNSAFE": "ANALYSIS_UNSAFE — analiz güvenli değil, ölçüm üretilemedi",
}
_TURKISH_MODE = {
    "strict": "Katı (strict) — tarihsel (point-in-time) uygunluk zorunludur",
    "descriptive_latest_vintage": (
        "Betimsel (descriptive_latest_vintage) — güncel veri sürümü kullanılmıştır"
    ),
}


def _text(value: Any) -> str:
    """Stringify and HTML-escape any data-origin value; None becomes an em dash."""
    if value is None:
        return "—"
    return escape(str(value), quote=True)


def _lines(values: Any) -> str:
    """Render a list of strings as escaped list items; non-lists become empty."""
    if not isinstance(values, list):
        return ""
    return "".join(f"<li>{_text(item)}</li>" for item in values if item is not None)


def _summary_row(summary: dict[str, Any]) -> str:
    cells = (
        summary.get("period"),
        summary.get("eligible_weeks"),
        summary.get("selected"),
        summary.get("completed"),
        summary.get("incomplete"),
        summary.get("positive"),
        summary.get("nonpositive"),
        summary.get("full_pattern_matches"),
        summary.get("mean_return"),
        summary.get("median_return"),
        summary.get("mean_cost_sensitivity_return"),
        summary.get("median_cost_sensitivity_return"),
    )
    return "<tr>" + "".join(f"<td>{_text(cell)}</td>" for cell in cells) + "</tr>"


def _summaries_table(measurements: dict[str, Any]) -> str:
    summaries = measurements.get("summaries")
    if not isinstance(summaries, list) or not summaries:
        return "<p>Özet satırı bulunmuyor.</p>"
    header = (
        "Dönem",
        "Uygun hafta",
        "Seçilen",
        "Tamamlanan",
        "Tamamlanmamış",
        "Pozitif",
        "Pozitif olmayan",
        "Tam örüntü eşleşmesi",
        "Ortalama getiri",
        "Medyan getiri",
        "Ort. maliyet duyarlılığı",
        "Medyan maliyet duyarlılığı",
    )
    head = "<tr>" + "".join(f"<th>{escape(h)}</th>" for h in header) + "</tr>"
    body = "".join(_summary_row(item) for item in summaries if isinstance(item, dict))
    return f"<div class='table-scroll'><table class='data'>{head}{body}</table></div>"


def _events_diagnostics(measurements: dict[str, Any]) -> str:
    events = measurements.get("events")
    rows: list[str] = []
    if isinstance(events, list):
        for event in events:
            if not isinstance(event, dict):
                continue
            reason = event.get("reason")
            if reason is None:
                continue
            rows.append(
                "<tr>"
                f"<td>{_text(event.get('detected_on'))}</td>"
                f"<td>{_text(event.get('period'))}</td>"
                f"<td>{_text(reason)}</td>"
                "</tr>"
            )
    if not rows:
        return "<p>Tamamlanmamış olay yok.</p>"
    head = "<tr><th>Tespit tarihi</th><th>Dönem</th><th>Neden</th></tr>"
    return f"<table class='data'>{head}{''.join(rows)}</table>"


def _exclusions_table(measurements: dict[str, Any]) -> str:
    exclusions = measurements.get("exclusions")
    if not isinstance(exclusions, list) or not exclusions:
        return "<p>Dışlanan hafta yok.</p>"
    rows: list[str] = []
    for item in exclusions:
        if not isinstance(item, dict):
            continue
        rows.append(
            f"<tr><td>{_text(item.get('week_start'))}</td><td>{_text(item.get('reason'))}</td></tr>"
        )
    head = "<tr><th>Hafta başı</th><th>Neden</th></tr>"
    return f"<table class='data'>{head}{''.join(rows)}</table>"


def _original_json_detail(result: dict[str, Any] | None) -> str:
    """Verified report JSON for traceability, with raw source/provider metadata removed."""
    if result is None:
        return "<p>Orijinal doğrulanmış JSON yok (sonuç mevcut değil).</p>"
    redacted = {key: value for key, value in result.items() if key != "source_quality"}
    payload = json.dumps(redacted, ensure_ascii=False, indent=2, sort_keys=True)
    return f"<pre>{escape(payload)}</pre>"


def render_weekday_report(view: dict[str, Any]) -> str:
    """Render a verified weekday study view to a standalone UTF-8 HTML document."""
    run = view.get("run") or {}
    request = view.get("request") or {}
    source_run = view.get("source_run")
    result = view.get("result")
    analytical_state = view.get("analytical_state")
    committed_evidence = view.get("committed_evidence", []) or []
    point_in_time_eligible = view.get("point_in_time_eligible", False)
    verification_scope = view.get("verification_scope")

    parameters = request.get("parameters") or {}
    symbol = result.get("symbol") if isinstance(result, dict) else None
    mode = (
        result.get("mode")
        if isinstance(result, dict)
        else ("descriptive_latest_vintage" if request.get("descriptive") else "strict")
    )
    measurements = result.get("measurements") if isinstance(result, dict) else None
    blocked_reasons = result.get("blocked_reasons") if isinstance(result, dict) else None
    warnings = result.get("warnings") if isinstance(result, dict) else None
    skipped_stages = result.get("skipped_stages") if isinstance(result, dict) else None
    stages = result.get("stages") if isinstance(result, dict) else None

    title_symbol = f" — {symbol}" if symbol else ""
    title = f"Haftaiçi Örüntü Olay Çalışması Raporu{title_symbol}"
    mode_label = _TURKISH_MODE.get(mode if isinstance(mode, str) else "", _text(mode))
    analytical_label = _TURKISH_ANALYTICAL.get(
        analytical_state if isinstance(analytical_state, str) else "",
        "Belirtilmemiş — analitik değerlendirme yok",
    )

    pit_label = (
        "Evet — tarihsel (point-in-time) uygun doğrulandı"
        if point_in_time_eligible is True
        else "Hayır — tarihsel (point-in-time) uygunluğu doğrulanmadı"
    )

    parts: list[str] = []
    parts.append("<!DOCTYPE html>")
    parts.append("<html lang='tr'>")
    parts.append("<head>")
    parts.append('<meta charset="utf-8">')
    parts.append("<meta name='viewport' content='width=device-width, initial-scale=1'>")
    parts.append(f"<title>{escape(title)}</title>")
    parts.append("<style>")
    parts.append(
        "*{box-sizing:border-box}"
        "body{font-family:system-ui,-apple-system,Segoe UI,Roboto,Arial,sans-serif;"
        "line-height:1.5;color:#1d1d1f;margin:0;padding:1rem;"
        "background:#fafafa;max-width:1100px;margin-inline:auto}"
        "h1{font-size:1.4rem;margin:0 0 .25rem}"
        "h2{font-size:1.05rem;margin:1.5rem 0 .5rem;"
        "border-bottom:1px solid #e3e3e3;padding-bottom:.25rem}"
        ".banner{background:#fff3cd;border:1px solid #ffe69c;color:#7a5b00;"
        "padding:.75rem 1rem;border-radius:6px;margin:0 0 1rem;font-weight:600}"
        ".meta{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:.5rem}"
        ".meta div{background:#fff;border:1px solid #e6e6e6;border-radius:6px;padding:.6rem .75rem}"
        ".meta div{overflow-wrap:anywhere}.meta b{display:block;"
        "color:#5b5b5b;font-weight:600;font-size:.8rem}"
        ".table-scroll{overflow-x:auto}table.data{width:100%;"
        "border-collapse:collapse;margin:.5rem 0;font-size:.9rem;"
        "background:#fff}"
        "table.data th,table.data td{border:1px solid #e0e0e0;padding:.4rem .55rem;"
        "text-align:left;vertical-align:top}"
        "table.data th{background:#f0f0f3;font-weight:600}"
        "ul.reasons{margin:0;padding-left:1.25rem}"
        ".pill{display:inline-block;padding:.1rem .5rem;border-radius:999px;"
        "font-size:.78rem;font-weight:700}"
        ".pill.unsafe{background:#fde2e2;color:#a30b0b}"
        ".pill.investigate{background:#e2ecfb;color:#0b3da3}"
        ".pill.none{background:#eee;color:#555}"
        "pre{background:#fff;border:1px solid #e0e0e0;border-radius:6px;padding:.75rem;"
        "overflow:auto;font-size:.8rem;white-space:pre-wrap;word-break:break-word}"
        ".footer{margin-top:1.5rem;padding:.75rem 1rem;background:#eee;border-radius:6px;"
        "font-size:.82rem;color:#444}"
        "@media (max-width:640px){table.data{font-size:.8rem}}"
    )
    parts.append("</style>")
    parts.append("</head>")
    parts.append("<body>")

    parts.append(f"<h1>{escape(title)}</h1>")
    if symbol:
        parts.append(f"<p><b>Sembol:</b> {_text(symbol)}</p>")

    parts.append(
        "<div class='banner'>Tarihsel kaynak uygunluğu doğrulanmamış. İnsan incelemesi "
        "tamamlanmamıştır; bu rapor kesin bir yatırım sonucu sunmaz.</div>"
    )

    # Mode and dates
    parts.append("<h2>Mod ve tarihler</h2>")
    parts.append("<div class='meta'>")
    parts.append(f"<div><b>Mod</b>{mode_label}</div>")
    parts.append(f"<div><b>Araştırma başlangıcı</b>{_text(parameters.get('start'))}</div>")
    parts.append(f"<div><b>Test dönemi başlangıcı</b>{_text(parameters.get('split'))}</div>")
    parts.append(f"<div><b>Analiz tarihi</b>{_text(parameters.get('as_of'))}</div>")
    parts.append(
        f"<div><b>Tek yön maliyet (bps)</b>{_text(parameters.get('per_side_cost_bps'))}</div>"
    )
    parts.append("</div>")

    # Operational state (lifecycle) — separate from analytical assessment
    parts.append("<details><summary>İşlem durumu ve teknik ayrıntılar</summary>")
    parts.append("<div class='meta'>")
    parts.append(f"<div><b>Run durumu (state)</b>{_text(run.get('state'))}</div>")
    parts.append(f"<div><b>Revizyon</b>{_text(run.get('revision'))}</div>")
    parts.append(f"<div><b>Yaşam döngüsü değerlendirmesi</b>{_text(run.get('assessment'))}</div>")
    parts.append(f"<div><b>Oluşturma (created_at)</b>{_text(run.get('created_at'))}</div>")
    parts.append(f"<div><b>Son olay (last_event_at)</b>{_text(run.get('last_event_at'))}</div>")
    parts.append("</div>")

    parts.append("</details>")

    # Analytical assessment — separate block
    parts.append("<h2>Analitik değerlendirme</h2>")
    parts.append("<div class='meta'>")
    pill_class = (
        "unsafe"
        if analytical_state == "ANALYSIS_UNSAFE"
        else "investigate"
        if analytical_state == "INVESTIGATE"
        else "none"
    )
    parts.append(
        f"<div><b>Sonuç</b>"
        f"<span class='pill {pill_class}'>{_text(analytical_state)}</span><br>"
        f"{escape(analytical_label)}</div>"
    )
    parts.append(f"<div><b>Tarihsel (point-in-time) uygun</b>{escape(pit_label)}</div>")
    parts.append(
        f"<div><b>Kanıt sayısı (committed_evidence)</b>{_text(len(committed_evidence))}</div>"
    )
    parts.append(f"<div><b>Doğrulama kapsamı</b>{_text(verification_scope)}</div>")
    parts.append("</div>")

    # Quality blocks with reasons
    parts.append("<h2>Kalite blokları ve nedenler</h2>")
    if isinstance(blocked_reasons, list) and blocked_reasons:
        parts.append("<p><b>Engellenen nedenler:</b></p>")
        parts.append(f"<ul class='reasons'>{_lines(blocked_reasons)}</ul>")
    else:
        parts.append(
            "<p>Veri kalitesi engeli yok.</p>"
            if result
            else "<p>Kalite sonucu henüz mevcut değil.</p>"
        )
    diagnostics = result.get("quality_diagnostics") if isinstance(result, dict) else None
    if isinstance(diagnostics, list) and diagnostics:
        parts.append("<p><b>Kalite tanılamaları:</b></p>")
        payload = json.dumps(diagnostics, ensure_ascii=False, indent=2, sort_keys=True)
        parts.append(f"<pre>{escape(payload)}</pre>")
    if isinstance(stages, list) and stages:
        parts.append(
            "<p><b>Finansal kayıt aşamaları:</b> " + ", ".join(_text(s) for s in stages) + "</p>"
        )
    if isinstance(skipped_stages, dict) and skipped_stages:
        skipped_items = [f"{key}: {value}" for key, value in skipped_stages.items()]
        parts.append("<p><b>Atlanan aşamalar:</b></p>")
        parts.append(f"<ul class='reasons'>{_lines(skipped_items)}</ul>")

    # IS / OOS summaries
    parts.append("<h2>IS / OOS özetleri</h2>")
    parts.append(
        "<p>Getiriler ve maliyet duyarlılığı kaynak değerleridir, kesir (fraction) "
        "birimindedir; yüzdeye çevrilmez, yeni ölçü hesaplanmaz.</p>"
    )
    if isinstance(measurements, dict):
        parts.append(_summaries_table(measurements))
    else:
        parts.append("<p>Ölçüm üretilemedi (blocked veya interrupted); özet tablosu yok.</p>")

    # Warnings
    parts.append("<h2>Uyarılar</h2>")
    if isinstance(warnings, list) and warnings:
        parts.append(f"<ul class='reasons'>{_lines(warnings)}</ul>")
    else:
        parts.append("<p>Uyarı yok.</p>")
    if isinstance(measurements, dict):
        measurement_warnings = measurements.get("warnings")
        if isinstance(measurement_warnings, list) and measurement_warnings:
            parts.append("<p><b>Ölçüm uyarıları:</b></p>")
            parts.append(f"<ul class='reasons'>{_lines(measurement_warnings)}</ul>")

    # Excluded / incomplete event diagnostics
    parts.append("<h2>Dışlanan haftalar ve tamamlanmamış olaylar</h2>")
    if isinstance(measurements, dict):
        parts.append("<h3>Dışlanan haftalar</h3>")
        parts.append(_exclusions_table(measurements))
        parts.append("<h3>Tamamlanmamış olaylar</h3>")
        parts.append(_events_diagnostics(measurements))
    else:
        parts.append("<p>Ölçüm yok; dışlama veya olay tanılaması mevcut değil.</p>")

    # Traceability: run / operation ids + original verified JSON
    parts.append("<h2>İzlenebilirlik ve doğrulanmış JSON</h2>")
    parts.append("<div class='meta'>")
    parts.append(f"<div><b>Run id</b>{_text(run.get('run_id'))}</div>")
    parts.append(
        f"<div><b>Oluşturma girişimi (attempt)</b>{_text(run.get('creation_attempt'))}</div>"
    )
    parts.append(f"<div><b>Snapshot id</b>{_text(request.get('snapshot_id'))}</div>")
    if isinstance(source_run, dict):
        parts.append(f"<div><b>Kaynak run id</b>{_text(source_run.get('run_id'))}</div>")
        parts.append(f"<div><b>Kaynak attempt id</b>{_text(source_run.get('attempt_id'))}</div>")
    parts.append("</div>")
    parts.append(
        "<details><summary>Orijinal doğrulanmış JSON (ham kaynak/sağlayıcı "
        "verisi çıkarılmıştır)</summary>"
    )
    parts.append(_original_json_detail(result if isinstance(result, dict) else None))
    parts.append("</details>")

    # No investment advice
    parts.append(
        "<div class='footer'>Bu belge yalnızca araştırma sunumudur ve yatırım tavsiyesi "
        "değildir. Tarihsel kaynak uygunluğu ve istatistiksel anlamlılık "
        "kanıtlanmış değildir.</div>"
    )

    parts.append("</body>")
    parts.append("</html>")
    return "\n".join(parts)
