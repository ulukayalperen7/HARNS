"""Separate immutable evidence publication for guarded issuer period changes."""

from dataclasses import asdict, dataclass
from decimal import localcontext

from harns.analytics.issuer_changes import CALCULATION_VERSION, compare_issuer_metrics
from harns.analytics.issuer_metrics import analyze_issuer_measures
from harns.application.issuer_transcription import load_issuer_transcription, parse_issuer_measure
from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json


@dataclass(frozen=True)
class IssuerChangesPublication:
    report: ArtifactRef
    source_report: ArtifactRef
    computed_count: int
    excluded_count: int


def publish_issuer_changes(
    manifest: bytes,
    artifacts: ArtifactStore,
    *,
    descriptive: bool = False,
) -> IssuerChangesPublication:
    imported, source = load_issuer_transcription(manifest, artifacts)
    measures = tuple(parse_issuer_measure(item) for item in source["measures"])
    changes = compare_issuer_metrics(
        analyze_issuer_measures(measures).metrics, descriptive=descriptive
    )
    computed = sum(item.difference is not None for item in changes)
    excluded = sum(item.difference is None for item in changes)
    with localcontext() as context:
        context.capitals = 1
        payload = canonical_json(
            {
                "schema_version": "1",
                "calculation_version": CALCULATION_VERSION,
                "status": "evidence_only",
                "mode": "descriptive_same_source" if descriptive else "comparisons_blocked",
                "point_in_time_eligible": False,
                "source_report": asdict(imported.publication.report),
                "source_transcription": asdict(imported.transcription),
                "comparisons": [asdict(item) for item in changes],
                "computed_count": computed,
                "excluded_count": excluded,
                "warnings": [
                    "same_source_declared_basis_not_independently_verified",
                    "prior_year_same_window_not_sequential_quarter_growth",
                    "ratio_difference_not_relative_percentage_growth",
                    "no_improvement_classification_or_causal_claim",
                    "no_cross_vintage_splice_or_ytd_annualization",
                ],
            }
        )
    ref = artifacts.put(payload)
    artifacts.read(ref)
    return IssuerChangesPublication(
        ref,
        imported.publication.report,
        computed,
        excluded,
    )
