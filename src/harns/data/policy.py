"""Bounded official-shaped HTML adapters; local captures are not authenticated."""

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from html.parser import HTMLParser

from harns.domain.policy import PolicyHistory, PolicyRate, PolicySeries

PARSER_VERSION = "1"
MAX_PAYLOAD_BYTES = 2 * 1024 * 1024
FED_YEARS = (2023, 2024, 2025, 2026)
_MONTHS = {
    name: i
    for i, name in enumerate(
        (
            "January",
            "February",
            "March",
            "April",
            "May",
            "June",
            "July",
            "August",
            "September",
            "October",
            "November",
            "December",
        ),
        1,
    )
}


@dataclass
class _Table:
    year: int | None
    rows: list[list[str]] = field(default_factory=list)
    malformed: bool = False


class _Tables(HTMLParser):
    def __init__(self, source: PolicySeries) -> None:
        super().__init__(convert_charrefs=True)
        self.source = source
        self.tables: list[_Table] = []
        self.current: _Table | None = None
        self.row: list[str] | None = None
        self.cell: list[str] | None = None
        self.cell_tag: str | None = None
        self.heading: list[str] | None = None
        self.year: int | None = None
        self.depth = 0
        self.tags: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "h4" and self.current is None:
            if self.heading is not None and self.source is PolicySeries.FED_TARGET_RANGE:
                raise ValueError("nested Fed year heading")
            self.heading = []
        if tag == "table":
            if self.current is not None:
                self.current.malformed = True
                self.depth += 1
                return
            selected = (
                attributes.get("id") == "midTable"
                if self.source is PolicySeries.CBRT_ONE_WEEK_REPO
                else "pubtables" in (attributes.get("class") or "").split()
            )
            if selected:
                if self.source is PolicySeries.FED_TARGET_RANGE and self.heading is not None:
                    raise ValueError("Fed table requires a closed year heading")
                self.current = _Table(self.year)
                self.tables.append(self.current)
                self.depth = 1
                self.tags = ["table"]
                if len(attributes) != len(attrs):
                    self.current.malformed = True
            return
        if self.current is None:
            return
        if tag not in {"br", "hr", "img", "input", "wbr", "source", "area", "col"}:
            self.tags.append(tag)
        if len(attributes) != len(attrs):
            self.current.malformed = True
        if tag == "tr":
            if self.row is not None or self.cell is not None:
                self.current.malformed = True
            self.row = []
        elif tag in {"td", "th"}:
            if any(attributes.get(name, "1") != "1" for name in ("rowspan", "colspan")):
                self.current.malformed = True
            if self.row is None or self.cell is not None:
                self.current.malformed = True
            self.cell = []
            self.cell_tag = tag
        elif tag in {"script", "style"}:
            self.current.malformed = True
        elif tag == "br" and self.cell is not None:
            self.cell.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag == "h4" and self.heading is not None:
            heading = "".join(self.heading).strip()
            self.year = int(heading) if re.fullmatch(r"[0-9]{4}", heading) else None
            self.heading = None
        if self.current is None:
            return
        if not self.tags or self.tags[-1] != tag:
            self.current.malformed = True
        else:
            self.tags.pop()
        if tag == "table":
            self.depth -= 1
            if self.depth:
                return
            if self.row is not None or self.cell is not None:
                self.current.malformed = True
            self.current = None
        elif tag in {"td", "th"}:
            if self.cell is None or self.row is None or self.cell_tag != tag:
                self.current.malformed = True
            else:
                self.row.append(" ".join("".join(self.cell).split()))
            self.cell = None
            self.cell_tag = None
        elif tag == "tr":
            if self.row is None or self.cell is not None:
                self.current.malformed = True
            else:
                self.current.rows.append(self.row)
            self.row = None

    def handle_data(self, data: str) -> None:
        if self.heading is not None:
            self.heading.append(data)
        if self.cell is not None:
            self.cell.append(data)
        elif self.current is not None and data.strip():
            self.current.malformed = True


def _tables(payload: bytes, source: PolicySeries) -> list[_Table]:
    if not isinstance(payload, bytes) or not payload or len(payload) > MAX_PAYLOAD_BYTES:
        raise ValueError("policy HTML must be nonempty bytes within the size limit")
    try:
        text = payload.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError("policy HTML requires UTF-8") from error
    if "\x00" in text:
        raise ValueError("invalid policy HTML encoding")
    parser = _Tables(source)
    parser.feed(text)
    parser.close()
    if parser.current is not None or not parser.tables:
        raise ValueError("missing or unterminated policy table")
    return parser.tables


def _number(value: str) -> Decimal:
    if re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", value) is None:
        raise ValueError("policy numeric cells require ASCII decimal notation")
    return Decimal(value)


def _rows(table: _Table, header: list[str], width: int) -> list[list[str]]:
    if table.malformed or not table.rows or table.rows[0] != header:
        raise ValueError("malformed policy table or unexpected headers")
    rows = table.rows[1:]
    if not rows or any(len(row) != width for row in rows):
        raise ValueError("policy table requires nonempty, complete rows")
    return rows


def parse_cbrt_policy(payload: bytes) -> PolicyHistory:
    """Parse the one-week repo table as effective point levels in annual percent."""
    series = PolicySeries.CBRT_ONE_WEEK_REPO
    tables = _tables(payload, series)
    if len(tables) != 1:
        raise ValueError("CBRT requires exactly one midTable")
    rates = []
    for day, borrowing, lending in _rows(tables[0], ["Tarih", "Borç Alma", "Borç Verme"], 3):
        if re.fullmatch(r"[0-9]{2}\.[0-9]{2}\.[0-9]{4}", day) is None or borrowing != "-":
            raise ValueError("unexpected CBRT effective date or borrowing cell")
        d, m, y = map(int, day.split("."))
        value = _number(lending)
        rates.append(PolicyRate(series, date(y, m, d), value, value))
    return PolicyHistory(series, tuple(sorted(rates, key=lambda r: r.effective_date)))


def parse_fed_policy(payload: bytes) -> PolicyHistory:
    """Parse only 2023–2026 effective target ranges, retaining ignored heading years."""
    series = PolicySeries.FED_TARGET_RANGE
    tables = _tables(payload, series)
    rates = []
    seen: set[int] = set()
    ignored: set[int] = set()
    for table in tables:
        year = table.year
        if year is None:
            raise ValueError("Fed table requires a preceding year heading")
        if year not in FED_YEARS:
            ignored.add(year)
            continue
        if year in seen:
            raise ValueError("duplicate selected Fed year table")
        seen.add(year)
        for day, increase, decrease, level in _rows(
            table, ["Date", "Increase", "Decrease", "Level (%)"], 4
        ):
            match = re.fullmatch(r"([A-Za-z]+) ([0-9]{1,2})", day)
            bounds = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)\s*-\s*([0-9]+(?:\.[0-9]+)?)", level)
            if match is None or match[1] not in _MONTHS or bounds is None:
                raise ValueError("unsupported Fed effective date or target range")
            rates.append(
                PolicyRate(
                    series,
                    date(year, _MONTHS[match[1]], int(match[2])),
                    _number(bounds[1]),
                    _number(bounds[2]),
                    None if increase in {"", "-"} else _number(increase),
                    None if decrease in {"", "-"} else _number(decrease),
                )
            )
    return PolicyHistory(
        series, tuple(sorted(rates, key=lambda r: r.effective_date)), tuple(sorted(ignored))
    )
