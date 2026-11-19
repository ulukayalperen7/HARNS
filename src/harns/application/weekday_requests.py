"""Serialized weekday requests and verified snapshot preparation without calculation."""

from dataclasses import asdict, dataclass
from datetime import date
from typing import Any, Self
from uuid import UUID

from harns.analytics.weekday import WeekdayConfig
from harns.application.price_research import PriceResearchInput, load_price_research
from harns.application.research import ResearchRepository
from harns.application.snapshots import ArtifactRef, ArtifactStore
from harns.application.verification import (
    RetainedArtifacts,
    artifact_ref,
    require_decimal,
    require_fields,
    require_string,
)
from harns.domain.calendar import MarketCalendar
from harns.domain.reference import identifier

_MAX_SOURCE_BYTES = 16 * 1024 * 1024
_MAX_DETAILS_BYTES = 65536


@dataclass(frozen=True)
class WeekdayRequest:
    snapshot_id: UUID
    config: WeekdayConfig
    descriptive: bool = False

    def __post_init__(self) -> None:
        identifier(self.snapshot_id)
        if not isinstance(self.config, WeekdayConfig):
            raise ValueError("weekday config required")
        if type(self.descriptive) is not bool:
            raise ValueError("explicit weekday mode required")

    def to_dict(self) -> dict[str, Any]:
        return {
            "snapshot_id": str(self.snapshot_id),
            "parameters": {
                "start": self.config.start.isoformat(),
                "split": self.config.split.isoformat(),
                "as_of": self.config.as_of.isoformat(),
                "per_side_cost_bps": str(self.config.per_side_cost_bps),
            },
            "descriptive": self.descriptive,
        }

    @classmethod
    def from_dict(cls, value: object) -> Self:
        document = require_fields(value, {"snapshot_id", "parameters", "descriptive"})
        mode = document["descriptive"]
        if type(mode) is not bool:
            raise ValueError("explicit weekday mode required")
        params = require_fields(
            document["parameters"], {"start", "split", "as_of", "per_side_cost_bps"}
        )
        start = date.fromisoformat(require_string(params["start"]))
        split = date.fromisoformat(require_string(params["split"]))
        as_of = date.fromisoformat(require_string(params["as_of"]))
        cost = require_decimal(params["per_side_cost_bps"])
        snapshot_id = UUID(require_string(document["snapshot_id"]))
        identifier(snapshot_id)
        config = WeekdayConfig(start, split, as_of, cost)
        return cls(snapshot_id, config, mode)


def _verify_ref(ref: ArtifactRef, artifacts: ArtifactStore) -> None:
    """Bound, read and content-address an artifact reference before it is trusted."""
    bounded = artifact_ref(asdict(ref))
    if bounded.size > _MAX_SOURCE_BYTES:
        raise ValueError("weekday artifact size limit")
    payload = artifacts.read(bounded)
    if RetainedArtifacts(artifacts).put(payload) != bounded:
        raise ValueError("weekday artifact integrity mismatch")


def prepare_weekday(
    request: WeekdayRequest,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    *,
    calendar: MarketCalendar,
) -> PriceResearchInput:
    snapshot = research.get_snapshot(request.snapshot_id)
    if snapshot.snapshot_id != request.snapshot_id:
        raise ValueError("weekday snapshot identity mismatch")
    _verify_ref(snapshot.capture, artifacts)
    if snapshot.prices is not None:
        _verify_ref(snapshot.prices, artifacts)
    if len(snapshot.details_json.encode()) > _MAX_DETAILS_BYTES:
        raise ValueError("weekday details size limit")
    return load_price_research(
        request.snapshot_id,
        request.config.start,
        request.config.as_of,
        artifacts,
        research,
        calendar=calendar,
        descriptive=request.descriptive,
    )
