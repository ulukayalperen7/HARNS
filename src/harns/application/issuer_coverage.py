"""Read-only coverage of reproduced issuer source claims; no eligibility upgrade."""

from collections import Counter
from dataclasses import dataclass

from harns.application.issuer_transcription import load_issuer_transcription
from harns.application.snapshots import ArtifactRef, ArtifactStore
from harns.domain.issuer_metrics import MeasureContext


@dataclass(frozen=True)
class IssuerWindowCoverage:
    name: str
    source_ref: str
    context: MeasureContext
    available: bool
    exclusion_reason: str | None


@dataclass(frozen=True)
class IssuerSourceCoverage:
    report: ArtifactRef
    transcription: ArtifactRef
    source_digests: tuple[str, ...]
    windows: tuple[IssuerWindowCoverage, ...]
    computed_margin_count: int
    standalone_quarter_margin_count: int
    computed_leverage_count: int
    reported_leverage_count: int
    exclusions: tuple[tuple[str, int], ...]
    point_in_time_eligible: bool = False
    historical_gates: tuple[str, ...] = (
        "publication_and_availability_unverified",
        "original_source_vintage_unverified",
        "transcription_and_definitions_unverified",
    )


def inspect_issuer_coverage(
    manifests: tuple[bytes, ...], artifacts: ArtifactStore
) -> tuple[IssuerSourceCoverage, ...]:
    """Enumerate all current/comparative windows without combining source vintages."""
    if not manifests or len(manifests) > 64:
        raise ValueError("select between one and 64 issuer manifests")
    rows = []
    seen: set[str] = set()
    for manifest in manifests:
        imported, report = load_issuer_transcription(manifest, artifacts)
        if imported.publication.report.digest in seen:
            raise ValueError("duplicate issuer report")
        seen.add(imported.publication.report.digest)
        metrics = report["result"]["metrics"]
        ratios = report["result"]["reported_ratios"]
        windows = tuple(
            IssuerWindowCoverage(
                item["name"],
                item["source_ref"],
                _context(item["context"]),
                item["value"] is not None,
                item.get("reason"),
            )
            for item in (*metrics, *ratios)
        )
        margins = [
            item for item in windows if item.name == "issuer_ebitda_margin" and item.available
        ]
        rows.append(
            IssuerSourceCoverage(
                imported.publication.report,
                imported.transcription,
                tuple(sorted(source["artifact"]["digest"] for source in report["sources"])),
                windows,
                len(margins),
                sum(item.context.period_basis == "quarter" for item in margins),
                sum(item.name == "net_debt_to_ebitda" and item.available for item in windows),
                len(ratios),
                tuple(
                    sorted(
                        Counter(
                            item.exclusion_reason
                            for item in windows
                            if item.exclusion_reason is not None
                        ).items()
                    )
                ),
            )
        )
    return tuple(sorted(rows, key=lambda row: row.report.digest))


def _context(document: dict[str, str | None]) -> MeasureContext:
    from datetime import date

    return MeasureContext(
        issuer_ref=str(document["issuer_ref"]),
        scope=str(document["scope"]),
        currency=str(document["currency"]),
        period_start=date.fromisoformat(document["period_start"])
        if document["period_start"]
        else None,
        period_end=date.fromisoformat(str(document["period_end"])),
        period_basis=str(document["period_basis"]),
        accounting_basis=document["accounting_basis"],
        measurement_basis=document["measurement_basis"],
        price_level_date=date.fromisoformat(document["price_level_date"])
        if document["price_level_date"]
        else None,
    )
