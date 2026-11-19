"""Retain local policy captures with separate unverified provenance reports."""

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from decimal import localcontext
from enum import StrEnum

from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.application.verification import (
    RetainedArtifacts,
    artifact_ref,
    read_json,
    require_fields,
    require_string,
    retain_verified,
)
from harns.data.policy import (
    FED_YEARS,
    MAX_PAYLOAD_BYTES,
    PARSER_VERSION,
    parse_cbrt_policy,
    parse_fed_policy,
)
from harns.domain.policy import PolicyHistory
from harns.domain.reference import instant


class PolicySource(StrEnum):
    CBRT = "cbrt"
    FED = "fed"


_URLS = {
    PolicySource.CBRT: (
        "https://www.tcmb.gov.tr/wps/wcm/connect/tr/tcmb%2Btr/main%2Bmenu/"
        "temel%2Bfaaliyetler/para%2Bpolitikasi/merkez%2Bbankasi%2Bfaiz%2Boranlari/1%2Bhafta%2Brepo"
    ),
    PolicySource.FED: "https://www.federalreserve.gov/monetarypolicy/openmarket.htm",
}


@dataclass(frozen=True)
class PolicyImport:
    source: PolicySource
    retrieved_at: str
    source_url: str
    row_count: int
    capture: ArtifactRef
    report: ArtifactRef

    def to_dict(self) -> dict[str, object]:
        return asdict(self) | {"schema_version": "1", "point_in_time_eligible": False}


def import_policy(
    payload: bytes,
    source: PolicySource,
    retrieved_at: datetime,
    artifacts: ArtifactStore,
) -> PolicyImport:
    """Archive bytes and effective levels without inferring announcement availability."""
    if not isinstance(source, PolicySource):
        raise ValueError("unsupported policy source")
    instant(retrieved_at)
    retrieved = retrieved_at.astimezone(UTC).isoformat()
    history = (
        parse_cbrt_policy(payload) if source is PolicySource.CBRT else parse_fed_policy(payload)
    )
    capture = retain_verified(payload, artifacts)
    scope: dict[str, object] = (
        {"table_id": "midTable", "date_format": "dd.mm.yyyy", "years": "all_table_rows"}
        if source is PolicySource.CBRT
        else {
            "table_class": "pubtables",
            "year_heading": "nearest_preceding_h4",
            "years": FED_YEARS,
        }
    )
    document = {
        "schema_version": "1",
        "parser_version": PARSER_VERSION,
        "parser_scope": scope,
        "source_kind": f"{source.value}_policy_html_local_file",
        "source_url": _URLS[source],
        "retrieved_at": retrieved,
        "published_at": None,
        "known_at": None,
        "point_in_time_eligible": False,
        "rate_unit": "annual_percent",
        "change_unit": "basis_points",
        "date_semantics": "effective_date",
        "capture": asdict(capture),
        "history": asdict(history),
        "warnings": [
            "local_file_source_authenticity_unverified",
            "source_revisions_unverified",
            "announcement_and_public_availability_unverified",
            "effective_dates_do_not_establish_announcement_times_or_unchanged_decisions",
        ],
    }
    with localcontext() as context:
        context.capitals = 1
        report = retain_verified(canonical_json(document), artifacts)
    return PolicyImport(source, retrieved, _URLS[source], len(history.rates), capture, report)


def load_policy(manifest: bytes, artifacts: ArtifactStore) -> tuple[PolicyImport, PolicyHistory]:
    """Reproduce a selected import from retained source bytes without writing."""
    document = require_fields(
        read_json(manifest),
        {
            "source",
            "retrieved_at",
            "source_url",
            "row_count",
            "capture",
            "report",
            "schema_version",
            "point_in_time_eligible",
        },
    )
    count = document["row_count"]
    if (
        document["schema_version"] != "1"
        or document["point_in_time_eligible"] is not False
        or type(count) is not int
        or count < 1
    ):
        raise ValueError("unsupported policy manifest")
    imported = PolicyImport(
        PolicySource(require_string(document["source"])),
        require_string(document["retrieved_at"]),
        require_string(document["source_url"]),
        count,
        artifact_ref(document["capture"]),
        artifact_ref(document["report"]),
    )
    if imported.capture.size > MAX_PAYLOAD_BYTES or imported.report.size > 16 * 1024 * 1024:
        raise ValueError("policy source artifact size limit")
    payload = artifacts.read(imported.capture)
    artifacts.read(imported.report)
    reproduced = import_policy(
        payload,
        imported.source,
        datetime.fromisoformat(imported.retrieved_at),
        RetainedArtifacts(artifacts),
    )
    if reproduced.to_dict() != document:
        raise ValueError("policy manifest differs from reproduced source report")
    parser = parse_cbrt_policy if imported.source is PolicySource.CBRT else parse_fed_policy
    return imported, parser(payload)
