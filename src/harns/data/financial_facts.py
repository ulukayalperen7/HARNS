"""Exact, bounded monetary observations; no ratios or historical eligibility."""

import re
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from harns.data.kap import CellEvidence, DisclosureEvidence, RowEvidence, TableEvidence

NORMALIZATION_VERSION = "1"
_CONCEPTS = {
    "tbl_general_role_210015": frozenset(
        (
            "ifrs-full_CashAndCashEquivalents",
            "kap-fr_CurrentBorowings",
            "kap-fr_CurrentPortionOfNoncurrentBorrowings",
            "ifrs-full_LongtermBorrowings",
        )
    ),
    "tbl_general_role_310000": frozenset(
        ("ifrs-full_Revenue", "ifrs-full_ProfitLossFromOperatingActivities", "ifrs-full_ProfitLoss")
    ),
}
_UNITS = {"TL": 0, "1.000 TL": 3}
_LABEL_ROLES = frozenset(
    (
        "",
        "http://www.xbrl.org/2003/role/terseLabel",
        "http://www.mkk.com.tr/2015/role/standartCapitalsLabel",
    )
)


@dataclass(frozen=True)
class ReportedFact:
    source_disclosure_id: int
    issuer_source_path: str
    reported_local_time: str
    statement_role: str
    statement_scope: str
    concept: str
    source_taxonomy_key: str
    source_row_index: int
    source_column_index: int
    context_column: int
    context_header: str
    period_start: date | None
    period_end: date
    period_basis: str
    raw_unit: str
    currency: str
    scale: int
    raw_text: str
    reported_value: Decimal
    value: Decimal
    accounting_basis: None = None
    published_at: None = None
    known_at: None = None
    revision_status: str = "unverified"
    point_in_time_eligible: bool = False


@dataclass(frozen=True)
class FactExclusion:
    statement_role: str
    source_row_index: int | None
    source_column_index: int | None
    reason: str


@dataclass(frozen=True)
class ReportedFacts:
    facts: tuple[ReportedFact, ...]
    exclusions: tuple[FactExclusion, ...]
    unmapped_concepts: tuple[str, ...]
    warnings: tuple[str, ...] = (
        "source_reported_not_verified_canonical_facts",
        "publication_timezone_and_revisions_unverified",
        "accounting_and_inflation_comparability_unverified",
        "calendar_year_period_convention",
        "no_ratios_changes_or_price_reaction",
    )


@dataclass(frozen=True)
class _Context:
    header: str
    start: date | None
    end: date
    basis: str


def _context(text: str, balance: bool) -> _Context:
    date_pattern = r"[0-9]{2}\.[0-9]{2}\.[0-9]{4}"
    pattern = (
        rf"(?:Cari Dönem|Önceki Dönem) {date_pattern}"
        if balance
        else rf"(?:Cari Dönem|Önceki Dönem)(?: 3 Aylık)? {date_pattern} - {date_pattern}"
    )
    if re.fullmatch(pattern, text) is None:
        raise ValueError("unsupported_context_label")
    dates = re.findall(date_pattern, text)
    if len(dates) != (1 if balance else 2):
        raise ValueError("unsupported_context_dates")
    try:
        parsed = tuple(datetime.strptime(value, "%d.%m.%Y").date() for value in dates)
    except ValueError as error:
        raise ValueError("invalid_context_date") from error
    if balance:
        return _Context(text, None, parsed[0], "instant")
    start, end = parsed
    quarters = {(1, 1): (3, 31), (4, 1): (6, 30), (7, 1): (9, 30), (10, 1): (12, 31)}
    if start.year != end.year or start > end:
        raise ValueError("unsupported_context_period")
    if quarters.get((start.month, start.day)) == (end.month, end.day):
        basis = "quarter"
    elif (start.month, start.day) == (1, 1) and (end.month, end.day) in {(6, 30), (9, 30)}:
        basis = "year_to_date"
    elif (start.month, start.day, end.month, end.day) == (1, 1, 12, 31):
        basis = "annual"
    else:
        raise ValueError("unsupported_context_period")
    if "3 Aylık" in text and basis != "quarter":
        raise ValueError("context_label_period_mismatch")
    return _Context(text, start, end, basis)


def _contexts(table: TableEvidence) -> dict[int, _Context]:
    headers = [row for row in table.rows if any("context-header" in c.classes for c in row.cells)]
    if len(headers) != 1:
        raise ValueError("ambiguous_context_header")
    contexts = {}
    offset = 0
    for index, cell in enumerate(headers[0].cells):
        if any(name.startswith("taxonomy-dimensional") for name in cell.classes):
            raise ValueError("unsupported_dimensional_header")
        if cell.source_column_index != index or cell.rowspan != 1 or cell.colspan < 1:
            raise ValueError("unsupported_header_layout")
        if "context-header" in cell.classes:
            if cell.colspan != 1:
                raise ValueError("unsupported_header_layout")
            contexts[offset] = _context(cell.text, table.role == "tbl_general_role_210015")
        offset += cell.colspan
    if not contexts or len({(c.start, c.end) for c in contexts.values()}) != len(contexts):
        raise ValueError("ambiguous_context_periods")
    return contexts


