"""Strict source binding for authored, local issuer transcriptions."""

import json
from copy import deepcopy
from dataclasses import asdict, replace
from decimal import localcontext
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from harns.application.issuer_transcription import import_issuer_transcription
from harns.application.snapshots import ArtifactRef, canonical_json
from harns.storage.artifacts import LocalArtifacts
from tests.test_issuer_metrics import measures

SOURCE = b"Authored issuer document, not financial source data"


def transcription() -> dict[str, Any]:
    digest = sha256(SOURCE).hexdigest()
    result: dict[str, Any] = json.loads(
        canonical_json(
            {
                "schema_version": "1",
                "sources": [{"url": "https://example.invalid/report", "digest": digest}],
                "measures": [
                    asdict(
                        replace(
                            m,
                            source_ref=digest,
                            definition_ref=digest + "#page=2" if m.definition_ref else None,
                        )
                    )
                    for m in measures()
                ],
            }
        )
    )
    return result


def test_import_retains_exact_transcription_and_source_and_independent_ratios(
    tmp_path: Path,
) -> None:
    payload = json.dumps(transcription(), indent=2).encode()
    store = LocalArtifacts(tmp_path)
    imported = import_issuer_transcription(payload, (SOURCE,), store)
    assert store.read(imported.transcription) == payload
    result = imported.publication
    assert (result.measure_count, result.computed_count, result.excluded_count) == (6, 3, 0)
    document = json.loads(store.read(result.report))
    values = {m["name"]: m["value"] for m in document["result"]["metrics"]}
    assert values == {"issuer_ebitda_margin": "0.2", "net_debt_to_ebitda": "0.5"}
    assert document["result"]["reported_ratios"][0]["value"] == "0.7"
    assert document["point_in_time_eligible"] is False
    assert store.read(ArtifactRef(**document["sources"][0]["artifact"])) == SOURCE
    assert imported.to_dict()["status"] == "evidence_only"
    assert imported.to_dict()["schema_version"] == "1"
    with localcontext() as context:
        context.capitals = 0
        assert import_issuer_transcription(payload, (SOURCE,), store) == imported


def test_multiple_sources_are_bound_by_content_independent_of_selection_order(
    tmp_path: Path,
) -> None:
    document = transcription()
    other = b"Another authored source document"
    digest = sha256(other).hexdigest()
    document["sources"].append({"url": "https://example.invalid/other", "digest": digest})
    copied = deepcopy(document["measures"])
    for item in copied:
        item["source_ref"] = digest
        if item["definition_ref"]:
            item["definition_ref"] = digest + "#page=2"
    document["measures"].extend(copied)
    payload = json.dumps(document).encode()
    store = LocalArtifacts(tmp_path)
    first = import_issuer_transcription(payload, (SOURCE, other), store)
    assert first == import_issuer_transcription(payload, (other, SOURCE), store)
    assert first.publication.source_count == 2
    assert first.publication.computed_count == 6


@pytest.mark.parametrize("sources", [(), (b"Wrong source",), (SOURCE, SOURCE), (SOURCE, b"Extra")])
def test_selected_source_bytes_must_match_exact_distinct_declared_sources(
    tmp_path: Path,
    sources: tuple[bytes, ...],
) -> None:
    with pytest.raises(ValueError):
        import_issuer_transcription(
            json.dumps(transcription()).encode(), sources, LocalArtifacts(tmp_path)
        )
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    "case",
    [
        "version",
        "extra",
        "missing",
        "sources_shape",
        "duplicate_source",
        "source_key",
        "empty_measures",
        "measure_key",
        "context_key",
        "context_shape",
        "number",
        "nan",
        "null_number",
        "bool_page",
        "float_page",
        "definition_type",
        "bad_date",
        "currency_type",
        "unknown_source",
        "credentials",
        "url_whitespace",
        "url_port",
        "decimal_underscore",
        "decimal_space",
        "decimal_unicode",
    ],
)
def test_invalid_transcriptions_cannot_publish(tmp_path: Path, case: str) -> None:
    doc = transcription()
    source = doc["sources"][0]
    measure = doc["measures"][0]
    if case == "version":
        doc["schema_version"] = 1
    elif case == "extra":
        doc["verified"] = True
    elif case == "missing":
        del doc["schema_version"]
    elif case == "sources_shape":
        doc["sources"] = {}
    elif case == "duplicate_source":
        doc["sources"] = [source, source]
    elif case == "source_key":
        source["path"] = "/private/source"
    elif case == "empty_measures":
        doc["measures"] = []
    elif case == "measure_key":
        measure["verified"] = True
    elif case == "context_key":
        measure["context"]["inferred"] = True
    elif case == "context_shape":
        measure["context"] = []
    elif case == "number":
        measure["value"] = 100
    elif case == "nan":
        measure["value"] = "NaN"
    elif case == "null_number":
        measure["value"] = None
    elif case == "bool_page":
        measure["page"] = True
    elif case == "float_page":
        measure["page"] = 2.0
    elif case == "definition_type":
        measure["definition_ref"] = 1
    elif case == "bad_date":
        measure["context"]["period_end"] = "2026-02-30"
    elif case == "currency_type":
        measure["context"]["currency"] = 1
    elif case == "unknown_source":
        measure["source_ref"] = "b" * 64
    elif case == "url_whitespace":
        source["url"] = " https://example.invalid/report"
    elif case == "url_port":
        source["url"] = "https://example.invalid:bad/report"
    elif case == "decimal_underscore":
        measure["value"] = "1_.__2"
    elif case == "decimal_space":
        measure["value"] = " 1 "
    elif case == "decimal_unicode":
        measure["value"] = "١٢"
    else:
        source["url"] = "https://private:secret@example.invalid/report"
    with pytest.raises(ValueError):
        import_issuer_transcription(json.dumps(doc).encode(), (SOURCE,), LocalArtifacts(tmp_path))
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    "payload",
    [
        b"{",
        b"\xff",
        b"[]",
        b"null",
        b'{"schema_version":"1","schema_version":"1"}',
        b'{"schema_version":"1","sources":NaN,"measures":[]}',
    ],
)
def test_malformed_and_duplicate_json_is_rejected(tmp_path: Path, payload: bytes) -> None:
    with pytest.raises(ValueError):
        import_issuer_transcription(payload, (SOURCE,), LocalArtifacts(tmp_path))
