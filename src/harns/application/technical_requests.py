"""Strict technical catalogue requests and bounded retained input admission."""

import json
from dataclasses import asdict, dataclass, replace
from typing import Any, Self
from uuid import UUID

from harns.analytics.technical_events import TechnicalEventConfig
from harns.application.price_research import PriceResearchInput, load_price_research
from harns.application.research import ResearchRepository
from harns.application.scenario_sources import parse_technical_parameters
from harns.application.snapshots import ArtifactStore, canonical_json
from harns.application.verification import (
    RetainedArtifacts,
    artifact_ref,
    require_fields,
    require_string,
)
from harns.domain.calendar import MarketCalendar
from harns.domain.reference import identifier


@dataclass(frozen=True)
class TechnicalRequest:
    snapshot_id: UUID
    config: TechnicalEventConfig
    descriptive: bool = False

    def __post_init__(self) -> None:
        identifier(self.snapshot_id)
        if not isinstance(self.config, TechnicalEventConfig):
            raise ValueError("technical config required")
        if type(self.descriptive) is not bool:
            raise ValueError("explicit technical mode required")

    def to_dict(self) -> dict[str, Any]:
        return {
            "snapshot_id": str(self.snapshot_id),
            "parameters": json.loads(canonical_json(asdict(self.config))),
            "descriptive": self.descriptive,
        }

    @classmethod
    def from_dict(cls, value: object) -> Self:
        fields = require_fields(value, {"snapshot_id", "parameters", "descriptive"})
        mode = fields["descriptive"]
        if type(mode) is not bool:
            raise ValueError("explicit technical mode required")
        return cls(
            UUID(require_string(fields["snapshot_id"])),
            parse_technical_parameters(fields["parameters"]),
            mode,
        )


def prepare_technical(
    request: TechnicalRequest,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    *,
    calendar: MarketCalendar,
) -> PriceResearchInput:
    snapshot = research.get_snapshot(request.snapshot_id)
    if snapshot.snapshot_id != request.snapshot_id:
        raise ValueError("technical snapshot identity mismatch")
    for ref in (snapshot.capture, snapshot.prices):
        if ref is None:
            continue
        bounded = artifact_ref(asdict(ref))
        if bounded.size > 16 * 1024 * 1024:
            raise ValueError("technical artifact size limit")
        if RetainedArtifacts(artifacts).put(artifacts.read(bounded)) != bounded:
            raise ValueError("technical artifact integrity mismatch")
    if len(snapshot.details_json.encode()) > 65536:
        raise ValueError("technical details size limit")
    inputs = load_price_research(
        request.snapshot_id,
        request.config.start,
        request.config.as_of,
        artifacts,
        research,
        calendar=calendar,
        descriptive=request.descriptive,
    )
    volume_unit = json.loads(inputs.snapshot.details_json).get("volume_unit")
    if volume_unit not in {"shares", "provider-index-activity"} or any(
        bar.volume_unit != volume_unit for bar in inputs.bars
    ):
        inputs = replace(inputs, blocked=(*inputs.blocked, "incompatible_volume_semantics"))
    return inputs
