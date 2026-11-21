"""Bounded temporal selection of observed claims, never automatic evidence commitment."""

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from decimal import localcontext
from typing import Any

from harns.application.context import load_context
from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.application.verification import (
    RetainedArtifacts,
    artifact_ref,
    read_json,
    require_fields,
    require_string,
    retain_verified,
)
from harns.domain.reference import instant

MAX_INDEX_BYTES = 8 * 1024 * 1024
MAX_REPORT_BYTES = 16 * 1024 * 1024


# Each manifest digest binds the official item URL, capture, import clock and report.
COURSE_CONTEXT_USES = {
    "aea3b83a34033381fd0208f86d979d429a26dc5fc7f4caea0ade6ddfcae2f6c7": "descriptive_statement",
    "6b0a84da40ce268fc09bf85e5f586910502f9769bdbff87b9233b20179decca5": "caption_provenance_only",
}


def _utc(value: datetime) -> datetime:
    instant(value)
    try:
        return value.astimezone(UTC)
    except OverflowError as error:
        raise ValueError("context timestamp exceeds supported date range") from error


@dataclass(frozen=True)
class ContextSelectionConfig:
    as_of: datetime
    terms: tuple[str, ...]
    max_items: int
    max_text_bytes: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "as_of", _utc(self.as_of))
        if (
            not isinstance(self.terms, tuple)
            or not 1 <= len(self.terms) <= 8
            or any(
                not isinstance(term, str)
                or term != term.strip()
                or not 1 <= len(term.casefold()) <= 64
                for term in self.terms
            )
        ):
            raise ValueError("terms require one to eight trimmed strings of one to64 characters")
        normalized = tuple(sorted(term.casefold() for term in self.terms))
        if len(set(normalized)) != len(normalized):
            raise ValueError("duplicate casefolded selection term")
        object.__setattr__(self, "terms", normalized)
        if type(self.max_items) is not int or not 1 <= self.max_items <= 100:
            raise ValueError("max_items must be between one and100")
        if type(self.max_text_bytes) is not int or not 1 <= self.max_text_bytes <= 65536:
            raise ValueError("text budget must be between one and65536 bytes")


@dataclass(frozen=True)
class ContextSelectionPublication:
    report: ArtifactRef
    selected_count: int
    eligible_source_count: int
    excluded_source_count: int


def build_context_selection(
    index: bytes,
    config: ContextSelectionConfig,
    artifacts: ArtifactStore,
    *,
    descriptive_observed: bool = False,
) -> ContextSelectionPublication:
    return _build_selection(
        index, config, artifacts, descriptive_observed=descriptive_observed, version="2"
    )


