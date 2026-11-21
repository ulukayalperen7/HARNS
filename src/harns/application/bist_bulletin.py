"""Archive official-format bulletin evidence and audit it against a pinned price snapshot."""

from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime
from hashlib import sha256
from zoneinfo import ZoneInfo

from harns.application.price_research import read_snapshot_bars
from harns.application.snapshots import ArtifactRef, ArtifactStore, SnapshotManifest, canonical_json
from harns.application.verification import read_json, require_string, retain_verified
from harns.data.bist_bulletin import PARSER_VERSION, parse_bist_bulletin
from harns.data.validation import validate
from harns.domain.prices import PriceRequest
from harns.domain.reference import instant

_BULLETIN_PRICE_BASIS = "exchange_reported_session_prices"
_BULLETIN_QUANTITY_BASIS = "exchange_reported_TOPLAM_ISLEM_ADEDI"
_OHLC = ("open", "high", "low", "close")

# Borsa İstanbul notice 41008, section on Equity Market trading codes.
_SYMBOL_CHANGES = {
    ("KOZAL", "TRALT"): (
        date(2025, 11, 12),
        date(2025, 11, 24),
        "https://www.borsaistanbul.com/files/duyuru-41008-TR.pdf",
        "https://www.kap.org.tr/tr/Bildirim/1516560",
    ),
}


class BulletinAuditError(ValueError):
    """An audit input could not be matched to the requested comparison."""


def _bulletin_source_url(session: date) -> str:
    return f"https://www.borsaistanbul.com/data/thb/{session:%Y/%m}/thb{session:%Y%m%d}1.zip"


@dataclass(frozen=True)
class BulletinImport:
    session: str
    selected_row_count: int
    missing_symbols: tuple[str, ...]
    capture: ArtifactRef
    csv_capture: ArtifactRef
    report: ArtifactRef

    def to_dict(self) -> dict[str, object]:
        return asdict(self) | {
            "schema_version": "1",
            "point_in_time_eligible": False,
            "replacement_eligible": False,
            "cross_provider_adjustment_compatibility": "unknown",
        }


def import_bist_bulletin(
    payload: bytes,
    session: date,
    symbols: tuple[str, ...],
    retrieved_at: datetime,
    artifacts: ArtifactStore,
) -> BulletinImport:
    """Retain exact ZIP/CSV bytes and session bars; unknown clocks stay unknown."""
    instant(retrieved_at)
    bulletin = parse_bist_bulletin(payload, session, symbols)
    capture = retain_verified(payload, artifacts)
    csv_capture = retain_verified(bulletin.csv_payload, artifacts)
    document = {
        "schema_version": "1",
        "parser_version": PARSER_VERSION,
        "source_kind": "bist_daily_bulletin_local_zip",
        "source_url": _bulletin_source_url(session),
        "source_authenticity": "unverified_local_file",
        "retrieved_at": retrieved_at.astimezone(UTC).isoformat(),
        "published_at": None,
        "known_at": None,
        "point_in_time_eligible": False,
        "replacement_eligible": False,
        "session": session.isoformat(),
        "requested_symbols": sorted(symbols),
        "missing_symbols": bulletin.missing_symbols,
        "source_row_count": bulletin.source_row_count,
        "member_name": bulletin.member_name,
        "capture": asdict(capture),
        "csv_capture": asdict(csv_capture),
        "price_basis": _BULLETIN_PRICE_BASIS,
        "price_currency": "TRY",
        "quantity_semantics": _BULLETIN_QUANTITY_BASIS,
        "value_semantics": "exchange_reported_TOPLAM_ISLEM_HACMI_TRY",
        "cross_provider_adjustment_compatibility": "unknown",
        "historical_identity_verified": False,
        "bars": [asdict(bar) for bar in bulletin.bars],
        "warnings": [
            "local_file_source_authenticity_unverified",
            "original_publication_and_vintage_unverified",
            "no_cumulative_adjustment_factors",
            "corporate_action_code_is_not_adjustment_factor",
            "no_automatic_ticker_alias_mapping",
            "no_cross_provider_splicing_or_snapshot_publication",
        ],
    }
    report = retain_verified(canonical_json(document), artifacts)
    return BulletinImport(
        session.isoformat(),
        len(bulletin.bars),
        bulletin.missing_symbols,
        capture,
        csv_capture,
        report,
    )


def _audit_identity(
    bulletin_symbol: str, snapshot_symbol: str, session: date, capture_day: date
) -> dict[str, object]:
    if bulletin_symbol == snapshot_symbol:
        return {"status": "matching_symbol", "evidence": None}
    change = _SYMBOL_CHANGES.get((bulletin_symbol, snapshot_symbol))
    if change is not None:
        announced_on, effective_on, notice, kap = change
        if session < effective_on <= capture_day:
            return {
                "status": "dated_exchange_symbol_change",
                "evidence": {
                    "from_symbol": bulletin_symbol,
                    "to_symbol": snapshot_symbol,
                    "announced_on": announced_on,
                    "effective_on": effective_on,
                    "exchange_notice": notice,
                    "kap_disclosure": kap,
                },
            }
    raise BulletinAuditError("unbound_bulletin_and_snapshot_symbols")


