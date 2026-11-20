"""Synthetic bulletin boundaries; these fixtures are not exchange evidence."""

import csv
import io
import json
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile

import pytest

from harns.application.bist_bulletin import import_bist_bulletin
from harns.data.bist_bulletin import MAX_CSV_BYTES, parse_bist_bulletin
from harns.storage.artifacts import LocalArtifacts

DAY = date(2024, 4, 9)
HEADER = [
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
]
ROW = ["2024-04-09", "TEST.E", "EQT", "10", "9", "12", "11", "1050", "100", ""]
ENGLISH_HEADER = [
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
]


def _zip(rows: list[list[str]], member: str = "thb202404091.csv") -> bytes:
    text = io.StringIO()
    csv.writer(text, delimiter=";").writerows([HEADER, *rows])
    target = io.BytesIO()
    with ZipFile(target, "w") as archive:
        archive.writestr(member, text.getvalue())
    return target.getvalue()


def test_session_fields_and_missing_symbols_are_distinct() -> None:
    bulletin = parse_bist_bulletin(_zip([ROW]), DAY, ("TEST", "ABSENT"))
    assert bulletin.missing_symbols == ("ABSENT",)
    assert bulletin.bars[0].trade_quantity == Decimal("100")
    assert bulletin.bars[0].trade_value == Decimal("1050")
    assert bulletin.bars[0].close == Decimal("11")


def test_bilingual_bulletin_counts_only_instrument_rows() -> None:
    bulletin = parse_bist_bulletin(_zip([ENGLISH_HEADER, ROW]), DAY, ("TEST",))
    assert bulletin.source_row_count == 1
    assert bulletin.bars[0].close == Decimal("11")
    with pytest.raises(ValueError, match="bulletin session mismatch"):
        parse_bist_bulletin(_zip([ROW, ENGLISH_HEADER]), DAY, ("TEST",))


@pytest.mark.parametrize(
    ("column", "value"),
    [(0, "2024-04-08"), (2, "AOF"), (4, "13"), (6, "NaN"), (8, "1.5")],
)
def test_selected_inconsistent_rows_fail(column: int, value: str) -> None:
    row = ROW.copy()
    row[column] = value
    with pytest.raises(ValueError):
        parse_bist_bulletin(_zip([row]), DAY, ("TEST",))


def test_duplicates_and_wrong_archive_member_fail() -> None:
    with pytest.raises(ValueError):
        parse_bist_bulletin(_zip([ROW, ROW]), DAY, ("TEST",))
    with pytest.raises(ValueError):
        parse_bist_bulletin(_zip([ROW], "../thb202404091.csv"), DAY, ("TEST",))


def test_expansion_limit_is_checked_before_member_read() -> None:
    target = io.BytesIO()
    with ZipFile(target, "w", compression=8) as archive:
        archive.writestr("thb202404091.csv", b"x" * (MAX_CSV_BYTES + 1))
    with pytest.raises(ValueError):
        parse_bist_bulletin(target.getvalue(), DAY, ("TEST",))


def test_archive_provenance_does_not_grant_replacement_eligibility(tmp_path: Path) -> None:
    artifacts = LocalArtifacts(tmp_path)
    payload = _zip([ROW])
    instant = datetime(2026, 11, 20, tzinfo=UTC)
    imported = import_bist_bulletin(payload, DAY, ("TEST", "ABSENT"), instant, artifacts)
    repeated = import_bist_bulletin(payload, DAY, ("ABSENT", "TEST"), instant, artifacts)
    assert repeated == imported
    assert artifacts.read(imported.capture) == payload
    report = json.loads(artifacts.read(imported.report))
    assert report["bars"][0]["trade_quantity"] == "100"
    assert report["known_at"] is None
    assert report["cross_provider_adjustment_compatibility"] == "unknown"
    assert imported.to_dict()["replacement_eligible"] is False
    assert imported.to_dict()["point_in_time_eligible"] is False