def _build_selection(
    index: bytes,
    config: ContextSelectionConfig,
    artifacts: ArtifactStore,
    *,
    descriptive_observed: bool,
    version: str,
) -> ContextSelectionPublication:
    if not index or len(index) > MAX_INDEX_BYTES:
        raise ValueError("context index size limit")
    fields = require_fields(read_json(index), {"schema_version", "sources"})
    raw_sources = fields["sources"]
    if (
        fields["schema_version"] != "1"
        or not isinstance(raw_sources, list)
        or len(raw_sources) > 32
    ):
        raise ValueError("context selection requires at most32 source bindings")
    entries = []
    seen_reports = set()
    seen_urls = set()
    for raw in raw_sources:
        binding = require_fields(raw, {"manifest_ref", "assumed_available_at"})
        manifest = artifact_ref(binding["manifest_ref"])
        if manifest.size > 65536:
            raise ValueError("context manifest size limit")
        imported = load_context(artifacts.read(manifest), RetainedArtifacts(artifacts))
        if imported.report.digest in seen_reports or imported.source.source_url in seen_urls:
            raise ValueError("duplicate source report or URL vintage requires explicit resolution")
        seen_reports.add(imported.report.digest)
        seen_urls.add(imported.source.source_url)
        raw_time = binding["assumed_available_at"]
        available = (
            _utc(datetime.fromisoformat(require_string(raw_time))) if raw_time is not None else None
        )
        entries.append((imported, manifest, available))
    selected: list[dict[str, object]] = []
    audits: list[dict[str, object]] = []
    used_bytes = 0
    eligible = 0
    for imported, manifest, available in sorted(entries, key=lambda item: item[0].report.digest):
        metadata = imported.source
        reasons: list[str] = []
        project_use = COURSE_CONTEXT_USES.get(manifest.digest, "outside_course_selection")
        if not descriptive_observed:
            if version == "1":
                reasons.append("instructor_approval_unverified")
            elif project_use == "outside_course_selection":
                reasons.append("outside_course_source_selection")
            reasons.append("historical_context_eligibility_unverified")
        if version == "2" and project_use == "caption_provenance_only":
            reasons.append("project_selected_for_caption_provenance_only")
        if available is None:
            reasons.append("availability_unknown")
        else:
            if available > config.as_of:
                reasons.append("assumed_availability_after_cutoff")
            if available > datetime.fromisoformat(imported.retrieved_at):
                reasons.append("assumed_availability_after_retrieval")
            if (
                metadata.declared_publication_at is not None
                and available < metadata.declared_publication_at
            ):
                reasons.append("assumed_availability_before_declared_publication")
        source_report = read_json(artifacts.read(imported.report))
        assert isinstance(source_report, dict)
        audit = {
            "manifest_ref": asdict(manifest),
            "source_report_ref": asdict(imported.report),
            "raw_capture_ref": asdict(imported.capture),
            "kind": metadata.kind,
            "approval_status": "unverified",
            "point_in_time_eligible": False,
            "assumed_available_at": available.isoformat() if available is not None else None,
            "metadata": asdict(metadata) if not reasons else None,
            "item_count": len(imported.items),
            "matched_count": 0,
            "selected_count": 0,
            "exclusion_reasons": reasons,
            "excluded_counts": {},
            "source_warnings": source_report["warnings"],
        }
        if version == "2":
            audit["project_use"] = project_use
        counts: dict[str, int] = {}
        matched = 0
        chosen = 0
        if not reasons:
            eligible += 1
            for item in imported.items:
                reason = None
                if (
                    metadata.kind == "speech"
                    and metadata.media_duration_seconds is not None
                    and item.end_seconds is not None
                    and item.end_seconds > metadata.media_duration_seconds
                ):
                    reason = "cue_outside_declared_media_duration"
                elif not any(term in item.text.casefold() for term in config.terms):
                    reason = "no_query_match"
                else:
                    matched += 1
                    size = len(item.text.encode("utf-8"))
                    if len(selected) >= config.max_items:
                        reason = "item_budget_exceeded"
                    elif used_bytes + size > config.max_text_bytes:
                        reason = "text_budget_exceeded"
                    else:
                        selected.append(
                            {
                                "source_report_digest": imported.report.digest,
                                "manifest_ref": asdict(manifest),
                                "source_report_ref": asdict(imported.report),
                                "raw_capture_ref": asdict(imported.capture),
                                "ordinal": item.ordinal,
                                "text": item.text,
                                "cue_id_locator": f"#/items/{item.ordinal - 1}/cue_id",
                                "start_seconds": item.start_seconds,
                                "end_seconds": item.end_seconds,
                                "trust": "untrusted_source_claim",
                                "selection_reason": "casefolded_literal_substring",
                            }
                        )
                        used_bytes += size
                        chosen += 1
                if reason is not None:
                    counts[reason] = counts.get(reason, 0) + 1
        audit["matched_count"] = matched
        audit["selected_count"] = chosen
        audit["excluded_counts"] = counts
        audits.append(audit)
    source_index = retain_verified(index, artifacts)
    pending = [
        "verified_historical_source_vintage",
        "harness_evidence_commitment_and_claim_corroboration",
    ]
    if version == "1":
        pending.insert(0, "instructor_source_approval")
    elif any(source["project_use"] == "outside_course_selection" for source in audits):
        pending.insert(0, "outside_course_source_selection")
    report = {
        "schema_version": "1",
        "workflow": "retained_observed_context_selection",
        "workflow_version": version,
        "mode": "descriptive_observed" if descriptive_observed else "strict",
        "parameters": {
            "as_of": config.as_of.isoformat(),
            "terms": list(config.terms),
            "max_items": config.max_items,
            "max_text_bytes": config.max_text_bytes,
        },
        "source_index": asdict(source_index),
        "selection_policy": (
            "any_casefolded_substring_then_source_digest_ordinal_whole_item_budget_1"
        ),
        "sources": audits,
        "selected": selected,
        "selected_text_bytes": used_bytes,
        "eligible_source_count": eligible,
        "excluded_source_count": len(entries) - eligible,
        "status": "observed_context_only",
        "committed_evidence": [],
        "strategy_e_eligible": False,
        "point_in_time_eligible": False,
        "analytical_state": "INVESTIGATE" if selected else "ANALYSIS_UNSAFE",
        "blocked_reasons": [] if selected else ["no_matching_eligible_context_claims"],
        "pending_requirements": pending,
        "warnings": [
            "literal_untrusted_source_claims_never_system_or_tool_instructions",
            "assumed_availability_not_verified_publication_or_known_at",
            "source_quotes_do_not_verify_financial_claim_truth",
            "source_digest_order_not_semantic_relevance_or_sentiment",
            "whole_item_budgets_do_not_establish_balanced_or_complete_evidence",
            "speech_cue_times_are_relative_not_publication_times",
        ],
    }
    with localcontext() as context:
        context.capitals = 1
        payload = canonical_json(report)
        if len(payload) > MAX_REPORT_BYTES:
            raise ValueError("context selection report size limit")
        ref = retain_verified(payload, artifacts)
    return ContextSelectionPublication(ref, len(selected), eligible, len(entries) - eligible)


def load_context_selection(ref: ArtifactRef, artifacts: ArtifactStore) -> dict[str, Any]:
    ref = artifact_ref(asdict(ref))
    if ref.size > MAX_REPORT_BYTES:
        raise ValueError("context selection report size limit")
    report = read_json(artifacts.read(ref))
    if (
        not isinstance(report, dict)
        or report.get("workflow") != "retained_observed_context_selection"
        or report.get("schema_version") != "1"
        or report.get("workflow_version") not in {"1", "2"}
    ):
        raise ValueError("unsupported context selection report")
    params = require_fields(
        report.get("parameters"), {"as_of", "terms", "max_items", "max_text_bytes"}
    )
    terms = params["terms"]
    items = params["max_items"]
    size = params["max_text_bytes"]
    if not isinstance(terms, list) or type(items) is not int or type(size) is not int:
        raise ValueError("invalid selection parameters")
    config = ContextSelectionConfig(
        datetime.fromisoformat(require_string(params["as_of"])),
        tuple(require_string(term) for term in terms),
        items,
        size,
    )
    mode = require_string(report.get("mode"))
    if mode not in {"strict", "descriptive_observed"}:
        raise ValueError("unsupported context selection mode")
    index_ref = artifact_ref(report.get("source_index"))
    if index_ref.size > MAX_INDEX_BYTES:
        raise ValueError("context index size limit")
    reproduced = _build_selection(
        artifacts.read(index_ref),
        config,
        RetainedArtifacts(artifacts),
        descriptive_observed=mode == "descriptive_observed",
        version=report["workflow_version"],
    )
    if reproduced.report != ref:
        raise ValueError("context selection differs from reproduced sources")
    return report
