"""Discover retained source inputs and publish observed claims within a local workspace."""

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Any, Protocol

from harns.application.context import ContextImport, import_context, load_context
from harns.application.context_selection import (
    ContextSelectionConfig,
    build_context_selection,
    load_context_selection,
)
from harns.application.macro_bundle import load_macro_bundle
from harns.application.macro_context import load_macro_context
from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.application.verification import artifact_ref, read_json, retain_verified
from harns.domain.context import ContextSource
from harns.domain.reference import instant

_REPORTS = {
    "macro_context": ("CBRT FX context", load_macro_context),
    "macro_bundle": ("Macro evidence bundle", load_macro_bundle),
    "context_selection": ("Observed context selection", load_context_selection),
}
_CATALOG_KINDS = {*_REPORTS, "source_manifest"}
_MAX_MANIFEST_BYTES = 65536
_SELECTION_AUDIT_FIELDS = (
    "manifest_ref",
    "source_report_ref",
    "raw_capture_ref",
    "kind",
    "approval_status",
    "point_in_time_eligible",
    "assumed_available_at",
    "item_count",
    "matched_count",
    "selected_count",
    "exclusion_reasons",
    "excluded_counts",
    "source_warnings",
)


class ContextCatalog(Protocol):
    def add(self, kind: str, ref: ArtifactRef, as_of: str | None) -> None: ...

    def list(
        self, kind: str, *, as_of: str | None = None, limit: int = 25, offset: int = 0
    ) -> tuple[ArtifactRef, ...]: ...


@dataclass(frozen=True)
class ContextSelectionSource:
    manifest_ref: ArtifactRef
    assumed_available_at: datetime | None = None


@dataclass(frozen=True)
class ContextCatalogPage:
    records: list[dict[str, Any]]
    omitted: int
    has_more: bool


def _utc_iso(value: datetime) -> str:
    instant(value)
    try:
        return value.astimezone(UTC).isoformat()
    except OverflowError as error:
        raise ValueError("context timestamp exceeds supported date range") from error


def _source_metadata(ref: ArtifactRef, imported: ContextImport) -> dict[str, Any]:
    manifest = imported.to_dict()
    return {
        "kind": "source_manifest",
        "label": imported.source.title,
        "reference": asdict(ref),
        "point_in_time_eligible": manifest["point_in_time_eligible"],
        "approval_status": manifest["approval_status"],
        "source": manifest["source"],
        "retrieved_at": manifest["retrieved_at"],
        "item_count": manifest["item_count"],
        "raw_capture_ref": manifest["capture"],
        "source_report_ref": manifest["report"],
    }


def _report_metadata(kind: str, ref: ArtifactRef, report: dict[str, Any]) -> dict[str, Any]:
    params = report["parameters"]
    metadata = {
        "kind": kind,
        "label": _REPORTS[kind][0],
        "reference": asdict(ref),
        "mode": report["mode"],
        "as_of": params["as_of"],
        "point_in_time_eligible": report["point_in_time_eligible"],
        "analytical_state": report["analytical_state"],
        "warnings": report["warnings"],
    }
    if kind == "macro_context":
        return metadata | {
            "start": params["start"],
            "assumed_fixing_time": params["assumed_fixing_time"],
            "observation_count": len(report["observations"]),
            "excluded_source_count": len(report["excluded_sources"]),
            "unavailable_count": len(report["unavailable"]),
        }
    if kind == "macro_bundle":
        return metadata | {
            "start": params["start"],
            "fx_context_ref": report["source_contexts"]["fx"],
            "available_count": report["available_count"],
            "unavailable_count": report["unavailable_count"],
            "blocked_reasons": report["blocked_reasons"],
        }
    sources = report["sources"]
    return metadata | {
        "status": report["status"],
        "selected_count": len(report["selected"]),
        "selected_text_bytes": report["selected_text_bytes"],
        "source_count": len(sources),
        "eligible_source_count": report["eligible_source_count"],
        "excluded_source_count": report["excluded_source_count"],
        "strategy_e_eligible": report["strategy_e_eligible"],
        "committed_evidence_count": len(report["committed_evidence"]),
        "blocked_reasons": report["blocked_reasons"],
        "pending_requirements": report["pending_requirements"],
        "sources": [
            {field: source[field] for field in _SELECTION_AUDIT_FIELDS} for source in sources
        ],
    }


