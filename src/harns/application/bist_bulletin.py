"""Archive official-format bulletin evidence without publishing replacement prices."""

from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime

from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.application.verification import retain_verified
from harns.data.bist_bulletin import PARSER_VERSION, parse_bist_bulletin
from harns.domain.reference import instant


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
    source_url = (
        "https://www.borsaistanbul.com/data/thb/"
        f"{session:%Y/%m}/thb{session:%Y%m%d}1.zip"
    )
    document = {
        "schema_version": "1",
        "parser_version": PARSER_VERSION,
        "source_kind": "bist_daily_bulletin_local_zip",
        "source_url": source_url,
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
        "price_basis": "exchange_reported_session_prices",
        "price_currency": "TRY",
        "quantity_semantics": "exchange_reported_TOPLAM_ISLEM_ADEDI",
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
