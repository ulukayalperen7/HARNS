"""Archive captured CBRT FX bytes with explicit unverified availability."""

from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime
from decimal import localcontext
from zoneinfo import ZoneInfo

from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.data.cbrt import PARSER_VERSION, parse_cbrt_fx
from harns.domain.reference import instant


@dataclass(frozen=True)
class CbrtFxImport:
    observation_date: date
    retrieved_at: str
    source_url: str
    capture: ArtifactRef
    report: ArtifactRef

    def to_dict(self) -> dict[str, object]:
        return asdict(self) | {
            "schema_version": "1",
            "observation_date": self.observation_date.isoformat(),
            "point_in_time_eligible": False,
        }


def import_cbrt_fx(
    payload: bytes,
    expected_date: date,
    retrieved_at: datetime,
    artifacts: ArtifactStore,
) -> CbrtFxImport:
    """Preserve a local capture; a computed official URL does not authenticate it."""
    instant(retrieved_at)
    retrieved_at = retrieved_at.astimezone(UTC)
    dataset = parse_cbrt_fx(payload, expected_date)
    if expected_date > retrieved_at.astimezone(ZoneInfo("Europe/Istanbul")).date():
        raise ValueError("FX observation cannot postdate declared retrieval")
    source_url = f"https://www.tcmb.gov.tr/kurlar/{expected_date:%Y%m}/{expected_date:%d%m%Y}.xml"
    capture = artifacts.put(payload)
    artifacts.read(capture)
    document = {
        "schema_version": "1",
        "parser_version": PARSER_VERSION,
        "source_kind": "cbrt_daily_fx_xml_local_file",
        "source_url": source_url,
        "retrieved_at": retrieved_at.isoformat(),
        "published_at": None,
        "known_at": None,
        "point_in_time_eligible": False,
        "rate_unit": "TRY_per_source_unit",
        "capture": asdict(capture),
        "dataset": asdict(dataset),
        "warnings": [
            "indicative_not_executable",
            "local_file_source_authenticity_unverified",
            "public_availability_unverified",
            "vintage_unverified",
            "source_retention_and_reuse_rights_require_verification",
        ],
    }
    with localcontext() as context:
        context.capitals = 1
        report = artifacts.put(canonical_json(document))
    artifacts.read(report)
    return CbrtFxImport(expected_date, retrieved_at.isoformat(), source_url, capture, report)
