"""Reported observations retain the filing vintage, exact scale and source context."""

from dataclasses import replace
from datetime import date
from decimal import Decimal, localcontext
from pathlib import Path

import pytest

from harns.application.disclosures import import_disclosure
from harns.data.financial_facts import normalize_reported_facts
from harns.data.kap import (
    CellEvidence,
    DisclosureEvidence,
    RowEvidence,
    TableEvidence,
    parse_kap_financial,
)
from harns.storage.artifacts import LocalArtifacts
from tests.test_kap import document


def cell(
    index: int,
    text: str,
    classes: tuple[str, ...] = (),
    *,
    colspan: int = 1,
    title: str | None = None,
) -> CellEvidence:
    return CellEvidence(index, classes, text, title, 1, colspan, ())


def fixture() -> DisclosureEvidence:
    header = RowEvidence(
        0,
        None,
        (
            cell(0, "", colspan=3),
            cell(1, "Dipnot Referansı"),
            cell(2, "Cari Dönem 01.01.2026 - 30.06.2026", ("context-header",)),
            cell(3, "Önceki Dönem 01.01.2025 - 30.06.2025", ("context-header",)),
            cell(4, "Cari Dönem 3 Aylık 01.04.2026 - 30.06.2026", ("context-header",)),
        ),
    )
    row = RowEvidence(
        1,
        "ifrs-full_Revenue|",
        (
            cell(0, "ifrs-full_Revenue|", ("taxonomy-field-name-cell",)),
            cell(1, "", ("taxonomy-nondimensional-context-cell",)),
            cell(2, "Hasılat", ("taxonomy-field-title",)),
            cell(3, "", ("taxonomy-footnote-cell",)),
            cell(4, "1.234,50", ("taxonomy-context-value", "col-order-class-4"), title="1234.50"),
            cell(5, "(250)", ("taxonomy-context-value", "col-order-class-5"), title="-250"),
            cell(6, "0", ("taxonomy-context-value", "col-order-class-6"), title="0"),
        ),
    )
    table = TableEvidence("tbl_general_role_310000", "1.000 TL", "Konsolide", (header, row))
    return replace(parse_kap_financial(document(), 123), tables=(table,))


def test_exact_units_and_ytd_quarter_comparatives_are_distinct() -> None:
    result = normalize_reported_facts(fixture())
    assert len(result.facts) == 3
    first, prior, quarter = result.facts
    assert first.reported_value == Decimal("1234.50") and first.value == Decimal("1234500")
    assert first.currency == "TRY" and first.scale == 1000
    assert first.period_start == date(2026, 1, 1) and first.period_end == date(2026, 6, 30)
    assert first.period_basis == prior.period_basis == "year_to_date"
    assert quarter.period_basis == "quarter" and quarter.value == 0
    assert prior.value == Decimal(-250000) and prior.period_end == date(2025, 6, 30)
    assert prior.source_disclosure_id == 123 and prior.reported_local_time.startswith("2026-")
    assert first.accounting_basis is None and not first.point_in_time_eligible
    assert first.source_row_index == 1 and first.source_column_index == 4
    assert first.context_column == 4


def test_balance_sheet_dates_are_instants_not_flows() -> None:
    d = fixture()
    t = d.tables[0]
    h = replace(
        t.rows[0],
        cells=(*t.rows[0].cells[:2], cell(2, "Cari Dönem 30.06.2026", ("context-header",))),
    )
    key = "ifrs-full_CashAndCashEquivalents|"
    r = replace(
        t.rows[1],
        taxonomy_key=key,
        cells=(replace(t.rows[1].cells[0], text=key), *t.rows[1].cells[1:5]),
    )
    t = replace(t, role="tbl_general_role_210015", rows=(h, r))
    fact = normalize_reported_facts(replace(d, tables=(t,))).facts[0]
    assert fact.period_basis == "instant" and fact.period_start is None


