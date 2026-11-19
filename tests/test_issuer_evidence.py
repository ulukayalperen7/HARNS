"""Replay verifies source claims and rejects changed manifests without writes."""

import json
from pathlib import Path

import pytest

from harns.application.issuer_transcription import (
    IssuerTranscriptionImport,
    import_issuer_transcription,
    load_issuer_transcription,
)
from harns.application.snapshots import ArtifactRef, canonical_json
from harns.storage.artifacts import LocalArtifacts
from tests.test_issuer_transcription import SOURCE, transcription


def evidence(tmp_path: Path) -> tuple[LocalArtifacts, IssuerTranscriptionImport]:
    store = LocalArtifacts(tmp_path)
    imported = import_issuer_transcription(json.dumps(transcription()).encode(), (SOURCE,), store)
    return store, imported


def test_verification_reproduces_retained_report_without_artifact_writes(tmp_path: Path) -> None:
    store, imported = evidence(tmp_path)
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}

    class ReadOnly:
        def read(self, ref: ArtifactRef) -> bytes:
            return store.read(ref)

        def put(self, payload: bytes) -> ArtifactRef:
            raise AssertionError("verification must not write")

    loaded, report = load_issuer_transcription(canonical_json(imported.to_dict()), ReadOnly())
    assert loaded == imported
    assert report["result"]["metrics"][0]["value"] == "0.2"
    assert report["point_in_time_eligible"] is False
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before


@pytest.mark.parametrize(
    "case", ["value", "verified", "source", "counts", "boolean", "extra", "deep_transcription"]
)
def test_forged_manifest_or_report_cannot_enter_verified_evidence(
    tmp_path: Path, case: str
) -> None:
    store, imported = evidence(tmp_path)
    manifest = json.loads(canonical_json(imported.to_dict()))
    packet = json.loads(store.read(imported.publication.report))
    if case == "value":
        packet["result"]["metrics"][0]["value"] = "999"
    elif case == "verified":
        packet["point_in_time_eligible"] = True
    elif case == "source":
        packet["sources"] = []
    elif case == "extra":
        manifest["trusted"] = True
    elif case == "deep_transcription":
        from dataclasses import asdict

        manifest["transcription"] = asdict(store.put(b"[" * 10000 + b"]" * 10000))
    else:
        manifest["publication"]["source_count"] = 9 if case == "counts" else True
    if case in {"value", "verified", "source"}:
        from dataclasses import asdict

        manifest["publication"]["report"] = asdict(store.put(canonical_json(packet)))
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    with pytest.raises(ValueError):
        load_issuer_transcription(canonical_json(manifest), store)
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before


@pytest.mark.parametrize("case", ["source", "transcription", "report"])
def test_every_source_chain_artifact_is_required(tmp_path: Path, case: str) -> None:
    store, imported = evidence(tmp_path)
    packet = json.loads(store.read(imported.publication.report))
    key = {
        "source": packet["sources"][0]["artifact"]["key"],
        "transcription": imported.transcription.key,
        "report": imported.publication.report.key,
    }[case]
    (tmp_path / key).unlink()
    with pytest.raises(ValueError):
        load_issuer_transcription(canonical_json(imported.to_dict()), store)


@pytest.mark.parametrize(
    "payload", [b"[]", b"{}", b"null", b"{", b"{}\xff", b"[" * 10000 + b"]" * 10000]
)
def test_malformed_manifests_fail_without_type_leak(tmp_path: Path, payload: bytes) -> None:
    with pytest.raises(ValueError):
        load_issuer_transcription(payload, LocalArtifacts(tmp_path))
