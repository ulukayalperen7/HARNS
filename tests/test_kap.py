"""Authored synthetic filing HTML; no downloaded source or real financial facts."""

import json
from dataclasses import asdict
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest

from harns.application.disclosures import import_disclosure
from harns.data.kap import parse_kap_financial
from harns.storage.artifacts import ArtifactError, LocalArtifacts


def document() -> bytes:
    return """<!doctype html><html><head>
<script>untrusted("SHOULD_NOT_APPEAR")</script></head><body>
<a href="/en/Bildirim/123">EN</a>
<a href="/tr/sirket-bilgileri/ozet/999-synthetic">Synthetic Issuer</a>
<a href="/tr/sirket-bilgileri/ozet/999-synthetic">SYN</a>
<div><div>Gönderim Tarihi</div><div><span>04.08.2026</span><span>18:24:32</span></div></div>
<div><div>Bildirim Tipi</div><div>FR</div></div>
<div><div>Yıl</div><div>2026</div></div><div><div>Periyot</div><div>6 Aylık</div></div>
<div><table class="financial-header-table"><tr><td>Sunum Para Birimi</td><td>1.000 TL</td></tr>
<tr><td>Finansal Tablo Niteliği</td><td>Konsolide</td></tr></table>
<table class="financial-table tbl_general_role_310000"><tbody>
<tr><td colspan="2"></td><td class="context-header">
<div class="content-tr">Cari Dönem 01.01.2026–30.06.2026</div>
<div class="content-en">Current period duplicate</div></td>
<td class="context-header">Cari Dönem 3 Aylık 01.04.2026–30.06.2026</td></tr>
<tr><td class="taxonomy-field-name-cell">ifrs-full_Revenue|</td>
<td class="taxonomy-field-title"><table><tr><td>
<div class="content-tr">Hasılat</div><div class="content-en">Revenue duplicate</div>
</td></tr></table></td><td class="taxonomy-context-value" title="1234">
<div class="taxonomy-label-field" title="1234">1.234</div></td>
<td class="taxonomy-context-value" title="0">0</td></tr>
<tr><td class="taxonomy-field-name-cell">synthetic_Optional|</td><td>Eksik</td>
<td class="taxonomy-context-value"></td><td class="taxonomy-context-value">-5</td></tr>
</tbody></table></div>
<a href="/tr/Bildirim/122">İlgili Bildirim</a></body></html>""".encode()


def test_visible_identity_time_and_periods_remain_evidence() -> None:
    result = parse_kap_financial(document(), 123)
    assert result.disclosure_id == 123
    assert result.issuer_path == "/tr/sirket-bilgileri/ozet/999-synthetic"
    assert result.issuer_labels == ("Synthetic Issuer", "SYN")
    assert result.reported_local_time == "2026-08-04T18:24:32"
    assert result.timezone is None and result.published_at is None and result.known_at is None
    assert not result.point_in_time_eligible
    assert result.fiscal_year == 2026 and result.period_label == "6 Aylık"
    assert result.disclosure_type == "FR"
    assert result.related_disclosure_ids == (122,)
    assert result.revision_status == "unverified"


def test_nested_tables_bilingual_cells_and_missing_values_preserved() -> None:
    result = parse_kap_financial(document(), 123)
    assert len(result.tables) == 1
    table = result.tables[0]
    assert table.role == "tbl_general_role_310000"
    assert table.presentation_unit == "1.000 TL" and table.statement_scope == "Konsolide"
    assert len(table.rows) == 3
    assert table.rows[0].cells[0].colspan == 2
    assert "01.01.2026" in table.rows[0].cells[1].text
    assert "3 Aylık" in table.rows[0].cells[2].text
    assert table.rows[1].taxonomy_key == "ifrs-full_Revenue|"
    assert table.rows[1].cells[1].text == "Hasılat"
    assert table.rows[1].cells[2].text == "1.234" and table.rows[1].cells[2].title == "1234"
    assert table.rows[1].cells[2].descendant_titles == ("1234",)
    assert table.rows[1].cells[3].text == "0"
    assert table.rows[2].cells[2].text == ""
    assert table.rows[2].cells[3].text == "-5"
    assert table.rows[2].source_row_index == 2
    assert "SHOULD_NOT_APPEAR" not in json.dumps(asdict(result))
    assert "duplicate" not in json.dumps(asdict(result))


