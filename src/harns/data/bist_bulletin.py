"""Bounded offline parsing of Borsa Istanbul equity daily bulletin ZIP files."""

import csv
import io
import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from zipfile import BadZipFile, ZipFile
from zlib import error as ZlibError

MAX_PAYLOAD_BYTES = 4 * 1024 * 1024
MAX_CSV_BYTES = 16 * 1024 * 1024
PARSER_VERSION = "2"
_FIELDS = (
    "TARIH",
    "ISLEM  KODU",
    "ENSTRUMAN GRUBU",
    "ACILIS FIYATI",
    "EN DUSUK FIYAT",
    "EN YUKSEK FIYAT",
    "KAPANIS FIYATI",
    "TOPLAM ISLEM HACMI",
    "TOPLAM ISLEM ADEDI",
    "OZSERMAYE HALI",
)
_ENGLISH_FIELDS = (
    "TRADE DATE",
    "INSTRUMENT SERIES CODE",
    "INSTRUMENT GROUP",
    "OPENING PRICE",
    "LOWEST PRICE",
    "HIGHEST PRICE",
    "CLOSING PRICE",
    "TOTAL TRADED VALUE",
    "TOTAL TRADED VOLUME",
    "CORPORATE ACTION",
)


@dataclass(frozen=True)
class BulletinBar:
    source_symbol: str
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    trade_quantity: Decimal
    trade_value: Decimal
    corporate_action_code: str


@dataclass(frozen=True)
class Bulletin:
    session: date
    member_name: str
    csv_payload: bytes
    source_row_count: int
    bars: tuple[BulletinBar, ...]
    missing_symbols: tuple[str, ...]


def _number(value: str) -> Decimal:
    if re.fullmatch(r"[0-9]{1,20}(?:\.[0-9]{1,10})?", value) is None:
        raise ValueError("bulletin requires bounded nonnegative decimal cells")
    return Decimal(value)


def parse_bist_bulletin(
    payload: bytes, session: date, symbols: tuple[str, ...], *, require_selected: bool = True
) -> Bulletin:
    """Validate selected .E equity rows; preserve the original session price basis."""
    if type(session) is not date:
        raise ValueError("bulletin requires a session date")
    if (
        not symbols
        or len(symbols) > 1000
        or len(set(symbols)) != len(symbols)
        or any(re.fullmatch(r"[A-Z][A-Z0-9]{0,11}", item) is None for item in symbols)
    ):
        raise ValueError("bulletin requires distinct bounded equity symbols")
    if not isinstance(payload, bytes) or not payload or len(payload) > MAX_PAYLOAD_BYTES:
        raise ValueError("bulletin ZIP size limit")
    member = f"thb{session:%Y%m%d}1.csv"
    try:
        with ZipFile(io.BytesIO(payload)) as archive:
            entries = archive.infolist()
            if (
                len(entries) != 1
                or entries[0].filename != member
                or entries[0].flag_bits & 1
                or not 0 < entries[0].file_size <= MAX_CSV_BYTES
            ):
                raise ValueError("bulletin requires one matching bounded CSV member")
            with archive.open(entries[0]) as source:
                csv_payload = source.read(MAX_CSV_BYTES + 1)
    except (BadZipFile, RuntimeError, NotImplementedError, ZlibError, EOFError) as error:
        raise ValueError("invalid bulletin ZIP") from error
    if len(csv_payload) > MAX_CSV_BYTES:
        raise ValueError("bulletin CSV size limit")
    text = csv_payload.decode("utf-8-sig")
    try:
        return _parse_csv(
            csv_payload, text, session, symbols, member, require_selected=require_selected
        )
    except csv.Error as error:
        raise ValueError("invalid bulletin CSV") from error


def _parse_csv(
    csv_payload: bytes,
    text: str,
    session: date,
    symbols: tuple[str, ...],
    member: str,
    *,
    require_selected: bool,
) -> Bulletin:
    reader = csv.reader(io.StringIO(text), delimiter=";", strict=True)
    try:
        header = next(reader)
    except StopIteration as error:
        raise ValueError("missing bulletin header") from error
    if (
        len(header) > 128
        or any("\x00" in key for key in header)
        or len(set(header)) != len(header)
        or not set(_FIELDS) <= set(header)
    ):
        raise ValueError("unsupported bulletin header")
    english_labels = tuple(
        zip((header.index(field) for field in _FIELDS), _ENGLISH_FIELDS, strict=True)
    )
    requested = {symbol + ".E" for symbol in symbols}
    selected: dict[str, BulletinBar] = {}
    seen: set[str] = set()
    count = 0
    for index, cells in enumerate(reader):
        if len(cells) != len(header) or any(len(value) > 1024 for value in cells):
            raise ValueError("bulletin row size or column limit")
        if index == 0 and all(cells[column] == label for column, label in english_labels):
            continue
        count += 1
        if count > 50000:
            raise ValueError("bulletin row size or column limit")
        row = dict(zip(header, cells, strict=True))
        # Some primary-market rows have a fixed-width empty trading-method field.
        if any(
            "\x00" in value and not (key == "ISLEM YONTEMI" and value == "\x00\x00")
            for key, value in row.items()
        ):
            raise ValueError("invalid bulletin text")
        if row["TARIH"] != session.isoformat():
            raise ValueError("bulletin session mismatch")
        code = row["ISLEM  KODU"]
        if code in seen:
            raise ValueError("duplicate bulletin instrument row")
        seen.add(code)
        if code not in requested:
            continue
        if row["ENSTRUMAN GRUBU"] != "EQT":
            raise ValueError("selected bulletin instrument must be an equity")
        opening, low, high, close, value, quantity = (_number(row[key]) for key in _FIELDS[3:9])
        if not 0 < low <= min(opening, close) <= max(opening, close) <= high:
            raise ValueError("selected equity requires positive consistent OHLC")
        if quantity <= 0 or quantity != quantity.to_integral_value() or value <= 0:
            raise ValueError("selected equity requires positive traded quantity and value")
        selected[code] = BulletinBar(
            code, opening, high, low, close, quantity, value, row["OZSERMAYE HALI"]
        )
    if not count or (require_selected and not selected):
        raise ValueError("bulletin has no requested traded equity rows")
    return Bulletin(
        session,
        member,
        csv_payload,
        count,
        tuple(selected[code] for code in sorted(selected)),
        tuple(sorted(symbol for symbol in symbols if symbol + ".E" not in selected)),
    )
