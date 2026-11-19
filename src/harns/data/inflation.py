"""Bounded parsing of captured CBRT-published TURKSTAT CPI percent changes."""

import re
from datetime import date
from decimal import Decimal
from html.parser import HTMLParser

from harns.domain.inflation import InflationHistory, InflationObservation

PARSER_VERSION = "1"
MAX_PAYLOAD_BYTES = 2 * 1024 * 1024
_VOID = {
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
}


class _CpiTable(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.table_count = 0
        self.in_table = False
        self.tags: list[str] = []
        self.heading: list[str] | None = None
        self.last_heading = ""
        self.heading_label = ""
        self.summary = ""
        self.rows: list[list[str]] = []
        self.row: list[str] | None = None
        self.cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "h2" and not self.in_table:
            if self.heading is not None:
                raise ValueError("nested CPI heading")
            self.heading = []
        if tag == "table":
            if self.heading is not None:
                raise ValueError("CPI table requires a closed heading")
            self.table_count += 1
            if self.in_table or self.table_count != 1:
                raise ValueError("CPI capture requires exactly one unnested table")
            self.in_table = True
            self.heading_label = self.last_heading
            self.summary = attributes.get("summary") or ""
        if not self.in_table:
            return
        if len(attributes) != len(attrs):
            raise ValueError("duplicate CPI table attributes")
        if tag in {"script", "style"}:
            raise ValueError("executable CPI table content is unsupported")
        if tag not in _VOID:
            self.tags.append(tag)
        if tag == "tr":
            if self.row is not None or self.cell is not None:
                raise ValueError("nested CPI table row")
            self.row = []
        elif tag in {"td", "th"}:
            if (
                self.row is None
                or self.cell is not None
                or any(attributes.get(name, "1") != "1" for name in ("colspan", "rowspan"))
            ):
                raise ValueError("ambiguous CPI table cells")
            self.cell = []
        elif tag == "br" and self.cell is not None:
            self.cell.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag == "h2" and self.heading is not None and not self.in_table:
            self.last_heading = "".join(self.heading).strip()
            self.heading = None
        if not self.in_table:
            return
        if not self.tags or self.tags.pop() != tag:
            raise ValueError("unbalanced CPI table markup")
        if tag in {"td", "th"}:
            if self.cell is None or self.row is None:
                raise ValueError("unmatched CPI table cell")
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif tag == "tr":
            if self.row is None or self.cell is not None:
                raise ValueError("unmatched CPI table row")
            self.rows.append(self.row)
            self.row = None
        elif tag == "table":
            if self.row is not None or self.cell is not None:
                raise ValueError("incomplete CPI table")
            self.in_table = False

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag not in _VOID:
            self.handle_endtag(tag)

    def handle_data(self, data: str) -> None:
        if self.heading is not None and not self.in_table:
            self.heading.append(data)
        if self.cell is not None:
            self.cell.append(data)
        elif self.in_table and data.strip():
            raise ValueError("CPI text outside table cells")


def _percent(value: str) -> Decimal:
    if re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?", value) is None:
        raise ValueError("CPI percentages require finite ASCII decimal notation")
    return Decimal(value)


def parse_cbrt_cpi(payload: bytes) -> InflationHistory:
    """Read explicit YoY/MoM changes; observation_month uses its first calendar day."""
    if not isinstance(payload, bytes) or not payload or len(payload) > MAX_PAYLOAD_BYTES:
        raise ValueError("CPI HTML requires nonempty bytes within the size limit")
    try:
        text = payload.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError("CPI HTML requires UTF-8") from error
    if "\x00" in text:
        raise ValueError("invalid CPI HTML encoding")
    parser = _CpiTable()
    parser.feed(text)
    parser.close()
    header = ["", "CPI (Year to Year % Changes)", "CPI (Month to Month % Changes)"]
    if parser.in_table or parser.table_count != 1 or not parser.rows or parser.rows[0] != header:
        raise ValueError("missing, unclosed or unexpected CPI table")
    observations = []
    for row in parser.rows[1:]:
        if len(row) != 3 or re.fullmatch(r"[0-9]{2}-[0-9]{4}", row[0]) is None:
            raise ValueError("CPI rows require MM-YYYY and two percent-change cells")
        month, year = map(int, row[0].split("-"))
        observations.append(
            InflationObservation(date(year, month, 1), _percent(row[1]), _percent(row[2]))
        )
    return InflationHistory(
        tuple(sorted(observations, key=lambda item: item.observation_month)),
        parser.heading_label,
        parser.summary,
    )
