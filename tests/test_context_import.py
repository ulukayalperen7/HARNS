"""Local capture source chain tests."""

import json
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest

from harns.application.context import import_context
from harns.application.snapshots import ArtifactRef
from harns.domain.context import ContextSource
from harns.storage.artifacts import ArtifactError, LocalArtifacts


def test_exact_capture_chain_and_determinism(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    payload = b"\xef\xbb\xbfSynthetic says 42.\r\n"
    source = ContextSource(
        "https://example.org/article", "news", "Synthetic", datetime(2026, 1, 1, tzinfo=UTC)
    )
    stamp = datetime(2026, 1, 2, 3, tzinfo=timezone(timedelta(hours=3)))
    first = import_context(payload, source, stamp, store)
    assert first == import_context(payload, source, stamp.astimezone(UTC), store)
    assert store.read(first.capture) == payload
    report = json.loads(store.read(first.report))
    assert report["capture"]["digest"] == first.capture.digest
    assert report["items"][0]["raw_capture_ref"] == first.capture.digest
    assert report["items"][0]["source"]["source_url"] == source.source_url
    assert report["retrieved_at"] == "2026-01-02T00:00:00+00:00"
    assert report["known_at"] is None
    assert not report["point_in_time_eligible"]
    assert report["approval_status"] == "unverified"
    assert "source_revision_unverified" in report["warnings"]
    assert str(tmp_path) not in store.read(first.report).decode()


@pytest.mark.parametrize("case", ["future", "naive", "oversize", "invalid"])
def test_invalid_import_does_not_write(tmp_path: Path, case: str) -> None:
    stamp = datetime(2026, 1, 1, tzinfo=UTC)
    source = ContextSource(
        "https://example.org/article",
        "news",
        "Synthetic",
        stamp + timedelta(days=1) if case == "future" else None,
    )
    payload = (
        b"x" * (2 * 1024 * 1024 + 1)
        if case == "oversize"
        else b"<html>bad</html>"
        if case == "invalid"
        else b"Synthetic"
    )
    with pytest.raises(ValueError):
        import_context(
            payload,
            source,
            stamp.replace(tzinfo=None) if case == "naive" else stamp,
            LocalArtifacts(tmp_path),
        )
    assert list(tmp_path.iterdir()) == []


def test_speech_capture_integrity(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    result = import_context(
        b"WEBVTT\n\n00:00.000 --> 00:01.000\nSynthetic",
        ContextSource("https://example.org/video", "speech", "Synthetic"),
        datetime(2026, 1, 1, tzinfo=UTC),
        store,
    )
    assert result.items[0].ordinal == 1
    (tmp_path / result.capture.key).write_bytes(b"tampered")
    with pytest.raises(ArtifactError):
        store.read(result.capture)


def test_import_refuses_inconsistent_artifact_store() -> None:
    class InconsistentStore:
        writes = 0

        def put(self, payload: bytes) -> ArtifactRef:
            self.writes += 1
            return ArtifactRef("a" * 64, "a" * 64, len(payload))

        def read(self, ref: ArtifactRef) -> bytes:
            return b"different bytes"

    store = InconsistentStore()
    with pytest.raises(ValueError, match="integrity"):
        import_context(
            b"Synthetic",
            ContextSource("https://example.org/a", "news", "Title"),
            datetime(2026, 1, 1, tzinfo=UTC),
            store,
        )
    assert store.writes == 1


def test_speech_alignment_discrepancy_is_retained_without_truncating_cues(tmp_path: Path) -> None:
    from decimal import Decimal

    store = LocalArtifacts(tmp_path)
    source = ContextSource(
        "https://example.org/video",
        "speech",
        "Authored",
        media_duration_seconds=Decimal("2"),
    )
    result = import_context(
        b"WEBVTT\n\n00:01.000 --> 00:03.500\nAuthored claim",
        source,
        datetime(2026, 1, 1, tzinfo=UTC),
        store,
    )
    report = json.loads(store.read(result.report))
    assert result.items[0].end_seconds == Decimal("3.500")
    assert report["media_alignment"]["verified"] is False
    assert report["media_alignment"]["exceeding_cue_ordinals"] == [1]
    assert "cue_times_exceed_declared_media_duration" in report["warnings"]
