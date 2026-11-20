"""Explicit source-claim attachments; no historical eligibility is inferred."""

import json
from dataclasses import asdict, dataclass
from datetime import date, datetime

from harns.application.issuer_changes import publish_issuer_changes
from harns.application.issuer_transcription import load_issuer_transcription
from harns.application.snapshots import ArtifactStore
from harns.domain.reference import instant, text


@dataclass(frozen=True)
class IssuerEvidenceBinding:
    disclosure_id: int
    issuer_ref: str
    assumed_available_at: datetime
    manifest: bytes

    def __post_init__(self) -> None:
        if type(self.disclosure_id) is not int or self.disclosure_id <= 0:
            raise ValueError("issuer evidence requires a positive disclosure ID")
        text(self.issuer_ref, "issuer_ref")
        instant(self.assumed_available_at)
        if not isinstance(self.manifest, bytes):
            raise ValueError("issuer evidence requires manifest bytes")


def assemble_issuer_evidence(
    bindings: tuple[IssuerEvidenceBinding, ...],
    disclosures: dict[int, datetime | None],
    as_of: datetime,
    artifacts: ArtifactStore,
    *,
    descriptive: bool,
    compare_periods: bool = False,
) -> list[dict[str, object]]:
    if len({item.disclosure_id for item in bindings}) != len(bindings):
        raise ValueError("duplicate issuer evidence disclosure binding")
    if len({item.issuer_ref for item in bindings}) > 1:
        raise ValueError("one study requires one declared issuer")
    attached: list[dict[str, object]] = []
    for binding in sorted(bindings, key=lambda item: item.disclosure_id):
        if binding.disclosure_id not in disclosures:
            raise ValueError("issuer evidence must bind a selected disclosure")
        imported, report = load_issuer_transcription(binding.manifest, artifacts)
        measures = report["measures"]
        if {item["context"]["issuer_ref"] for item in measures} != {binding.issuer_ref}:
            raise ValueError("issuer evidence observations differ from the declared issuer")
        assumed_disclosure = disclosures[binding.disclosure_id]
        reason = None
        if not descriptive:
            reason = "issuer_historical_eligibility_unverified"
        elif binding.assumed_available_at > as_of:
            reason = "assumed_source_after_cutoff"
        elif assumed_disclosure is None or binding.assumed_available_at < assumed_disclosure:
            reason = "assumed_source_before_disclosure"
        else:
            local_day = binding.assumed_available_at.astimezone(assumed_disclosure.tzinfo).date()
            if any(
                date.fromisoformat(value) > local_day
                for item in measures
                for value in (item["context"]["period_end"], item["context"]["price_level_date"])
                if value is not None
            ):
                reason = "observation_after_assumed_source_availability"
        attached.append(
            {
                "disclosure_id": binding.disclosure_id,
                "issuer_ref": binding.issuer_ref,
                "binding_verified": False,
                "point_in_time_eligible": False,
                "assumed_available_at": binding.assumed_available_at.isoformat(),
                "availability_basis": "explicit_assumption_unverified",
                "transcription": asdict(imported.transcription),
                "metric_report_ref": asdict(imported.publication.report),
                "sources": report["sources"],
                "status": "reference_only" if reason else "descriptive_unverified",
                "exclusion_reason": reason,
                "report": None if reason else report,
            }
        )
    return add_issuer_period_changes(attached, bindings, artifacts) if compare_periods else attached


def add_issuer_period_changes(
    attached: list[dict[str, object]],
    bindings: tuple[IssuerEvidenceBinding, ...],
    artifacts: ArtifactStore,
) -> list[dict[str, object]]:
    compared = []
    for item, binding in zip(
        attached, sorted(bindings, key=lambda item: item.disclosure_id), strict=True
    ):
        if item["disclosure_id"] != binding.disclosure_id:
            raise ValueError("issuer evidence differs from the selected binding")
        changes = None
        if item["exclusion_reason"] is None:
            publication = publish_issuer_changes(binding.manifest, artifacts, descriptive=True)
            changes = {
                "publication": asdict(publication),
                "report": json.loads(artifacts.read(publication.report)),
            }
        compared.append({**item, "period_changes": changes})
    return compared
