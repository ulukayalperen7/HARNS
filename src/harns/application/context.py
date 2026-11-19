"""Archive local context claims without certifying source/time/approval semantics."""

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from decimal import localcontext
from hashlib import sha256

from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.application.verification import (
    RetainedArtifacts,
    artifact_ref,
    read_json,
    require_decimal,
    require_fields,
    require_string,
)
from harns.data.transcripts import MAX_CONTEXT_BYTES, PARSER_VERSION, parse_news, parse_webvtt
from harns.domain.context import ContextItem, ContextSource
from harns.domain.reference import instant


@dataclass(frozen=True)
class ContextImport:
    source: ContextSource
    retrieved_at: str
    capture: ArtifactRef
    report: ArtifactRef
    items: tuple[ContextItem, ...]

    def to_dict(self) -> dict[str, object]:
        source = asdict(self.source)
        source["declared_publication_at"] = (
            self.source.declared_publication_at.isoformat()
            if self.source.declared_publication_at is not None
            else None
        )
        with localcontext() as context:
            context.capitals = 1
            source["media_duration_seconds"] = (
                str(self.source.media_duration_seconds)
                if self.source.media_duration_seconds is not None
                else None
            )
        return {
            "schema_version": "1",
            "status": "source_claim_only",
            "source": source,
            "retrieved_at": self.retrieved_at,
            "capture": asdict(self.capture),
            "report": asdict(self.report),
            "item_count": len(self.items),
            "approval_status": "unverified",
            "point_in_time_eligible": False,
        }


def import_context(
    payload: bytes, metadata: ContextSource, retrieved_at: datetime, artifacts: ArtifactStore
) -> ContextImport:
    """Preserve supplied bytes and declared metadata, with no acquisition or approval inference."""
    if not isinstance(metadata, ContextSource):
        raise ValueError("typed context metadata required")
    instant(retrieved_at)
    retrieved_at = retrieved_at.astimezone(UTC)
    if (
        metadata.declared_publication_at is not None
        and metadata.declared_publication_at > retrieved_at
    ):
        raise ValueError("declared publication cannot follow retrieval")
    parser = parse_news if metadata.kind == "news" else parse_webvtt
    items = parser(payload, metadata, sha256(payload).hexdigest())
    capture = artifacts.put(payload)
    if (
        capture.digest != items[0].raw_capture_ref
        or capture.size != len(payload)
        or artifacts.read(capture) != payload
    ):
        raise ValueError("context capture integrity mismatch")
    source = asdict(metadata) | {
        "declared_publication_at": metadata.declared_publication_at.isoformat()
        if metadata.declared_publication_at is not None
        else None,
        "approval_status": "unverified",
        "known_at": None,
        "point_in_time_eligible": False,
    }
    warnings = [
        "local_file_source_authenticity_unverified",
        "source_revision_unverified",
        "declared_publication_unverified",
        "instructor_approval_unverified",
        "source_retention_and_reuse_rights_require_verification",
        "untrusted_source_claims_not_verified_financial_facts",
    ]
    document: dict[str, object] = {
        "schema_version": "1",
        "parser_version": PARSER_VERSION,
        "source": source,
        "source_kind": "local_plain_text" if metadata.kind == "news" else "local_webvtt",
        "retrieved_at": retrieved_at.isoformat(),
        "capture": asdict(capture),
        "items": [
            {
                "source_ref": "#/source",
                "raw_capture_ref": item.raw_capture_ref,
                "ordinal": item.ordinal,
                "text": item.text,
                "cue_id": item.cue_id,
                "start_seconds": item.start_seconds,
                "end_seconds": item.end_seconds,
            }
            for item in items
        ],
        "approval_status": "unverified",
        "known_at": None,
        "point_in_time_eligible": False,
        "warnings": warnings,
    }
    if metadata.kind == "speech":
        exceeding = [
            item.ordinal
            for item in items
            if metadata.media_duration_seconds is not None
            and item.end_seconds is not None
            and item.end_seconds > metadata.media_duration_seconds
        ]
        document["media_alignment"] = {
            "verified": False,
            "declared_duration_seconds": metadata.media_duration_seconds,
            "exceeding_cue_ordinals": exceeding,
        }
        warnings.append("media_alignment_unverified")
        if exceeding:
            warnings.append("cue_times_exceed_declared_media_duration")
    with localcontext() as context:
        context.capitals = 1
        report_bytes = canonical_json(document)
        report = artifacts.put(report_bytes)
    if (
        report.digest != sha256(report_bytes).hexdigest()
        or report.size != len(report_bytes)
        or artifacts.read(report) != report_bytes
    ):
        raise ValueError("context report integrity mismatch")
    return ContextImport(metadata, retrieved_at.isoformat(), capture, report, items)


def load_context(manifest: bytes, artifacts: ArtifactStore) -> ContextImport:
    """Reproduce retained claim bytes/metadata; source truth and approval stay unverified."""
    if not manifest or len(manifest) > 65536:
        raise ValueError("context manifest size limit")
    fields = require_fields(
        read_json(manifest),
        {
            "schema_version",
            "status",
            "source",
            "retrieved_at",
            "capture",
            "report",
            "item_count",
            "approval_status",
            "point_in_time_eligible",
        },
    )
    if (
        fields["schema_version"] != "1"
        or fields["status"] != "source_claim_only"
        or fields["approval_status"] != "unverified"
        or fields["point_in_time_eligible"] is not False
    ):
        raise ValueError("unsupported context import manifest")
    count = fields["item_count"]
    if type(count) is not int or count < 1:
        raise ValueError("context item count requires a positive integer")
    source = require_fields(
        fields["source"],
        {
            "source_url",
            "kind",
            "title",
            "declared_publication_at",
            "speaker",
            "channel",
            "media_duration_seconds",
        },
    )
    publication = source["declared_publication_at"]
    duration = source["media_duration_seconds"]
    metadata = ContextSource(
        require_string(source["source_url"]),
        require_string(source["kind"]),
        require_string(source["title"]),
        datetime.fromisoformat(require_string(publication)) if publication is not None else None,
        require_string(source["speaker"]) if source["speaker"] is not None else None,
        require_string(source["channel"]) if source["channel"] is not None else None,
        require_decimal(duration) if duration is not None else None,
    )
    capture, report = artifact_ref(fields["capture"]), artifact_ref(fields["report"])
    if capture.size > MAX_CONTEXT_BYTES or report.size > 16 * 1024 * 1024:
        raise ValueError("context source artifact size limit")
    payload = artifacts.read(capture)
    try:
        reproduced = import_context(
            payload,
            metadata,
            datetime.fromisoformat(require_string(fields["retrieved_at"])),
            RetainedArtifacts(artifacts),
        )
    except OverflowError as error:
        raise ValueError("context timestamp exceeds supported date range") from error
    if reproduced.to_dict() != fields:
        raise ValueError("context manifest differs from reproduced retained source")
    return reproduced
