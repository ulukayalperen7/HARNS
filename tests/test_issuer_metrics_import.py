"""Standalone source-claim publication without financial source fixtures."""

import json
from dataclasses import replace
from decimal import localcontext
from pathlib import Path

import pytest

from harns.application.issuer_metrics import publish_issuer_metrics
from harns.storage.artifacts import ArtifactError, LocalArtifacts
from tests.test_issuer_metrics import measures


def test_publication_pins_sources_and_claims_without_certifying_transcription(
    tmp_path: Path,
) -> None:
    store = LocalArtifacts(tmp_path)
    source = store.put(b"Authored document bytes, not an actual PDF")
    data = tuple(
        replace(
            m,
            source_ref=source.digest,
            definition_ref=f"{source.digest}#page={m.page}" if m.definition_ref else None,
        )
        for m in measures()
    )
    sources = {"https://example.invalid/report": source}
    data = tuple(
        replace(m, value=type(m.value)("1E+3"))
        if m.name == "revenue" and m.context.period_basis == "quarter"
        else m
        for m in data
    )
    result = publish_issuer_metrics(data, sources, store)
    assert result.computed_count == 3 and result.excluded_count == 0
    assert result.measure_count == 6 and result.reported_ratio_count == 1
    document = json.loads(store.read(result.report))
    assert document["status"] == "evidence_only" and document["point_in_time_eligible"] is False
    assert document["transcription_verified"] is False
    assert document["sources"][0]["artifact"]["digest"] == source.digest
    assert document["sources"][0]["url"] == "https://example.invalid/report"
    assert len(document["measures"]) == 6
    assert document["measures"][0]["value"] == "1E+3"
    assert len(document["result"]["reported_ratios"]) == 1
    assert publish_issuer_metrics(data, sources, store) == result
    with localcontext() as context:
        context.capitals = 0
        assert publish_issuer_metrics(data, sources, store) == result


@pytest.mark.parametrize("case", ["missing", "unused", "corrupt"])
def test_unpinned_or_corrupt_sources_cannot_publish(tmp_path: Path, case: str) -> None:
    store = LocalArtifacts(tmp_path)
    source = store.put(b"Authored source")
    data = tuple(
        replace(
            m,
            source_ref=source.digest,
            definition_ref=f"{source.digest}#page={m.page}" if m.definition_ref else None,
        )
        for m in measures()
    )
    sources = {"https://example.invalid/report": source}
    if case == "missing":
        sources.clear()
    elif case == "unused":
        sources["https://example.invalid/unrelated"] = store.put(b"Unrelated source")
    else:
        (tmp_path / source.key).write_bytes(b"Corrupt")
    with pytest.raises((ValueError, ArtifactError)):
        publish_issuer_metrics(data, sources, store)


def test_report_integrity_is_checked_on_read(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    source = store.put(b"Authored source")
    data = tuple(
        replace(
            m,
            source_ref=source.digest,
            definition_ref=f"{source.digest}#page={m.page}" if m.definition_ref else None,
        )
        for m in measures()
    )
    result = publish_issuer_metrics(data, {"https://example.invalid/report": source}, store)
    (tmp_path / result.report.key).write_bytes(b"{}")
    with pytest.raises(ArtifactError):
        store.read(result.report)