class ResearchContextCatalog:
    def __init__(self, artifacts: ArtifactStore, catalog: ContextCatalog) -> None:
        self.artifacts = artifacts
        self.catalog = catalog

    def inspect(self, kind: str, ref: ArtifactRef) -> dict[str, Any]:
        ref = artifact_ref(asdict(ref))
        if kind not in _CATALOG_KINDS:
            raise ValueError("unsupported research context catalog kind")
        if kind == "source_manifest":
            if ref.size > _MAX_MANIFEST_BYTES:
                raise ValueError("context manifest size limit")
            imported = load_context(self.artifacts.read(ref), self.artifacts)
            return _source_metadata(ref, imported)
        return _report_metadata(kind, ref, _REPORTS[kind][1](ref, self.artifacts))

    def register(self, kind: str, ref: ArtifactRef) -> dict[str, Any]:
        metadata = self.inspect(kind, ref)
        self.catalog.add(kind, ref, metadata.get("as_of"))
        return metadata

    def list(
        self, kind: str, *, as_of: datetime | None = None, limit: int = 24, offset: int = 0
    ) -> ContextCatalogPage:
        if kind not in _CATALOG_KINDS:
            raise ValueError("unsupported research context catalog kind")
        if type(limit) is not int or not 1 <= limit <= 24:
            raise ValueError("context catalog page size must be between one and 24")
        cutoff = _utc_iso(as_of) if as_of is not None else None
        refs = self.catalog.list(kind, as_of=cutoff, limit=limit + 1, offset=offset)
        result = []
        omitted = 0
        for ref in refs[:limit]:
            try:
                metadata = self.inspect(kind, ref)
                if cutoff is not None and metadata.get("as_of") != cutoff:
                    raise ValueError("retained context cutoff differs from its catalog entry")
            except (ValueError, TypeError, KeyError, OSError):
                omitted += 1
                continue
            result.append(metadata)
        return ContextCatalogPage(result, omitted, len(refs) > limit)

    def import_source(
        self, payload: bytes, metadata: ContextSource, retrieved_at: datetime
    ) -> dict[str, Any]:
        imported = import_context(
            payload, metadata, datetime.fromisoformat(_utc_iso(retrieved_at)), self.artifacts
        )
        manifest = canonical_json(imported.to_dict())
        if len(manifest) > _MAX_MANIFEST_BYTES:
            raise ValueError("context manifest size limit")
        ref = retain_verified(manifest, self.artifacts)
        self.catalog.add("source_manifest", ref, None)
        return _source_metadata(ref, imported)

    def select(
        self,
        sources: tuple[ContextSelectionSource, ...],
        config: ContextSelectionConfig,
        *,
        descriptive_observed: bool,
    ) -> dict[str, Any]:
        if type(descriptive_observed) is not bool or len(sources) > 32:
            raise ValueError("selection requires an explicit mode and at most32 source bindings")
        bindings = [
            {
                "manifest_ref": asdict(artifact_ref(asdict(source.manifest_ref))),
                "assumed_available_at": _utc_iso(source.assumed_available_at)
                if source.assumed_available_at is not None
                else None,
            }
            for source in sorted(sources, key=lambda source: source.manifest_ref.digest)
        ]
        publication = build_context_selection(
            canonical_json({"schema_version": "1", "sources": bindings}),
            config,
            self.artifacts,
            descriptive_observed=descriptive_observed,
        )
        report = read_json(self.artifacts.read(publication.report))
        assert isinstance(report, dict)
        metadata = _report_metadata("context_selection", publication.report, report)
        self.catalog.add("context_selection", publication.report, metadata["as_of"])
        return metadata