@pytest.mark.parametrize(
    "change",
    [
        "unknown_unit",
        "unknown_scope",
        "zero_header_span",
        "duplicate_column",
        "title_mismatch",
        "missing_value",
        "unsupported_concept",
        "bad_period",
        "no_column",
        "ambiguous_concept",
    ],
)
def test_ambiguous_or_unsupported_inputs_are_excluded(change: str) -> None:
    d = fixture()
    t = d.tables[0]
    h, r = t.rows
    if change == "unknown_unit":
        t = replace(t, presentation_unit="USD")
    elif change == "unknown_scope":
        t = replace(t, statement_scope="unknown")
    elif change == "zero_header_span":
        h = replace(h, cells=(replace(h.cells[0], colspan=0), *h.cells[1:]))
    elif change == "duplicate_column":
        r = replace(
            r, cells=(*r.cells[:5], replace(r.cells[5], classes=r.cells[4].classes), r.cells[6])
        )
    elif change == "title_mismatch":
        r = replace(r, cells=(*r.cells[:4], replace(r.cells[4], title="999"), *r.cells[5:]))
    elif change == "missing_value":
        r = replace(r, cells=(*r.cells[:4], replace(r.cells[4], text="", title=None), *r.cells[5:]))
    elif change == "unsupported_concept":
        r = replace(r, taxonomy_key="ifrs-full_BasicEarningsLossPerShare|")
    elif change == "bad_period":
        h = replace(
            h,
            cells=(
                *h.cells[:2],
                replace(h.cells[2], text="Cari Dönem 01.04.2026 - 31.03.2026"),
                *h.cells[3:],
            ),
        )
    elif change == "no_column":
        r = replace(
            r,
            cells=(
                *r.cells[:4],
                replace(r.cells[4], classes=("taxonomy-context-value",)),
                *r.cells[5:],
            ),
        )
    else:
        t = replace(t, rows=(*t.rows, r))
    if change != "ambiguous_concept":
        t = replace(t, rows=(h, r))
    result = normalize_reported_facts(replace(d, tables=(t,)))
    assert len(result.facts) < 3
    assert result.exclusions or result.unmapped_concepts


def test_exact_scaling_does_not_round_under_ambient_decimal_precision() -> None:
    d = fixture()
    t = d.tables[0]
    r = t.rows[1]
    r = replace(
        r,
        cells=(
            *r.cells[:4],
            replace(r.cells[4], text="123456789012345678901234567890", title=None),
            *r.cells[5:],
        ),
    )
    d = replace(d, tables=(replace(t, rows=(t.rows[0], r)),))
    expected = normalize_reported_facts(d)
    with localcontext() as context:
        context.prec = 6
        assert normalize_reported_facts(d) == expected
    assert expected.facts[0].value == Decimal("123456789012345678901234567890000")


def test_operating_profit_is_not_renamed_ebitda() -> None:
    d = fixture()
    t = d.tables[0]
    key = "ifrs-full_ProfitLossFromOperatingActivities|http://www.mkk.com.tr/2015/role/standartCapitalsLabel"
    r = replace(
        t.rows[1],
        taxonomy_key=key,
        cells=(replace(t.rows[1].cells[0], text=key), *t.rows[1].cells[1:]),
    )
    result = normalize_reported_facts(replace(d, tables=(replace(t, rows=(t.rows[0], r)),)))
    assert result.facts[0].concept == "ifrs-full_ProfitLossFromOperatingActivities"


def test_three_month_label_cannot_be_assigned_to_six_month_dates() -> None:
    d = fixture()
    t = d.tables[0]
    h = t.rows[0]
    h = replace(
        h,
        cells=(
            *h.cells[:2],
            replace(h.cells[2], text="Cari Dönem 3 Aylık 01.01.2026 - 30.06.2026"),
            *h.cells[3:],
        ),
    )
    result = normalize_reported_facts(replace(d, tables=(replace(t, rows=(h, t.rows[1])),)))
    assert not result.facts and result.exclusions


@pytest.mark.parametrize(
    "text,expected",
    [
        ("1.234,50", "1234.50"),
        ("(250)", "-250"),
        ("0", "0"),
        ("-1.234", "-1234"),
        ("+1.234,0", "1234"),
    ],
)
def test_turkish_monetary_values_are_explicit(text: str, expected: str) -> None:
    d = fixture()
    t = d.tables[0]
    r = t.rows[1]
    r = replace(
        r, cells=(*r.cells[:4], replace(r.cells[4], text=text, title=expected), *r.cells[5:])
    )
    result = normalize_reported_facts(replace(d, tables=(replace(t, rows=(t.rows[0], r)),)))
    assert result.facts[0].reported_value == Decimal(expected)