def audit_bist_basis(
    payload: bytes,
    session: date,
    symbol: str,
    snapshot: SnapshotManifest,
    artifacts: ArtifactStore,
) -> dict[str, object]:
    """Compare one exact bulletin equity row with one archived daily snapshot."""
    bulletin = parse_bist_bulletin(payload, session, (symbol,), require_selected=False)
    exchange_bar = next(iter(bulletin.bars), None)
    details = read_json(snapshot.details_json.encode())
    if not isinstance(details, dict) or (
        details.get("dataset_type"),
        details.get("interval"),
        details.get("venue"),
        details.get("timezone"),
        details.get("price_unit"),
    ) != ("daily_prices", "1d", "XIST", "Europe/Istanbul", "quote-per-share"):
        raise BulletinAuditError("bist_daily_equity_snapshot_required")

    provider = require_string(details.get("provider"))
    provider_symbol = (
        snapshot.symbol.removesuffix(".IS") if provider == "yahoo" else snapshot.symbol
    )
    fetched_at = datetime.fromisoformat(require_string(details.get("fetched_at")))
    instant(fetched_at)
    identity = _audit_identity(
        symbol, provider_symbol, session, fetched_at.astimezone(ZoneInfo("Europe/Istanbul")).date()
    )
    request = PriceRequest(
        snapshot.instrument_id,
        date.fromisoformat(require_string(details.get("start"))),
        date.fromisoformat(require_string(details.get("end_exclusive"))),
        basis=require_string(details.get("basis")),
    )
    currency = require_string(details.get("currency"))
    volume_unit = require_string(details.get("volume_unit"))
    artifacts.read(snapshot.capture)
    snapshot_bar = next(
        (bar for bar in read_snapshot_bars(snapshot, artifacts) if bar.session_date == session),
        None,
    )
    if snapshot_bar is not None and (
        snapshot_bar.timezone != details["timezone"]
        or snapshot_bar.price_unit != details["price_unit"]
        or snapshot_bar.volume_unit != volume_unit
        or any(
            issue.severity == "error"
            for issue in validate((snapshot_bar,), request, currency, fetched_at)
        )
    ):
        raise BulletinAuditError("invalid_snapshot_session")

    if snapshot_bar is not None:
        snapshot_status = "present"
    elif not request.start <= session < request.end:
        snapshot_status = "outside_snapshot_window"
    elif snapshot.prices is None:
        snapshot_status = "snapshot_rejected"
    else:
        snapshot_status = "missing_session"

    derivation = details.get("derivation")
    exclusion = None
    if isinstance(derivation, dict) and isinstance(derivation.get("exclusions"), list):
        exclusion = next(
            (
                item
                for item in derivation["exclusions"]
                if isinstance(item, dict) and item.get("session_date") == session.isoformat()
            ),
            None,
        )

    local_volume = snapshot_bar.volume if snapshot_bar is not None else None
    ohlc_differences = None
    volume_difference = None
    if exchange_bar is not None and snapshot_bar is not None:
        if currency == "TRY":
            ohlc_differences = {
                field: getattr(snapshot_bar, field) - getattr(exchange_bar, field)
                for field in _OHLC
            }
        if volume_unit == "shares" and local_volume is not None:
            volume_difference = local_volume - exchange_bar.trade_quantity

    return {
        "schema_version": "1",
        "session": session,
        "identity": identity | {"historical_provider_identity_verified": False},
        "bulletin": {
            "symbol": f"{symbol}.E",
            "session_status": "present" if exchange_bar is not None else "missing_session",
            "price": {
                "basis": _BULLETIN_PRICE_BASIS,
                "currency": "TRY",
                "unit": "quote-per-share",
                "ohlc": {field: getattr(exchange_bar, field) for field in _OHLC}
                if exchange_bar is not None
                else None,
            },
            "quantity": {
                "basis": _BULLETIN_QUANTITY_BASIS,
                "unit": "shares",
                "value": exchange_bar.trade_quantity if exchange_bar is not None else None,
            },
            "corporate_action_code": (
                exchange_bar.corporate_action_code if exchange_bar is not None else None
            ),
            "source": {
                "url": _bulletin_source_url(session),
                "authenticity": "unverified_local_file",
                "published_at": None,
                "original_vintage_verified": False,
                "member": bulletin.member_name,
                "parser_version": PARSER_VERSION,
                "zip_sha256": sha256(payload).hexdigest(),
                "csv_sha256": sha256(bulletin.csv_payload).hexdigest(),
            },
        },
        "snapshot": {
            "id": snapshot.snapshot_id,
            "instrument_id": snapshot.instrument_id,
            "symbol": snapshot.symbol,
            "session_status": snapshot_status,
            "session_exclusion": exclusion,
            "price": {
                "basis": request.basis,
                "currency": currency,
                "unit": details["price_unit"],
                "ohlc": {field: getattr(snapshot_bar, field) for field in _OHLC}
                if snapshot_bar is not None
                else None,
            },
            "quantity": {
                "basis": "provider_reported_split_treatment_unverified",
                "unit": volume_unit,
                "value": local_volume,
            },
            "source": {
                "provider": provider,
                "description": details.get("source"),
                "adapter_version": details.get("adapter_version"),
                "library_version": details.get("library_version"),
                "fetched_at": fetched_at,
                "start": request.start,
                "end_exclusive": request.end,
                "parameters": details.get("parameters"),
                "capture": asdict(snapshot.capture),
                "prices": asdict(snapshot.prices) if snapshot.prices is not None else None,
                "manifest_fingerprint": snapshot.fingerprint,
                "parent_snapshot_id": derivation.get("parent_snapshot_id")
                if isinstance(derivation, dict)
                else None,
            },
        },
        "differences": {
            "direction": "snapshot_minus_bulletin",
            "kind": "descriptive",
            "ohlc": ohlc_differences,
            "volume": volume_difference,
        },
        "price_basis_compatibility": "unknown",
        "quantity_basis_compatibility": "unknown",
        "point_in_time_eligible": False,
        "replacement_eligible": False,
    }
