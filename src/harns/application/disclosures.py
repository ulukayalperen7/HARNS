"""Preserve local disclosure bytes and parsed evidence without promoting facts."""

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from decimal import localcontext

from harns.analytics.fundamentals import CALCULATION_VERSION, calculate_reported_metrics
from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.data.financial_facts import NORMALIZATION_VERSION, normalize_reported_facts
from harns.data.kap import PARSER_VERSION, parse_kap_financial
from harns.domain.reference import instant


@dataclass(frozen=True)
class DisclosureImport:
    disclosure_id: int
    imported_at: str
    capture: ArtifactRef
    evidence: ArtifactRef
    tables: int
    rows: int
    reported_facts: ArtifactRef
    fact_count: int
    exclusion_count: int
    reported_metrics: ArtifactRef
    metric_count: int
    comparison_count: int
    metric_exclusion_count: int

    def to_dict(self) -> dict[str, object]:
        return asdict(self) | {"schema_version": "3", "status": "evidence_only"}


def _reported_json(value: object) -> bytes:
    with localcontext() as context:
        context.capitals = 1
        return canonical_json(value)


def import_disclosure(
    payload: bytes,
    expected_disclosure_id: int,
    imported_at: datetime,
    artifacts: ArtifactStore,
    *,
    descriptive: bool = False,
) -> DisclosureImport:
    instant(imported_at)
    imported_at = imported_at.astimezone(UTC)
    disclosure = parse_kap_financial(payload, expected_disclosure_id)
    capture = artifacts.put(payload)
    artifacts.read(capture)
    evidence = artifacts.put(
        canonical_json(
            {
                "schema_version": "1",
                "parser_version": PARSER_VERSION,
                "source_kind": "kap_public_html_local_file",
                "imported_at": imported_at.isoformat(),
                "capture": asdict(capture),
                "disclosure": asdict(disclosure),
                "warnings": [
                    "local_file_source_authenticity_unverified",
                    "source_timezone_unverified",
                    "public_availability_unverified",
                    "revisions_unverified",
                    "not_canonical_financial_facts",
                    "source_retention_and_reuse_rights_require_verification",
                ],
            }
        )
    )
    artifacts.read(evidence)
    reported = normalize_reported_facts(disclosure)
    reported_ref = artifacts.put(
        _reported_json(
            {
                "schema_version": "1",
                "normalization_version": NORMALIZATION_VERSION,
                "source_evidence": asdict(evidence),
                "capture": asdict(capture),
                "source_disclosure_id": disclosure.disclosure_id,
                "result": asdict(reported),
            }
        )
    )
    artifacts.read(reported_ref)
    metrics = calculate_reported_metrics(reported.facts, descriptive=descriptive)
    metrics_ref = artifacts.put(
        _reported_json(
            {
                "schema_version": "1",
                "calculation_version": CALCULATION_VERSION,
                "mode": "descriptive_same_filing" if descriptive else "comparisons_blocked",
                "source_evidence": asdict(evidence),
                "capture": asdict(capture),
                "reported_facts": asdict(reported_ref),
                "source_disclosure_id": disclosure.disclosure_id,
                "result": asdict(metrics),
            }
        )
    )
    artifacts.read(metrics_ref)
    return DisclosureImport(
        disclosure.disclosure_id,
        imported_at.isoformat(),
        capture,
        evidence,
        len(disclosure.tables),
        sum(len(table.rows) for table in disclosure.tables),
        reported_ref,
        len(reported.facts),
        len(reported.exclusions),
        metrics_ref,
        len(metrics.metrics),
        len(metrics.comparisons),
        sum(metric.value is None for metric in metrics.metrics),
    )