def _value_cells(
    row: RowEvidence, contexts: dict[int, _Context]
) -> tuple[tuple[CellEvidence, int], ...]:
    if any(name.startswith("taxonomy-dimensional") for cell in row.cells for name in cell.classes):
        raise ValueError("unsupported_dimensional_context")
    nondimensional = [
        cell for cell in row.cells if "taxonomy-nondimensional-context-cell" in cell.classes
    ]
    if len(nondimensional) != 1 or nondimensional[0].text.strip():
        raise ValueError("unproven_nondimensional_context")
    assert row.taxonomy_key is not None
    _, separator, label_role = row.taxonomy_key.partition("|")
    if separator != "|" or label_role not in _LABEL_ROLES:
        raise ValueError("unsupported_taxonomy_role")
    values = []
    seen = set()
    for index, cell in enumerate(row.cells):
        if cell.source_column_index != index or cell.rowspan != 1 or cell.colspan != 1:
            raise ValueError("unsupported_value_layout")
        if "taxonomy-context-value" not in cell.classes:
            continue
        columns = [
            int(m[1])
            for name in cell.classes
            if (m := re.fullmatch(r"col-order-class-([0-9]+)", name))
        ]
        if (
            len(columns) != 1
            or columns[0] != index
            or columns[0] in seen
            or columns[0] not in contexts
        ):
            raise ValueError("ambiguous_value_column")
        seen.add(columns[0])
        values.append((cell, columns[0]))
    if seen != set(contexts):
        raise ValueError("missing_value_columns")
    keys = [c.text for c in row.cells if "taxonomy-field-name-cell" in c.classes]
    if keys != [row.taxonomy_key]:
        raise ValueError("taxonomy_identity_mismatch")
    return tuple(values)


def _number(cell: CellEvidence) -> Decimal:
    text = cell.text.strip()
    if text in {"", "-", "—"}:
        raise ValueError("missing_value")
    parenthesized = text.startswith("(") and text.endswith(")")
    if parenthesized:
        text = text[1:-1]
        if text.startswith(("+", "-")):
            raise ValueError("invalid_numeric_text")
    if re.fullmatch(r"[+-]?(?:[0-9]+|[0-9]{1,3}(?:\.[0-9]{3})+)(?:,[0-9]+)?", text) is None:
        raise ValueError("invalid_numeric_text")
    normalized = text.replace(".", "").replace(",", ".")
    value = Decimal(("-" if parenthesized else "") + normalized)
    titles = ((cell.title,) if cell.title is not None else ()) + cell.descendant_titles
    for title in titles:
        if re.fullmatch(r"[+-]?[0-9]+(?:\.[0-9]+)?", title) is None:
            raise ValueError("invalid_numeric_title")
        if Decimal(title) != value:
            raise ValueError("title_value_mismatch")
    return value


def _scale(value: Decimal, exponent: int) -> Decimal:
    parts = value.as_tuple()
    assert isinstance(parts.exponent, int)
    return Decimal((parts.sign, parts.digits, parts.exponent + exponent))


def normalize_reported_facts(disclosure: DisclosureEvidence) -> ReportedFacts:
    facts = []
    exclusions = []
    unmapped = set()
    for table in disclosure.tables:
        if table.role not in _CONCEPTS:
            exclusions.append(FactExclusion(table.role, None, None, "unsupported_statement_role"))
            continue
        selected = _CONCEPTS[table.role]
        counts = Counter(
            row.taxonomy_key.partition("|")[0] for row in table.rows if row.taxonomy_key
        )
        reason = None
        if table.presentation_unit not in _UNITS:
            reason = "unsupported_unit"
        elif table.statement_scope != "Konsolide":
            reason = "unsupported_statement_scope"
        elif any(counts[concept] > 1 for concept in selected):
            reason = "ambiguous_selected_concept"
        if reason:
            exclusions.append(FactExclusion(table.role, None, None, reason))
            continue
        try:
            contexts = _contexts(table)
        except ValueError as error:
            exclusions.append(FactExclusion(table.role, None, None, str(error)))
            continue
        for row in table.rows:
            if row.taxonomy_key is None:
                continue
            concept = row.taxonomy_key.partition("|")[0]
            if concept not in selected:
                if any("taxonomy-context-value" in c.classes and c.text.strip() for c in row.cells):
                    unmapped.add(concept)
                continue
            try:
                values = _value_cells(row, contexts)
            except ValueError as error:
                exclusions.append(FactExclusion(table.role, row.source_row_index, None, str(error)))
                continue
            for cell, column in values:
                try:
                    value = _number(cell)
                except ValueError as error:
                    exclusions.append(
                        FactExclusion(
                            table.role, row.source_row_index, cell.source_column_index, str(error)
                        )
                    )
                    continue
                context = contexts[column]
                exponent = _UNITS[table.presentation_unit]
                facts.append(
                    ReportedFact(
                        disclosure.disclosure_id,
                        disclosure.issuer_path,
                        disclosure.reported_local_time,
                        table.role,
                        table.statement_scope,
                        concept,
                        row.taxonomy_key,
                        row.source_row_index,
                        cell.source_column_index,
                        column,
                        context.header,
                        context.start,
                        context.end,
                        context.basis,
                        table.presentation_unit,
                        "TRY",
                        10**exponent,
                        cell.text,
                        value,
                        _scale(value, exponent),
                    )
                )
    return ReportedFacts(tuple(facts), tuple(exclusions), tuple(sorted(unmapped)))
