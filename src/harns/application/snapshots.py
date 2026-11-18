"""Publish complete artifacts before committing immutable dataset metadata."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal
from hashlib import sha256
from typing import Protocol
from uuid import UUID, uuid4

from harns.application.acquisition import Acquisition


def canonical_json(value: object) -> bytes:
    def encode(item: object) -> str:
        if isinstance(item, (date, Decimal, UUID)):
            return str(item)
        raise TypeError("unsupported artifact value")

    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False, default=encode
    ).encode()


@dataclass(frozen=True)
class ArtifactRef:
    key: str
    digest: str
    size: int


class ArtifactStore(Protocol):
    def put(self, payload: bytes) -> ArtifactRef: ...

    def read(self, ref: ArtifactRef) -> bytes: ...


@dataclass(frozen=True)
class SnapshotManifest:
    snapshot_id: UUID
    attempt_id: UUID
    instrument_id: UUID
    symbol: str
    capture: ArtifactRef
    prices: ArtifactRef | None
    row_count: int
    details_json: str

    @property
    def point_in_time_eligible(self) -> bool:
        # Session-end availability and historical adjustments are not verified.
        return False

    def to_dict(self) -> dict[str, object]:
        return {
            **asdict(self),
            "snapshot_id": str(self.snapshot_id),
            "attempt_id": str(self.attempt_id),
            "instrument_id": str(self.instrument_id),
        }

    @classmethod
    def from_dict(cls, document: dict[str, object]) -> SnapshotManifest:
        # Persisted documents are validated by their owning publication use case.
        raw = json.loads(canonical_json(document))
        return cls(
            UUID(raw["snapshot_id"]),
            UUID(raw["attempt_id"]),
            UUID(raw["instrument_id"]),
            raw["symbol"],
            ArtifactRef(**raw["capture"]),
            ArtifactRef(**raw["prices"]) if raw["prices"] is not None else None,
            raw["row_count"],
            raw["details_json"],
        )

    @property
    def fingerprint(self) -> str:
        document = self.to_dict()
        document.pop("snapshot_id")
        return sha256(canonical_json(document)).hexdigest()


class SnapshotRepository(Protocol):
    def publish(self, manifest: SnapshotManifest) -> SnapshotManifest: ...

    def get_snapshot(self, snapshot_id: UUID) -> SnapshotManifest: ...


def publish_acquisition(
    attempt_id: UUID,
    result: Acquisition,
    artifacts: ArtifactStore,
    repository: SnapshotRepository,
) -> SnapshotManifest:
    from harns.storage.prices import encode_prices

    capture = result.capture or next(
        (attempt.capture for attempt in reversed(result.attempts) if attempt.capture is not None),
        None,
    )
    if capture is None:
        raise ValueError("no source capture to publish")
    source_ref = artifacts.put(capture.payload)
    prices_ref = artifacts.put(encode_prices(result.bars)) if result.bars else None
    # Verify through the port, including remote-compatible stores, before DB publication.
    artifacts.read(source_ref)
    if prices_ref is not None:
        artifacts.read(prices_ref)
    attempts = []
    for attempt in result.attempts:
        attempt_ref = (
            artifacts.put(attempt.capture.payload) if attempt.capture is not None else None
        )
        if attempt_ref is not None:
            artifacts.read(attempt_ref)
        attempts.append(
            {
                "provider": attempt.provider,
                "outcome": attempt.outcome,
                "capture": asdict(attempt_ref) if attempt_ref is not None else None,
                "diagnostics": [
                    asdict(item) | {"session_date": str(item.session_date)}
                    for item in attempt.diagnostics
                ],
            }
        )
    details = {
        "schema_version": "3",
        "dataset_type": "daily_prices",
        "venue": result.venue,
        "quote_asset": result.quote_asset,
        "derivation": json.loads(result.derivation_json)
        if result.derivation_json is not None
        else None,
        "calendar": json.loads(result.calendar_json) if result.calendar_json is not None else None,
        "provider": capture.provider,
        "source": capture.source,
        "adapter_version": capture.adapter_version,
        "library_version": capture.library_version,
        "normalization_version": result.normalization_version,
        "validation_version": result.validation_version,
        "start": capture.request.start.isoformat(),
        "end_exclusive": capture.request.end.isoformat(),
        "interval": capture.request.interval,
        "basis": capture.request.basis,
        "fetched_at": capture.fetched_at.isoformat(),
        "currency": capture.currency,
        "timezone": capture.timezone,
        "price_unit": capture.price_unit,
        "volume_unit": capture.volume_unit,
        "parameters": dict(capture.parameters),
        "provider_metadata": json.loads(capture.metadata_json),
        "point_in_time_eligible": False,
        "warnings": [
            asdict(diagnostic) | {"session_date": str(diagnostic.session_date)}
            for diagnostic in result.diagnostics
        ],
        "attempts": attempts,
    }
    manifest = SnapshotManifest(
        uuid4(),
        attempt_id,
        capture.request.instrument_id,
        capture.symbol,
        source_ref,
        prices_ref,
        len(result.bars),
        canonical_json(details).decode(),
    )
    return repository.publish(manifest)
