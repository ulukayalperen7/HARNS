"""Immutable publication of explicitly transcribed issuer source measurements."""

from collections.abc import Mapping
from dataclasses import asdict, dataclass
from decimal import localcontext
from urllib.parse import urlsplit

from harns.analytics.issuer_metrics import CALCULATION_VERSION, analyze_issuer_measures
from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.domain.issuer_metrics import ReportedMeasure
from harns.domain.reference import text


@dataclass(frozen=True)
class IssuerMetricsPublication:
    report: ArtifactRef
    source_count: int
    measure_count: int
    computed_count: int
    excluded_count: int
    reported_ratio_count: int


def publish_issuer_metrics(
    measures: tuple[ReportedMeasure, ...],
    sources: Mapping[str, ArtifactRef],
    artifacts: ArtifactStore,
) -> IssuerMetricsPublication:
    required = {measure.source_ref for measure in measures}
    if (
        not measures
        or len({ref.digest for ref in sources.values()}) != len(sources)
        or {ref.digest for ref in sources.values()} != required
    ):
        raise ValueError("pin exactly the distinct referenced issuer sources")
    for url, ref in sources.items():
        text(url, "source_url")
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("issuer source requires a public HTTPS URL without user credentials")
        artifacts.read(ref)
    result = analyze_issuer_measures(measures)
    with localcontext() as context:
        context.capitals = 1
        payload = canonical_json(
            {
                "schema_version": "1",
                "calculation_version": CALCULATION_VERSION,
                "source_kind": "explicit_issuer_measure_transcription",
                "status": "evidence_only",
                "point_in_time_eligible": False,
                "transcription_verified": False,
                "sources": [
                    {"url": url, "artifact": asdict(ref)} for url, ref in sorted(sources.items())
                ],
                "measures": [asdict(measure) for measure in measures],
                "result": asdict(result),
            }
        )
    ref = artifacts.put(payload)
    artifacts.read(ref)
    return IssuerMetricsPublication(
        ref,
        len(sources),
        len(measures),
        sum(m.value is not None for m in result.metrics),
        sum(m.value is None for m in result.metrics),
        len(result.reported_ratios),
    )