@pytest.mark.parametrize("text", ["1,2,3", "1.23", "NaN", "1E3", "--2"])
def test_ambiguous_numeric_strings_do_not_become_zero(text: str) -> None:
    d = fixture()
    t = d.tables[0]
    r = t.rows[1]
    r = replace(r, cells=(*r.cells[:4], replace(r.cells[4], text=text, title=None), *r.cells[5:]))
    result = normalize_reported_facts(replace(d, tables=(replace(t, rows=(t.rows[0], r)),)))
    assert len(result.facts) == 2
    assert result.exclusions[0].reason == "invalid_numeric_text"


def financial_document() -> bytes:
    payload = document()
    start = payload.index(b'<table class="financial-table')
    end = payload.index(b"</tbody></table>") + len(b"</tbody></table>")
    table = """<table class="financial-table tbl_general_role_310000"><tbody>
<tr><td colspan="3"></td><td>Dipnot Referansı</td>
<td class="context-header">Cari Dönem 01.01.2026 - 30.06.2026</td>
<td class="context-header">Cari Dönem 3 Aylık 01.04.2026 - 30.06.2026</td></tr>
<tr><td class="taxonomy-field-name-cell">ifrs-full_Revenue|</td>
<td class="taxonomy-nondimensional-context-cell"></td><td>Hasılat</td><td></td>
<td class="taxonomy-context-value col-order-class-4"><div title="1234.50">1.234,50</div></td>
<td class="taxonomy-context-value col-order-class-5"><div title="0">0</div></td></tr>
</tbody></table>""".encode()
    return payload[:start] + table + payload[end:]


def test_existing_import_pipeline_adds_linked_unverified_facts(tmp_path: Path) -> None:
    import json
    from dataclasses import asdict
    from datetime import UTC, datetime

    store = LocalArtifacts(tmp_path)
    manifest = import_disclosure(
        financial_document(), 123, datetime(2026, 11, 19, tzinfo=UTC), store
    )
    assert manifest.to_dict()["schema_version"] == "2"
    parsed = json.loads(store.read(manifest.reported_facts))
    assert parsed["source_evidence"] == asdict(manifest.evidence)
    assert parsed["capture"] == asdict(manifest.capture)
    assert manifest.fact_count == 2
    assert Decimal(parsed["result"]["facts"][0]["value"]) == 1234500
    assert Decimal(parsed["result"]["facts"][1]["value"]) == 0
    assert all(not f["point_in_time_eligible"] for f in parsed["result"]["facts"])


@pytest.mark.parametrize(
    "change", ["dimensional_cell", "nonempty_context", "missing_context", "dimensional_key"]
)
def test_dimensional_or_unproven_scalar_rows_cannot_become_totals(change: str) -> None:
    d = fixture()
    t = d.tables[0]
    r = t.rows[1]
    c = r.cells[1]
    if change == "dimensional_cell":
        c = replace(c, classes=("taxonomy-dimensional-context-cell",), text="Domestic segment")
    elif change == "nonempty_context":
        c = replace(c, text="Domestic segment")
    elif change == "missing_context":
        c = replace(c, classes=())
    else:
        key = "ifrs-full_Revenue|ifrs-full_GeographicalAreasAxis=kap-fr_TurkeyMember"
        r = replace(r, taxonomy_key=key, cells=(replace(r.cells[0], text=key), *r.cells[1:]))
    r = replace(r, cells=(r.cells[0], c, *r.cells[2:]))
    result = normalize_reported_facts(replace(d, tables=(replace(t, rows=(t.rows[0], r)),)))
    assert not result.facts and result.exclusions


def test_parsed_segment_row_is_not_promoted_to_consolidated_revenue() -> None:
    payload = financial_document().replace(
        b'taxonomy-nondimensional-context-cell"></td>',
        b'taxonomy-dimensional-context-cell">Domestic segment</td>',
    )
    result = normalize_reported_facts(parse_kap_financial(payload, 123))
    assert not result.facts and result.exclusions
