"""Bounded controlled requests and retained source admission for FX/stock studies."""

import re
from dataclasses import asdict, dataclass
from datetime import date, datetime, time
from hashlib import sha256
from typing import Any, Self
from uuid import UUID

from harns.application.context_selection import load_context_selection
from harns.application.fx_stock_research import (
    FX_STOCK_CLOCK_MODE_MESSAGE,
    FxStockResearchConfig,
    FxStockResearchInput,
    prepare_fx_stock_relationship,
)
from harns.application.lifecycle import MAX_ARTIFACT_BYTES
from harns.application.macro_bundle import load_macro_bundle
from harns.application.research import ResearchRepository
from harns.application.snapshots import ArtifactRef, ArtifactStore, SnapshotManifest
from harns.application.study_errors import StudyModeMismatchError
from harns.application.verification import (
    artifact_ref,
    read_json,
    require_fields,
    require_string,
    retain_verified,
)
from harns.domain.calendar import MarketCalendar
from harns.domain.reference import identifier


def _bounded_ref(ref: ArtifactRef) -> ArtifactRef:
    if not isinstance(ref, ArtifactRef):
        raise ValueError("FX stock artifact reference required")
    bounded = artifact_ref(asdict(ref))
    if bounded.size > MAX_ARTIFACT_BYTES:
        raise ValueError("FX stock artifact size limit")
    return bounded


def _instant(value: object) -> datetime:
    value = require_string(value)
    if (
        re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}"
            r"(?::[0-9]{2}(?:\.[0-9]{1,6})?)?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])",
            value,
        )
        is None
    ):
        raise ValueError("FX stock cutoff requires ISO date, time and UTC offset")
    return datetime.fromisoformat(value)


def _clock(value: object) -> time | None:
    if value is None:
        return None
    value = require_string(value)
    if re.fullmatch(r"[0-9]{2}:[0-9]{2}(?::[0-9]{2}(?:\.[0-9]{1,6})?)?", value) is None:
        raise ValueError("FX stock close clocks require ISO local times")
    return time.fromisoformat(value)


class BoundedFxStockArtifacts:
    def __init__(self, artifacts: ArtifactStore) -> None:
        self.artifacts = artifacts

    def read(self, ref: ArtifactRef) -> bytes:
        ref = _bounded_ref(ref)
        payload = self.artifacts.read(ref)
        if len(payload) != ref.size or sha256(payload).hexdigest() != ref.digest:
            raise ValueError("FX stock artifact integrity mismatch")
        return payload

    def put(self, payload: bytes) -> ArtifactRef:
        if len(payload) > MAX_ARTIFACT_BYTES:
            raise ValueError("FX stock artifact size limit")
        return retain_verified(payload, self.artifacts)


@dataclass(frozen=True)
class FxStockRequest:
    snapshot_id: UUID
    macro_context: ArtifactRef
    macro_bundle: ArtifactRef | None
    context_selection: ArtifactRef | None
    config: FxStockResearchConfig
    descriptive: bool

    def __post_init__(self) -> None:
        identifier(self.snapshot_id)
        _bounded_ref(self.macro_context)
        for ref in (self.macro_bundle, self.context_selection):
            if ref is not None:
                _bounded_ref(ref)
        if not isinstance(self.config, FxStockResearchConfig) or type(self.descriptive) is not bool:
            raise ValueError("typed FX stock parameters and explicit mode required")
        full_close, half_close = (
            self.config.assumed_full_close_time,
            self.config.assumed_half_close_time,
        )
        clocks = full_close, half_close
        if any((clock is not None) != self.descriptive for clock in clocks):
            raise StudyModeMismatchError(FX_STOCK_CLOCK_MODE_MESSAGE)
        if half_close is not None and full_close is not None and half_close >= full_close:
            raise ValueError("half-day close must precede full-day close")

    def to_dict(self) -> dict[str, Any]:
        parameters = asdict(self.config)
        for key, value in parameters.items():
            if isinstance(value, (date, time)):
                parameters[key] = value.isoformat()
        return {
            "snapshot_id": str(self.snapshot_id),
            "macro_context": asdict(self.macro_context),
            "macro_bundle": asdict(self.macro_bundle) if self.macro_bundle is not None else None,
            "context_selection": asdict(self.context_selection)
            if self.context_selection is not None
            else None,
            "parameters": parameters,
            "descriptive": self.descriptive,
        }

    @classmethod
    def from_dict(cls, value: object) -> Self:
        fields = require_fields(
            value,
            {
                "snapshot_id",
                "macro_context",
                "macro_bundle",
                "context_selection",
                "parameters",
                "descriptive",
            },
        )
        params = require_fields(
            fields["parameters"],
            {
                "start",
                "as_of",
                "currency",
                "minimum_pairs",
                "assumed_full_close_time",
                "assumed_half_close_time",
            },
        )
        mode, minimum_pairs = fields["descriptive"], params["minimum_pairs"]
        if type(mode) is not bool or type(minimum_pairs) is not int:
            raise ValueError("FX stock mode requires a boolean and minimum_pairs an integer")
        start = require_string(params["start"])
        if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", start) is None:
            raise ValueError("FX stock start requires an ISO date")
        return cls(
            UUID(require_string(fields["snapshot_id"])),
            artifact_ref(fields["macro_context"]),
            artifact_ref(fields["macro_bundle"]) if fields["macro_bundle"] is not None else None,
            artifact_ref(fields["context_selection"])
            if fields["context_selection"] is not None
            else None,
            FxStockResearchConfig(
                date.fromisoformat(start),
                _instant(params["as_of"]),
                require_string(params["currency"]),
                minimum_pairs,
                _clock(params["assumed_full_close_time"]),
                _clock(params["assumed_half_close_time"]),
            ),
            mode,
        )


