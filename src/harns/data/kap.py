"""Offline visible-HTML evidence extraction; no script execution or canonical facts."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime
from html.parser import HTMLParser
from urllib.parse import urlsplit

MAX_BYTES = 10 * 1024 * 1024
PARSER_VERSION = "1"
_VOID = frozenset(
    [
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    ]
)


@dataclass(frozen=True)
class CellEvidence:
    source_column_index: int
    classes: tuple[str, ...]
    text: str
    title: str | None
    rowspan: int
    colspan: int
    descendant_titles: tuple[str, ...]


@dataclass(frozen=True)
class RowEvidence:
    source_row_index: int
    taxonomy_key: str | None
    cells: tuple[CellEvidence, ...]


@dataclass(frozen=True)
class TableEvidence:
    role: str
    presentation_unit: str
    statement_scope: str
    rows: tuple[RowEvidence, ...]


@dataclass(frozen=True)
class DisclosureEvidence:
    disclosure_id: int
    source_url: str
    issuer_path: str
    issuer_labels: tuple[str, ...]
    reported_local_time: str
    fiscal_year: int
    period_label: str
    related_disclosure_ids: tuple[int, ...]
    tables: tuple[TableEvidence, ...]
    disclosure_type: str = "FR"
    timezone: None = None
    published_at: None = None
    known_at: None = None
    source_capture_time: None = None
    revision_status: str = "unverified"
    point_in_time_eligible: bool = False


@dataclass
class _Element:
    tag: str
    attrs: dict[str, str]
    children: list[_Element | str] = field(default_factory=list)

    @property
    def classes(self) -> tuple[str, ...]:
        return tuple(self.attrs.get("class", "").split())


class _Document(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = _Element("document", {})
        self.stack = [self.root]
        self.skipping: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self.skipping is not None:
            return
        if tag in {"script", "style"}:
            self.skipping = tag
            return
        names = [name for name, _ in attrs]
        if len(names) != len(set(names)):
            raise ValueError("duplicate HTML attributes")
        node = _Element(tag, {name: value or "" for name, value in attrs})
        self.stack[-1].children.append(node)
        if tag not in _VOID:
            if len(self.stack) >= 128:
                raise ValueError("HTML nesting limit exceeded")
            self.stack.append(node)

    def handle_endtag(self, tag: str) -> None:
        if self.skipping is not None:
            if tag == self.skipping:
                self.skipping = None
            return
        if tag in _VOID:
            return
        if len(self.stack) <= 1 or self.stack[-1].tag != tag:
            raise ValueError("unbalanced HTML elements")
        self.stack.pop()

    def handle_data(self, data: str) -> None:
        if self.skipping is None:
            self.stack[-1].children.append(data)


def _excluded(node: _Element) -> bool:
    return (
        node.tag in {"template", "noscript"}
        or "content-en" in node.classes
        or "hidden" in node.attrs
    )


def _text(node: _Element | str) -> str:
    if isinstance(node, str):
        return " ".join(node.split())
    if _excluded(node):
        return ""
    return " ".join(part for child in node.children if (part := _text(child)))


def _walk(node: _Element) -> Iterator[tuple[_Element, _Element]]:
    for child in node.children:
        if isinstance(child, _Element) and not _excluded(child):
            yield child, node
            yield from _walk(child)


def _field(nodes: list[tuple[_Element, _Element]], label: str) -> str:
    found = []
    for node, parent in nodes:
        if node.tag == "div" and _text(node) == label:
            index = next(i for i, child in enumerate(parent.children) if child is node)
            found.append(
                " ".join(part for child in parent.children[index + 1 :] if (part := _text(child)))
            )
    if len(found) != 1 or not found[0]:
        raise ValueError("missing or ambiguous disclosure metadata")
    return found[0]


def _kap_path(href: str) -> str | None:
    value = urlsplit(href)
    if value.query or value.fragment:
        return None
    if value.netloc and (
        value.scheme != "https" or value.netloc not in {"www.kap.org.tr", "kap.org.tr"}
    ):
        return None
    if not value.netloc and value.scheme:
        return None
    return value.path


def _direct_rows(table: _Element) -> Iterator[_Element]:
    for child in table.children:
        if isinstance(child, _Element) and not _excluded(child):
            if child.tag == "tr":
                yield child
            elif child.tag != "table":
                yield from _direct_rows(child)


def _cells(row: _Element) -> list[_Element]:
    return [
        child for child in row.children if isinstance(child, _Element) and child.tag in {"td", "th"}
    ]


def _span(cell: _Element, key: str) -> int:
    value = cell.attrs.get(key, "1")
    if not value.isascii() or not value.isdecimal():
        raise ValueError("invalid financial cell span")
    return int(value)


def _table(table: _Element, parent: _Element) -> TableEvidence:
    roles = [name for name in table.classes if name.startswith("tbl_")]
    siblings = [
        child for child in parent.children if isinstance(child, _Element) and not _excluded(child)
    ]
    index = next(i for i, child in enumerate(siblings) if child is table)
    header = siblings[index - 1] if index else None
    if (
        len(roles) != 1
        or header is None
        or header.tag != "table"
        or "financial-header-table" not in header.classes
    ):
        raise ValueError("missing or ambiguous financial table role/header")
    metadata: dict[str, str] = {}
    for row in _direct_rows(header):
        cells = _cells(row)
        if len(cells) == 2:
            key, value = map(_text, cells)
            if key in metadata:
                raise ValueError("duplicate financial table metadata")
            metadata[key] = value
    unit, scope = metadata.get("Sunum Para Birimi"), metadata.get("Finansal Tablo Niteliği")
    if not unit or not scope:
        raise ValueError("missing financial table unit/scope")
    rows = []
    for index, row in enumerate(_direct_rows(table)):
        cells = _cells(row)
        keys = [_text(cell) for cell in cells if "taxonomy-field-name-cell" in cell.classes]
        if len(keys) > 1:
            raise ValueError("ambiguous taxonomy row")
        rows.append(
            RowEvidence(
                index,
                keys[0] if keys and keys[0] else None,
                tuple(
                    CellEvidence(
                        column,
                        cell.classes,
                        _text(cell),
                        cell.attrs.get("title"),
                        _span(cell, "rowspan"),
                        _span(cell, "colspan"),
                        tuple(
                            node.attrs["title"] for node, _ in _walk(cell) if "title" in node.attrs
                        ),
                    )
                    for column, cell in enumerate(cells)
                ),
            )
        )
    if not rows:
        raise ValueError("empty financial table")
    return TableEvidence(roles[0], unit, scope, tuple(rows))


def parse_kap_financial(payload: bytes, expected_disclosure_id: int) -> DisclosureEvidence:
    if type(expected_disclosure_id) is not int or expected_disclosure_id < 1:
        raise ValueError("positive disclosure ID required")
    if len(payload) > MAX_BYTES:
        raise ValueError("HTML exceeds 10 MiB limit")
    try:
        html = payload.decode("utf-8", errors="strict")
    except UnicodeDecodeError as error:
        raise ValueError("UTF-8 HTML required") from error
    document = _Document()
    document.feed(html)
    document.close()
    if document.skipping is not None or len(document.stack) != 1:
        raise ValueError("incomplete HTML document")
    nodes = list(_walk(document.root))
    anchors = [
        (node, _kap_path(node.attrs.get("href", ""))) for node, _ in nodes if node.tag == "a"
    ]
    ids = {
        int(match[1])
        for node, path in anchors
        if path
        and _text(node) == "EN"
        and (match := re.fullmatch(r"/en/Bildirim/([1-9][0-9]*)", path))
    }
    if ids != {expected_disclosure_id}:
        raise ValueError("missing or conflicting disclosure identity")
    issuer_paths = {
        path for _, path in anchors if path and path.startswith("/tr/sirket-bilgileri/ozet/")
    }
    if len(issuer_paths) != 1:
        raise ValueError("missing or ambiguous issuer identity")
    issuer_path = issuer_paths.pop()
    labels = tuple(
        dict.fromkeys(_text(node) for node, path in anchors if path == issuer_path and _text(node))
    )
    if not labels or _field(nodes, "Bildirim Tipi") != "FR":
        raise ValueError("financial report identity required")
    reported = _field(nodes, "Gönderim Tarihi")
    if re.fullmatch(r"[0-9]{2}\.[0-9]{2}\.[0-9]{4} [0-9]{2}:[0-9]{2}:[0-9]{2}", reported) is None:
        raise ValueError("unsupported displayed timestamp")
    local = datetime.strptime(reported, "%d.%m.%Y %H:%M:%S").isoformat()
    year = _field(nodes, "Yıl")
    if re.fullmatch(r"[0-9]{4}", year) is None:
        raise ValueError("unsupported fiscal year")
    period = _field(nodes, "Periyot")
    tables = tuple(
        _table(node, parent)
        for node, parent in nodes
        if node.tag == "table" and "financial-table" in node.classes
    )
    if (
        not tables
        or len({table.role for table in tables}) != len(tables)
        or not any(row.taxonomy_key for table in tables for row in table.rows)
    ):
        raise ValueError("missing or ambiguous financial tables")
    related = tuple(
        sorted(
            {
                int(match[1])
                for _, path in anchors
                if path
                and (match := re.fullmatch(r"/(?:tr|en)/Bildirim/([1-9][0-9]*)", path))
                and int(match[1]) != expected_disclosure_id
            }
        )
    )
    return DisclosureEvidence(
        expected_disclosure_id,
        f"https://www.kap.org.tr/tr/Bildirim/{expected_disclosure_id}",
        issuer_path,
        labels,
        local,
        int(year),
        period,
        related,
        tables,
    )
