"""Publication must preserve bytes and refuse incomplete or conflicting inputs."""

from dataclasses import replace
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from harns.application.acquisition import acquire
from harns.application.snapshots import SnapshotManifest, publish_acquisition
from harns.storage.artifacts import ArtifactError, LocalArtifacts
from harns.storage.prices import decode_prices, encode_prices
from tests.test_acquisition import Simulator, setup


class MemorySnapshots:
    def __init__(self) -> None:
        self.records: dict[UUID, SnapshotManifest] = {}

    def publish(self, manifest: SnapshotManifest) -> SnapshotManifest:
        for existing in self.records.values():
            if existing.attempt_id == manifest.attempt_id:
                if existing.fingerprint != manifest.fingerprint:
                    raise ValueError("publication conflict")
                return existing
        self.records[manifest.snapshot_id] = manifest
        return manifest

    def get_snapshot(self, snapshot_id: UUID) -> SnapshotManifest:
        return self.records[snapshot_id]


def test_artifacts_are_idempotent_and_detect_corruption(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    ref = store.put(b"verified payload")
    assert store.put(b"verified payload") == ref
    assert store.read(ref) == b"verified payload"
    (tmp_path / ref.key).write_bytes(b"corrupt")
    with pytest.raises(ArtifactError):
        store.read(ref)
    with pytest.raises(ArtifactError):
        store.put(b"verified payload")


def test_missing_and_escaping_artifacts_fail(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    ref = store.put(b"payload")
    (tmp_path / ref.key).unlink()
    with pytest.raises(ArtifactError):
        store.read(ref)
    with pytest.raises(ArtifactError):
        store.read(replace(ref, key="../outside"))


def test_parquet_roundtrip_keeps_decimal_units_and_unknown_visibility() -> None:
    registry, request = setup()
    bars = acquire(registry, request, (Simulator(),)).bars
    payload = encode_prices(bars)
    assert payload[:4] == b"PAR1"
    assert decode_prices(payload) == bars
    assert decode_prices(payload)[0].known_at is None


def test_publication_is_replayable_and_same_attempt_is_idempotent(tmp_path: Path) -> None:
    registry, request = setup()
    result = acquire(registry, request, (Simulator(),))
    store, repository, attempt = LocalArtifacts(tmp_path), MemorySnapshots(), uuid4()
    first = publish_acquisition(attempt, result, store, repository)
    second = publish_acquisition(attempt, result, store, repository)
    assert first == second
    assert first.row_count == 1
    assert first.prices is not None
    assert decode_prices(store.read(first.prices)) == result.bars
    assert result.capture is not None
    assert store.read(first.capture) == result.capture.payload
    assert not first.point_in_time_eligible
    assert len(repository.records) == 1
    refetch = publish_acquisition(uuid4(), result, store, repository)
    assert refetch.snapshot_id != first.snapshot_id


def test_failed_artifact_upload_never_publishes_metadata(tmp_path: Path) -> None:
    registry, request = setup()
    repository = MemorySnapshots()

    class Interrupted(LocalArtifacts):
        def put(self, payload: bytes):  # type: ignore[no-untyped-def]
            if payload.startswith(b"PAR1"):
                raise OSError("interrupted upload")
            return super().put(payload)

    with pytest.raises(OSError):
        publish_acquisition(
            uuid4(), acquire(registry, request, (Simulator(),)), Interrupted(tmp_path), repository
        )
    assert repository.records == {}


def test_rejected_capture_and_dated_diagnostics_survive_publication(tmp_path: Path) -> None:
    registry, request = setup()

    class Missing(Simulator):
        def fetch(self, symbol: str, request, timeout: float):  # type: ignore[no-untyped-def]
            capture = super().fetch(symbol, request, timeout)
            return replace(capture, payload=capture.payload.replace(b'"Open": 10', b'"Open": null'))

    result = acquire(registry, request, (Missing(),))
    store = LocalArtifacts(tmp_path)
    manifest = publish_acquisition(uuid4(), result, store, MemorySnapshots())
    assert manifest.prices is None
    assert manifest.row_count == 0
    assert "2026-11-02" in manifest.details_json
    assert "missing_ohlc" in manifest.details_json
    assert b'"Open": null' in store.read(manifest.capture)


def test_transport_failure_without_capture_cannot_publish(tmp_path: Path) -> None:
    registry, request = setup()
    with pytest.raises(ValueError, match="capture"):
        publish_acquisition(
            uuid4(),
            acquire(registry, request, (Simulator(failure=True),), backoff=0),
            LocalArtifacts(tmp_path),
            MemorySnapshots(),
        )


def test_fallback_preserves_each_attempt_capture(tmp_path: Path) -> None:
    import json

    registry, request = setup()

    class Missing(Simulator):
        def fetch(self, symbol: str, request, timeout: float):  # type: ignore[no-untyped-def]
            capture = super().fetch(symbol, request, timeout)
            return replace(capture, payload=capture.payload.replace(b'"Open": 10', b'"Open": null'))

    result = acquire(registry, request, (Missing(), Simulator("backup")))
    store = LocalArtifacts(tmp_path)
    manifest = publish_acquisition(uuid4(), result, store, MemorySnapshots())
    attempts = json.loads(manifest.details_json)["attempts"]
    from harns.application.snapshots import ArtifactRef

    assert b'"Open": null' in store.read(ArtifactRef(**attempts[0]["capture"]))
    assert b'"Open": 10' in store.read(ArtifactRef(**attempts[1]["capture"]))


def test_published_snapshot_pins_calendar_without_granting_historical_visibility(
    tmp_path: Path,
) -> None:
    import json

    from harns.data.bist_calendar import bist_calendar

    registry, request = setup()
    result = acquire(registry, request, (Simulator(),), calendar=bist_calendar())
    manifest = publish_acquisition(uuid4(), result, LocalArtifacts(tmp_path), MemorySnapshots())
    details = json.loads(manifest.details_json)
    assert details["venue"] == "XIST"
    assert details["calendar"]["digest"] == bist_calendar().digest
    assert details["calendar"]["document"] == bist_calendar().to_dict()
    assert not manifest.point_in_time_eligible
    assert result.bars[0].timestamp is None
    assert result.bars[0].known_at is None
