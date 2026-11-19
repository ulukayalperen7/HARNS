"""Retain CBRT-published TURKSTAT CPI changes without certifying availability."""

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from decimal import localcontext

from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.application.verification import retain_verified
from harns.data.inflation import PARSER_VERSION, parse_cbrt_cpi
from harns.domain.reference import instant

SOURCE_URL = (
    "https://www.tcmb.gov.tr/wps/wcm/connect/EN/TCMB%2BEN/Main%2BMenu/Statistics/"
    "Inflation%2BData/Consumer%2BPrices"
)


@dataclass(frozen=True)
class InflationImport:
    retrieved_at: str
    source_url: str
    row_count: int
    base_label_mismatch: bool
    capture: ArtifactRef
    report: ArtifactRef

    def to_dict(self) -> dict[str, object]:
        return asdict(self) | {"schema_version": "1", "point_in_time_eligible": False}


def import_cbrt_cpi(
    payload: bytes, retrieved_at: datetime, artifacts: ArtifactStore
) -> InflationImport:
    """Archive local bytes and monthly changes; source labels remain unresolved."""
    instant(retrieved_at)
    retrieved = retrieved_at.astimezone(UTC).isoformat()
    history = parse_cbrt_cpi(payload)
    capture = retain_verified(payload, artifacts)
    warnings = [
        "local_file_source_authenticity_unverified",
        "source_revisions_unverified",
        "publication_and_public_availability_unverified",
        "observation_month_does_not_establish_release_time",
        "reported_percent_changes_not_index_levels",
    ]
    if history.base_label_mismatch:
        warnings.append("source_base_label_mismatch")
    document = {
        "schema_version": "1",
        "parser_version": PARSER_VERSION,
        "parser_scope": "single_CPI_table_explicit_year_to_year_and_month_to_month_changes",
        "source_kind": "cbrt_published_turkstat_cpi_html_local_file",
        "source_url": SOURCE_URL,
        "publisher": "CBRT",
        "statistical_origin": "TURKSTAT",
        "retrieved_at": retrieved,
        "published_at": None,
        "known_at": None,
        "point_in_time_eligible": False,
        "value_unit": "percent_change",
        "date_semantics": "first_day_identifies_observation_month_only",
        "base_label_mismatch": history.base_label_mismatch,
        "capture": asdict(capture),
        "history": asdict(history),
        "warnings": warnings,
    }
    with localcontext() as context:
        context.capitals = 1
        report = retain_verified(canonical_json(document), artifacts)
    return InflationImport(
        retrieved,
        SOURCE_URL,
        len(history.observations),
        history.base_label_mismatch,
        capture,
        report,
    )