@pytest.mark.parametrize(
    "change",
    [
        "wrong_id",
        "conflicting_id",
        "missing_time",
        "duplicate_time",
        "not_fr",
        "no_table",
        "bad_span",
        "missing_unit",
        "duplicate_role",
        "bad_encoding",
    ],
)
def test_ambiguous_or_unsupported_source_is_rejected(change: str) -> None:
    payload = document()
    if change == "wrong_id":
        payload = payload.replace(b"/en/Bildirim/123", b"/en/Bildirim/124")
    elif change == "conflicting_id":
        payload += b'<a href="/en/Bildirim/124">EN</a>'
    elif change == "missing_time":
        payload = payload.replace("Gönderim Tarihi".encode(), b"Unknown")
    elif change == "duplicate_time":
        payload += "<div><div>Gönderim Tarihi</div><div>01.01.2026 10:00:00</div></div>".encode()
    elif change == "not_fr":
        payload = payload.replace(b">FR<", b">ODA<")
    elif change == "no_table":
        payload = payload.replace(b"financial-table ", b"unrecognized-table ")
    elif change == "bad_span":
        payload = payload.replace(b'colspan="2"', b'colspan="invalid"')
    elif change == "missing_unit":
        payload = payload.replace(b"Sunum Para Birimi", b"Unknown")
    elif change == "duplicate_role":
        payload += payload
    else:
        payload += b"\xff"
    with pytest.raises(ValueError):
        parse_kap_financial(payload, 123)


def test_import_preserves_exact_raw_and_hash_checked_normalized_evidence(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    now = datetime(2026, 11, 19, tzinfo=UTC)
    manifest = import_disclosure(document(), 123, now, store)
    assert import_disclosure(document(), 123, now, store) == manifest
    assert (
        import_disclosure(document(), 123, now.astimezone(timezone(timedelta(hours=3))), store)
        == manifest
    )
    assert store.read(manifest.capture) == document()
    value = json.loads(store.read(manifest.evidence))
    assert value["capture"]["digest"] == manifest.capture.digest
    assert value["disclosure"]["disclosure_id"] == 123
    assert value["disclosure"]["published_at"] is None
    (tmp_path / manifest.evidence.key).write_bytes(b"{}")
    with pytest.raises(ArtifactError):
        store.read(manifest.evidence)


def test_size_and_naive_import_time_are_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        parse_kap_financial(b"x" * (10 * 1024 * 1024 + 1), 123)
    with pytest.raises(ValueError):
        import_disclosure(document(), 123, datetime(2026, 11, 19), LocalArtifacts(tmp_path))


def test_zero_source_span_is_preserved_without_expanding_a_grid() -> None:
    payload = document().replace(b'colspan="2"', b'colspan="0"')
    assert parse_kap_financial(payload, 123).tables[0].rows[0].cells[0].colspan == 0


@pytest.mark.parametrize(
    "change", ["external_identity", "truncated", "deep", "script_only_metadata"]
)
def test_unsafe_or_incomplete_html_cannot_establish_evidence(change: str) -> None:
    payload = document()
    if change == "external_identity":
        payload = payload.replace(b'"/en/Bildirim/123"', b'"https://example.com/en/Bildirim/123"')
    elif change == "truncated":
        payload = payload.removesuffix(b"</body></html>")
    elif change == "deep":
        payload = b"<div>" * 130 + payload + b"</div>" * 130
    else:
        payload = (
            payload.replace("Gönderim Tarihi".encode(), b"missing")
            + "<script><div>Gönderim Tarihi</div><div>01.01.2026 10:00:00</div></script>".encode()
        )
    with pytest.raises(ValueError):
        parse_kap_financial(payload, 123)


@pytest.mark.parametrize("wrapper", [b'<div class="content-en">', b"<template>", b"<div hidden>"])
def test_hidden_or_inert_ancestors_cannot_establish_identity(wrapper: bytes) -> None:
    anchor = b'<a href="/en/Bildirim/123">EN</a>'
    closing = b"</template>" if wrapper == b"<template>" else b"</div>"
    payload = document().replace(anchor, wrapper + anchor + closing)
    with pytest.raises(ValueError, match="identity"):
        parse_kap_financial(payload, 123)


def test_one_header_cannot_supply_multiple_financial_tables() -> None:
    payload = document()
    table = payload[
        payload.index(b'<table class="financial-table') : payload.index(b"</tbody></table>")
        + len(b"</tbody></table>")
    ]
    duplicate = table.replace(b"tbl_general_role_310000", b"tbl_general_role_320000")
    payload = payload.replace(
        b"</tbody></table></div>", b"</tbody></table>" + duplicate + b"</div>"
    )
    with pytest.raises(ValueError, match="header"):
        parse_kap_financial(payload, 123)