@dataclass(frozen=True)
class FxStockAnalysisInput:
    request: FxStockRequest
    prepared: FxStockResearchInput
    attachments: dict[str, Any]

    @property
    def snapshot(self) -> SnapshotManifest:
        return self.prepared.prices.snapshot

    @property
    def calendar_ref(self) -> ArtifactRef:
        return self.prepared.prices.calendar_ref


def prepare_fx_stock_analysis(
    request: FxStockRequest,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    *,
    calendar: MarketCalendar,
) -> FxStockAnalysisInput:
    bounded = BoundedFxStockArtifacts(artifacts)
    snapshot = research.get_snapshot(request.snapshot_id)
    if snapshot.snapshot_id != request.snapshot_id:
        raise ValueError("FX stock snapshot identity mismatch")
    if snapshot.prices is None:
        raise ValueError("rejected price snapshot cannot originate an FX stock study")
    details_bytes = snapshot.details_json.encode()
    if len(details_bytes) > 65536:
        raise ValueError("FX stock snapshot metadata size limit")
    details = read_json(details_bytes)
    if (
        not isinstance(details, dict)
        or details.get("currency") != "TRY"
        or details.get("price_unit") != "quote-per-share"
    ):
        raise ValueError("FX stock analysis requires a TRY per-share stock snapshot")
    bounded.read(snapshot.capture)
    prepared = prepare_fx_stock_relationship(
        request.snapshot_id,
        request.macro_context,
        request.config,
        bounded,
        research,
        calendar=calendar,
        descriptive=request.descriptive,
    )
    if prepared.prices.snapshot != snapshot:
        raise ValueError("FX stock snapshot changed during preparation")
    bundle, selection = None, None
    if request.macro_bundle is not None:
        report = load_macro_bundle(request.macro_bundle, bounded)
        if report["source_contexts"]["fx"] != asdict(request.macro_context):
            raise ValueError("macro bundle must reference the selected FX context")
        if (
            report["mode"] != prepared.macro["mode"]
            or _instant(report["parameters"]["as_of"]) != request.config.as_of
        ):
            raise ValueError("macro bundle mode and cutoff must match the FX stock request")
        bundle = {"report": asdict(request.macro_bundle), "result": report}
    if request.context_selection is not None:
        report = load_context_selection(request.context_selection, bounded)
        expected = "descriptive_observed" if request.descriptive else "strict"
        if report["mode"] != expected:
            raise StudyModeMismatchError(
                "The selected observed context uses strict mode. "
                "Select a descriptive observed context or switch to strict mode."
                if request.descriptive
                else "The selected observed context uses descriptive mode. "
                "Select a strict observed context or allow descriptive analysis."
            )
        if _instant(report["parameters"]["as_of"]) != request.config.as_of:
            raise ValueError("context selection cutoff must match the FX stock request")
        selection = {
            "report": asdict(request.context_selection),
            "approval_status": "unverified",
            "result": report,
        }
    return FxStockAnalysisInput(
        request, prepared, {"macro_bundle": bundle, "context_selection": selection}
    )
