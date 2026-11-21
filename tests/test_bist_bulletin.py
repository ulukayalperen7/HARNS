"""Synthetic bulletin boundaries; these fixtures are not exchange evidence."""

import csv
import io
import json
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from uuid import uuid4
from zipfile import ZipFile

import pytest

from harns.application.bist_bulletin import import_bist_bulletin
from harns.application.snapshots import SnapshotManifest
from harns.data.bist_bulletin import MAX_CSV_BYTES, parse_bist_bulletin
from harns.domain.prices import BASIS, PriceBar
from harns.interfaces.cli import main
from harns.storage.artifacts import LocalArtifacts
from harns.storage.prices import encode_prices
from harns.storage.sqlite_research import SQLiteResearchStore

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


def _zip(
    rows: list[list[str]], member: str = "thb202404091.csv", *, header: list[str] = HEADER
) -> bytes:
    text = io.StringIO()
    csv.writer(text, delimiter=";").writerows([header, *rows])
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


def test_padded_exchange_method_preserves_bytes_and_rejects_nuls_elsewhere() -> None:
    header = [*HEADER, "ISLEM YONTEMI"]
    bulletin = parse_bist_bulletin(_zip([[*ROW, "\x00\x00"]], header=header), DAY, ("TEST",))
    assert b"\x00\x00" in bulletin.csv_payload
    for cells in ([*ROW, "\x00"], [*ROW[:-1], "\x00\x00", ""]):
        with pytest.raises(ValueError, match="invalid bulletin text"):
            parse_bist_bulletin(_zip([cells], header=header), DAY, ("TEST",))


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


type AuditWorkspace = tuple[Path, LocalArtifacts, SQLiteResearchStore]


@pytest.fixture
def audit_workspace(tmp_path: Path) -> AuditWorkspace:
    database = tmp_path / "audit.sqlite"
    repository = SQLiteResearchStore(database)
    repository.migrate()
    return database, LocalArtifacts(tmp_path / "artifacts"), repository


def _audit_snapshot(
    workspace: AuditWorkspace,
    provider_symbol: str,
    *,
    session: date = DAY,
    fetched_at: str = "2026-11-20T13:00:00+00:00",
    volume: Decimal | None = Decimal("130"),
    volume_unit: str = "shares",
    currency: str = "TRY",
) -> SnapshotManifest:
    _, artifacts, repository = workspace
    instrument = uuid4()
    bar = PriceBar(
        instrument,
        session,
        None,
        "Europe/Istanbul",
        Decimal("8"),
        Decimal("9"),
        Decimal("7"),
        Decimal("8.5"),
        volume,
        currency,
        volume_unit,
        BASIS,
    )
    return repository.publish(
        SnapshotManifest(
            uuid4(),
            uuid4(),
            instrument,
            provider_symbol,
            artifacts.put(b"synthetic provider capture"),
            artifacts.put(encode_prices((bar,))),
            1,
            json.dumps(
                {
                    "dataset_type": "daily_prices",
                    "interval": "1d",
                    "venue": "XIST",
                    "provider": "yahoo",
                    "source": "test provider response",
                    "start": "2024-04-08",
                    "end_exclusive": "2024-04-13",
                    "timezone": "Europe/Istanbul",
                    "currency": currency,
                    "price_unit": "quote-per-share",
                    "basis": BASIS,
                    "volume_unit": volume_unit,
                    "fetched_at": fetched_at,
                    "parameters": {"auto_adjust": "False"},
                }
            ),
        )
    )


def _audit_args(
    database: Path, snapshot: SnapshotManifest, archive: Path, symbol: str
) -> list[str]:
    return [
        "--database",
        str(database),
        "audit-bist-basis",
        "--snapshot",
        str(snapshot.snapshot_id),
        "--input",
        str(archive),
        "--date",
        DAY.isoformat(),
        "--symbol",
        symbol,
    ]


def test_basis_audit_compares_one_pinned_session_read_only(
    audit_workspace: AuditWorkspace,
    capsys: pytest.CaptureFixture[str],
) -> None:
    database, artifacts, _ = audit_workspace
    selected = _audit_snapshot(audit_workspace, "BIMAS.IS")
    _audit_snapshot(audit_workspace, "BIMAS.IS", session=date(2024, 4, 8))
    archive = database.with_suffix(".zip")
    row = ROW.copy()
    row[1] = "BIMAS.E"
    archive.write_bytes(_zip([row]))
    before_db = database.read_bytes()
    before_artifacts = {p.name: p.read_bytes() for p in artifacts.root.iterdir()}

    assert main(_audit_args(database, selected, archive, "BIMAS")) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["snapshot"]["id"] == str(selected.snapshot_id)
    assert result["snapshot"]["instrument_id"] == str(selected.instrument_id)
    assert selected.prices is not None
    assert result["snapshot"]["source"]["prices"]["digest"] == selected.prices.digest
    assert result["bulletin"]["source"]["zip_sha256"] == sha256(archive.read_bytes()).hexdigest()
    assert result["bulletin"]["quantity"]["value"] == "100"
    assert result["snapshot"]["quantity"]["basis"] == "provider_reported_split_treatment_unverified"
    assert result["snapshot"]["price"]["basis"] == BASIS
    assert result["differences"]["ohlc"] == {
        "open": "-2",
        "high": "-3",
        "low": "-2",
        "close": "-2.5",
    }
    assert result["differences"]["volume"] == "30"
    assert (
        result["price_basis_compatibility"] == result["quantity_basis_compatibility"] == "unknown"
    )
    assert result["replacement_eligible"] is result["point_in_time_eligible"] is False
    assert database.read_bytes() == before_db
    assert {p.name: p.read_bytes() for p in artifacts.root.iterdir()} == before_artifacts


