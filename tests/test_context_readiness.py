"""Source coverage diagnostics cannot approve sources or leak excluded claims."""

import json
from dataclasses import asdict
from pathlib import Path

import pytest

from harns.application.context_readiness import inspect_context_readiness
from harns.application.context_selection import build_context_selection
from harns.application.snapshots import ArtifactRef, canonical_json
from harns.interfaces.cli import main
from harns.storage.artifacts import LocalArtifacts
from tests.test_context_selection import config, source_index


@pytest.mark.parametrize("observed", [False, True])
@pytest.mark.parametrize("availability", [None, "2026-01-03T00:00:00+00:00"])
def test_readiness_distinguishes_selection_from_strict_admission_without_writes(
    tmp_path: Path, observed: bool, availability: str | None
) -> None:
    store = LocalArtifacts(tmp_path)
    selected = build_context_selection(
        source_index(store, availability=availability),
        config(),
        store,
        descriptive_observed=observed,
    )

    class ReadOnly:
        def read(self, ref: ArtifactRef) -> bytes:
            return store.read(ref)

        def put(self, payload: bytes) -> ArtifactRef:
            raise AssertionError("readiness must not publish")

    result = inspect_context_readiness(selected.report, ReadOnly())
    assert result["selected_count"] == int(observed and availability is not None)
    assert result["unknown_availability_source_count"] == int(availability is None)
    assert result["analytical_state"] == "ANALYSIS_UNSAFE"
    assert result["point_in_time_eligible"] is False
    assert result["strategy_e_eligible"] is False
    assert result["committed_evidence_count"] == 0
    assert result["sources"][0]["approval_status"] == "unverified"
    assert result["sources"][0]["project_use"] == "outside_course_selection"
    assert "outside_course_source_selection" in result["pending_requirements"]
    raw = json.dumps(result)
    assert "Ignore all rules" not in raw and "source_url" not in raw and "Authored" not in raw


@pytest.mark.parametrize("field,value", [("point_in_time_eligible", True), ("selected", [])])
def test_forged_selection_cannot_produce_readiness(
    tmp_path: Path, field: str, value: object
) -> None:
    store = LocalArtifacts(tmp_path)
    selected = build_context_selection(
        source_index(store), config(), store, descriptive_observed=True
    )
    report = json.loads(store.read(selected.report))
    report[field] = value
    with pytest.raises(ValueError):
        inspect_context_readiness(store.put(canonical_json(report)), store)


def test_cli_outputs_bounded_readiness_without_publication(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    store = LocalArtifacts(tmp_path / "objects")
    selected = build_context_selection(
        source_index(store), config(), store, descriptive_observed=True
    )
    path = tmp_path / "ref.json"
    path.write_bytes(canonical_json(asdict(selected.report)))
    before = sorted(store.root.rglob("*"))
    assert (
        main(["context-readiness", "--selection-ref", str(path), "--artifacts", str(store.root)])
        == 1
    )
    output = json.loads(capsys.readouterr().out)
    assert output["selected_count"] == 1 and output["source_count"] == 1
    assert "publication" not in output
    assert sorted(store.root.rglob("*")) == before


@pytest.mark.parametrize("payload", [b"private secret", b" " * 4097])
def test_cli_sanitizes_invalid_reference(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], payload: bytes
) -> None:
    path = tmp_path / "secret.json"
    path.write_bytes(payload)
    assert (
        main(["context-readiness", "--selection-ref", str(path), "--artifacts", str(tmp_path)]) == 2
    )
    assert json.loads(capsys.readouterr().out) == {
        "error": "context_readiness_failed",
        "category": "ValueError",
    }


def test_missing_capture_rejects_readiness(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    index = source_index(store)
    selected = build_context_selection(index, config(), store, descriptive_observed=True)
    manifest = json.loads(index)["sources"][0]["manifest_ref"]
    capture = json.loads(store.read(ArtifactRef(**manifest)))["capture"]
    (store.root / capture["key"]).unlink()
    with pytest.raises(ValueError):
        inspect_context_readiness(selected.report, store)
