"""Fixed catch-up requests and bounded admission of an explicit snapshot group."""

import json
import re
from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal
from typing import Any, Self
from uuid import UUID

from harns.analytics.catchup import CatchUpConfig
from harns.application.lifecycle import MAX_ARTIFACT_BYTES
from harns.application.research import CatchUpInput, ResearchRepository, prepare_catchup_inputs
from harns.application.snapshots import ArtifactStore, canonical_json
from harns.application.verification import (
    RetainedArtifacts,
    artifact_ref,
    read_json,
    require_fields,
    require_string,
    retain_verified,
)
from harns.domain.calendar import MarketCalendar
from harns.domain.reference import calendar_date, identifier

MAX_SNAPSHOTS = 8


def _day(value: object) -> date:
    text = require_string(value)
    result = date.fromisoformat(text)
    if result.isoformat() != text:
        raise ValueError("catch-up dates require YYYY-MM-DD")
    return result


@dataclass(frozen=True)
class CatchUpRequest:
    snapshot_ids: tuple[UUID, ...]
    config: CatchUpConfig
    descriptive: bool = False
    split: date | None = None

    def __post_init__(self) -> None:
        if (
            not isinstance(self.snapshot_ids, tuple)
            or not 2 <= len(self.snapshot_ids) <= MAX_SNAPSHOTS
        ):
            raise ValueError("catch-up requires 2 to 8 distinct snapshot IDs")
        for identity in self.snapshot_ids:
            identifier(identity)
        if len(set(self.snapshot_ids)) != len(self.snapshot_ids):
            raise ValueError("catch-up requires distinct snapshot IDs")
        if type(self.descriptive) is not bool:
            raise ValueError("explicit catch-up mode required")
        if not isinstance(self.config, CatchUpConfig) or (
            self.config.lookback != 20
            or self.config.horizons != (5, 10, 20)
            or str(self.config.sector_strength_min) != "0"
        ):
            raise ValueError(
                "fixed 20-session catch-up rules and 5/10/20-session horizons required"
            )
        threshold = self.config.lag_threshold
        exponent = threshold.as_tuple().exponent
        if not isinstance(exponent, int) or not 0 < threshold <= 1 or exponent < -28:
            raise ValueError(
                "catch-up lag threshold requires a fraction in (0, 1] with up to 28 places"
            )
        if self.split is not None:
            calendar_date(self.split)
            if not self.config.start < self.split <= self.config.as_of:
                raise ValueError("require start < split <= as_of")

    def to_dict(self) -> dict[str, Any]:
        return {
            "snapshot_ids": list(map(str, self.snapshot_ids)),
            "parameters": {
                "start": self.config.start.isoformat(),
                "as_of": self.config.as_of.isoformat(),
                "split": self.split.isoformat() if self.split is not None else None,
                "lag_threshold": format(self.config.lag_threshold, "f"),
                "reference": self.config.reference,
            },
            "descriptive": self.descriptive,
        }

    def report_parameters(self) -> dict[str, Any]:
        parameters = asdict(self.config)
        if self.split is not None:
            parameters["split"] = self.split
        encoded: dict[str, Any] = json.loads(canonical_json(parameters))
        return encoded

    @classmethod
    def from_dict(cls, value: object) -> Self:
        fields = require_fields(value, {"snapshot_ids", "parameters", "descriptive"})
        ids, mode = fields["snapshot_ids"], fields["descriptive"]
        if not isinstance(ids, list) or not 2 <= len(ids) <= MAX_SNAPSHOTS:
            raise ValueError("catch-up requires a list of 2 to 8 snapshot IDs")
        if type(mode) is not bool:
            raise ValueError("explicit catch-up mode required")
        params = require_fields(
            fields["parameters"], {"start", "as_of", "split", "lag_threshold", "reference"}
        )
        threshold = require_string(params["lag_threshold"])
        if re.fullmatch(r"[01](?:\.[0-9]{1,28})?", threshold) is None:
            raise ValueError("catch-up lag threshold requires a plain decimal fraction string")
        return cls(
            tuple(UUID(require_string(item)) for item in ids),
            CatchUpConfig(
                _day(params["start"]),
                _day(params["as_of"]),
                lag_threshold=Decimal(threshold),
                reference=require_string(params["reference"]),
            ),
            mode,
            _day(params["split"]) if params["split"] is not None else None,
        )


def prepare_catchup(
    request: CatchUpRequest,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    *,
    calendar: MarketCalendar,
) -> CatchUpInput:
    snapshots = tuple(research.get_snapshot(identity) for identity in request.snapshot_ids)
    retained = RetainedArtifacts(artifacts)
    for identity, snapshot in zip(request.snapshot_ids, snapshots, strict=True):
        if snapshot.snapshot_id != identity:
            raise ValueError("catch-up snapshot identity mismatch")
        if len(snapshot.details_json.encode()) > 65536:
            raise ValueError("catch-up source metadata size limit")
        details = read_json(snapshot.details_json.encode())
        if not isinstance(details, dict):
            raise ValueError("catch-up source metadata object required")
        if (
            not _day(details.get("start"))
            <= request.config.start
            <= request.config.as_of
            < _day(details.get("end_exclusive"))
        ):
            raise ValueError("catch-up dates must remain within overlapping retained source bounds")
        for ref in (snapshot.capture, snapshot.prices):
            if ref is not None:
                bounded = artifact_ref(asdict(ref))
                if bounded.size > MAX_ARTIFACT_BYTES:
                    raise ValueError("catch-up source artifact size limit")
                if retain_verified(artifacts.read(bounded), retained) != bounded:
                    raise ValueError("catch-up source artifact integrity mismatch")
    return prepare_catchup_inputs(
        snapshots,
        request.config,
        artifacts,
        calendar=calendar,
        descriptive=request.descriptive,
        require_equity_semantics=True,
    )
