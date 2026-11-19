"""Bounded parsing of captured official CBRT daily indicative FX XML."""

import re
from datetime import date
from decimal import Decimal
from xml.etree import ElementTree

from harns.domain.macro import CbrtFxDataset, FxQuote
from harns.domain.reference import calendar_date

PARSER_VERSION = "1"
MAX_PAYLOAD_BYTES = 2 * 1024 * 1024


def _field(currency: ElementTree.Element, name: str) -> str:
    fields = currency.findall(name)
    if len(fields) != 1 or len(fields[0]) or fields[0].text is None:
        raise ValueError("missing, duplicate or structured CBRT quote field")
    return fields[0].text.strip()


def _rate(value: str) -> Decimal:
    if re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", value) is None:
        raise ValueError("CBRT rate must use ASCII decimal notation")
    return Decimal(value)


def parse_cbrt_fx(payload: bytes, expected_date: date) -> CbrtFxDataset:
    """Read USD/EUR ForexBuying/Selling as TRY per source Unit, without conversion."""
    calendar_date(expected_date)
    if not isinstance(payload, bytes) or not payload or len(payload) > MAX_PAYLOAD_BYTES:
        raise ValueError("CBRT XML must be nonempty bytes within the size limit")
    if b"\x00" in payload or re.search(rb"<!\s*(?:DOCTYPE|ENTITY)\b", payload, re.I):
        raise ValueError("CBRT XML declarations or encoding are unsupported")
    try:
        root = ElementTree.fromstring(payload)
    except (ElementTree.ParseError, ValueError, LookupError) as error:
        raise ValueError("malformed CBRT XML") from error
    if root.tag != "Tarih_Date":
        raise ValueError("unexpected CBRT XML root")
    if root.get("Tarih") != expected_date.strftime("%d.%m.%Y") or root.get(
        "Date"
    ) != expected_date.strftime("%m/%d/%Y"):
        raise ValueError("CBRT dates must both match the requested date")
    quotes: dict[str, FxQuote] = {}
    for currency in root.findall("Currency"):
        code = currency.get("CurrencyCode")
        alias = currency.get("Kod")
        if code not in {"USD", "EUR"} and alias not in {"USD", "EUR"}:
            continue
        if code != alias or code not in {"USD", "EUR"} or code in quotes:
            raise ValueError("ambiguous or duplicate CBRT currency")
        unit = _field(currency, "Unit")
        if re.fullmatch(r"[0-9]{1,9}", unit) is None:
            raise ValueError("CBRT unit must be a positive integer")
        quotes[code] = FxQuote(
            code,
            int(unit),
            _rate(_field(currency, "ForexBuying")),
            _rate(_field(currency, "ForexSelling")),
        )
    if set(quotes) != {"USD", "EUR"}:
        raise ValueError("CBRT XML requires USD and EUR quotes")
    return CbrtFxDataset(expected_date, root.get("Bulten_No", ""), (quotes["USD"], quotes["EUR"]))