@pytest.mark.parametrize(
    ("symbol", "provider_symbol", "identity_status"),
    [
        ("ASELS", "ASELS.IS", "matching_symbol"),
        ("KOZAL", "TRALT.IS", "dated_exchange_symbol_change"),
    ],
)
def test_basis_audit_reports_snapshot_gap_with_source_row(
    audit_workspace: AuditWorkspace,
    capsys: pytest.CaptureFixture[str],
    symbol: str,
    provider_symbol: str,
    identity_status: str,
) -> None:
    database, _, _ = audit_workspace
    selected = _audit_snapshot(audit_workspace, provider_symbol, session=date(2024, 4, 8))
    archive = database.with_suffix(".zip")
    row = ROW.copy()
    row[1] = f"{symbol}.E"
    archive.write_bytes(_zip([row]))

    assert main(_audit_args(database, selected, archive, symbol)) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["bulletin"]["session_status"] == "present"
    assert result["snapshot"]["session_status"] == "missing_session"
    assert result["differences"]["ohlc"] is result["differences"]["volume"] is None
    assert result["identity"]["status"] == identity_status
    if symbol == "KOZAL":
        notice = result["identity"]["evidence"]
        assert notice["announced_on"] == "2025-11-12"
        assert notice["effective_on"] == "2025-11-24"
        assert notice["exchange_notice"].endswith("/duyuru-41008-TR.pdf")


@pytest.mark.parametrize(
    ("symbol", "provider_symbol", "fetched_at"),
    [
        ("KOZAL", "BIMAS.IS", "2026-11-20T13:00:00+00:00"),
        ("KOZAL", "TRALT.IS", "2025-11-23T13:00:00+00:00"),
    ],
)
def test_basis_audit_rejects_unbound_symbols(
    audit_workspace: AuditWorkspace,
    capsys: pytest.CaptureFixture[str],
    symbol: str,
    provider_symbol: str,
    fetched_at: str,
) -> None:
    database, _, _ = audit_workspace
    snapshot = _audit_snapshot(audit_workspace, provider_symbol, fetched_at=fetched_at)
    archive = database.with_suffix(".zip")
    archive.write_bytes(_zip([ROW]))

    assert main(_audit_args(database, snapshot, archive, symbol)) == 2
    assert json.loads(capsys.readouterr().out)["reason"] == "unbound_bulletin_and_snapshot_symbols"


def test_basis_audit_never_replaces_the_requested_bulletin_symbol(
    audit_workspace: AuditWorkspace,
    capsys: pytest.CaptureFixture[str],
) -> None:
    database, _, _ = audit_workspace
    snapshot = _audit_snapshot(audit_workspace, "TRALT.IS")
    archive = database.with_suffix(".zip")
    row = ROW.copy()
    row[1] = "KOZAL.E"
    archive.write_bytes(_zip([row]))

    assert main(_audit_args(database, snapshot, archive, "TRALT")) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["bulletin"]["session_status"] == "missing_session"
    assert result["differences"]["ohlc"] is result["differences"]["volume"] is None


@pytest.mark.parametrize(
    ("currency", "volume", "volume_unit", "has_price_difference"),
    [
        ("USD", None, "shares", False),
        ("TRY", None, "shares", True),
        ("TRY", Decimal("130"), "provider-index-activity", True),
    ],
)
def test_basis_audit_distinguishes_units_and_missing_volume(
    audit_workspace: AuditWorkspace,
    capsys: pytest.CaptureFixture[str],
    currency: str,
    volume: Decimal | None,
    volume_unit: str,
    has_price_difference: bool,
) -> None:
    database, _, _ = audit_workspace
    archive = database.with_suffix(".zip")
    archive.write_bytes(_zip([ROW]))
    snapshot = _audit_snapshot(
        audit_workspace, "TEST.IS", currency=currency, volume=volume, volume_unit=volume_unit
    )

    assert main(_audit_args(database, snapshot, archive, "TEST")) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["snapshot"]["session_status"] == "present"
    assert result["snapshot"]["price"]["currency"] == currency
    assert result["snapshot"]["quantity"]["unit"] == volume_unit
    assert (result["differences"]["ohlc"] is not None) is has_price_difference
    assert result["differences"]["volume"] is None


def test_basis_audit_refuses_missing_workspace_without_creating_it(
    audit_workspace: AuditWorkspace,
    capsys: pytest.CaptureFixture[str],
) -> None:
    database, _, _ = audit_workspace
    snapshot = _audit_snapshot(audit_workspace, "TEST.IS")
    archive = database.with_suffix(".zip")
    archive.write_bytes(_zip([ROW]))
    missing = database.parent / "absent" / "missing.sqlite"

    assert main(_audit_args(missing, snapshot, archive, "TEST")) == 2
    assert json.loads(capsys.readouterr().out)["error"] == "bist_basis_audit_failed"
    assert not missing.parent.exists()


def test_basis_audit_checks_pinned_price_integrity(
    audit_workspace: AuditWorkspace,
    capsys: pytest.CaptureFixture[str],
) -> None:
    database, artifacts, repository = audit_workspace
    snapshot = _audit_snapshot(audit_workspace, "TEST.IS")
    assert snapshot.prices is not None
    corrupt_ref = replace(snapshot.prices, size=snapshot.prices.size + 1)
    invalid = repository.publish(
        replace(snapshot, snapshot_id=uuid4(), attempt_id=uuid4(), prices=corrupt_ref)
    )
    archive = database.with_suffix(".zip")
    archive.write_bytes(_zip([ROW]))

    assert main(_audit_args(database, invalid, archive, "TEST")) == 2
    assert json.loads(capsys.readouterr().out)["error"] == "bist_basis_audit_failed"
    assert (artifacts.root / snapshot.prices.key).is_file()
