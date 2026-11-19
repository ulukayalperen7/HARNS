"""Reproduce retained context claims without certifying their truth or approval."""

import json
from dataclasses import asdict
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from harns.application.context import import_context, load_context
from harns.application.snapshots import ArtifactRef, canonical_json
from harns.domain.context import ContextSource
from harns.storage.artifacts import LocalArtifacts


@pytest.mark.parametrize("kind", ["news", "speech"])
def test_exact_context_reproduction_is_read_only(tmp_path: Path, kind: str) -> None:
    store = LocalArtifacts(tmp_path)
    source = ContextSource(
        "https://example.org/source",
        kind,
        "Authored",
        datetime(2026, 1, 1, tzinfo=UTC),
        media_duration_seconds=Decimal(1) if kind == "speech" else None,
    )
    payload = (
        b"An unverified claim."
        if kind == "news"
        else b"WEBVTT\n\n00:00.000 --> 00:02.000\nAn unverified claim."
    )
    original = import_context(payload, source, datetime(2026, 1, 2, tzinfo=UTC), store)

    class ReadOnly:
        def read(self, ref: ArtifactRef) -> bytes:
            return store.read(ref)

        def put(self, payload: bytes) -> ArtifactRef:
            raise AssertionError("source writes forbidden")

    result = load_context(canonical_json(original.to_dict()), ReadOnly())
    assert result == original
    assert result.source.approval_status == "unverified" and result.source.known_at is None
    assert not result.source.point_in_time_eligible


@pytest.mark.parametrize(
    "case",
    [
        "approval",
        "eligibility",
        "count_bool",
        "source_title",
        "cue_text",
        "cue_time",
        "source_report",
    ],
)
def test_forged_context_manifest_or_report_is_rejected(tmp_path: Path, case: str) -> None:
    store = LocalArtifacts(tmp_path)
    result = import_context(
        b"WEBVTT\n\n00:00.000 --> 00:01.000\nAuthored",
        ContextSource("https://example.org/source", "speech", "Authored"),
        datetime(2026, 1, 2, tzinfo=UTC),
        store,
    )
    document = result.to_dict()
    if case == "approval":
        document["approval_status"] = "instructor_approved"
    elif case == "eligibility":
        document["point_in_time_eligible"] = True
    elif case == "count_bool":
        document["item_count"] = True
    elif case == "source_title":
        source = document["source"]
        assert isinstance(source, dict)
        source["title"] = "Forged"
    else:
        report = json.loads(store.read(result.report))
        if case == "cue_text":
            report["items"][0]["text"] = "Fabricated"
        elif case == "cue_time":
            report["items"][0]["end_seconds"] = "999"
        else:
            report["source"]["approval_status"] = "instructor_approved"
        document["report"] = asdict(store.put(canonical_json(report)))
    with pytest.raises(ValueError):
        load_context(canonical_json(document), store)


@pytest.mark.parametrize(
    "field,limit", [("capture", 2 * 1024 * 1024), ("report", 16 * 1024 * 1024)]
)
def test_context_source_size_limit_precedes_read(tmp_path: Path, field: str, limit: int) -> None:
    store = LocalArtifacts(tmp_path)
    original = import_context(
        b"Authored",
        ContextSource("https://example.org/source", "news", "Authored"),
        datetime(2026, 1, 2, tzinfo=UTC),
        store,
    )
    document = original.to_dict()
    ref = original.capture if field == "capture" else original.report
    bad = ArtifactRef(ref.key, ref.digest, limit + 1)
    document[field] = asdict(bad)

    class Guard:
        def read(self, requested: ArtifactRef) -> bytes:
            if requested == bad:
                raise AssertionError("oversized read")
            return store.read(requested)

        def put(self, payload: bytes) -> ArtifactRef:
            raise AssertionError("source writes forbidden")

    with pytest.raises(ValueError, match="size"):
        load_context(canonical_json(document), Guard())
