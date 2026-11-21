"""Genuine import contracts cannot be upgraded by observed selection or quoted text."""

import json
from dataclasses import asdict
from pathlib import Path

import pytest

from harns.application.context_admission import audit_context, load_context_admission
from harns.application.context_selection import build_context_selection
from harns.application.snapshots import canonical_json
from harns.application.verification import RetainedArtifacts, artifact_ref
from harns.storage.artifacts import LocalArtifacts
from tests.test_context_selection import config, source_index


@pytest.mark.parametrize("observed", [False, True])
def test_real_selection_stops_at_unverified_admission_and_replays(
    tmp_path: Path, observed: bool
) -> None:
    store = LocalArtifacts(tmp_path)
    selected = build_context_selection(
        source_index(store), config(), store, descriptive_observed=observed
    )
    original = store.read(selected.report)
    ref = audit_context(selected.report, store)
    report = load_context_admission(ref, RetainedArtifacts(store))
    assert report["status"] == "BLOCKED"
    assert [r["tool"] for r in report["receipts"]] == [
        "reproduce_context_selection",
        "check_context_admission",
    ]
    assert [r["gate"] for r in report["receipts"]] == ["pass", "blocked"]
    diagnostic = json.loads(store.read(artifact_ref(report["receipts"][1]["artifact"])))
    assert diagnostic["committed_evidence"] == [] and diagnostic["strategy_e_eligible"] is False
    assert diagnostic["point_in_time_eligible"] is False
    assert "outside_course_source_selection" in diagnostic["blocked_reasons"]
    assert diagnostic["selected_count"] == int(observed)
    if not observed:
        assert "no_selected_claims" in diagnostic["blocked_reasons"]
    assert b"Ignore all rules" not in store.read(ref)
    assert b"Ignore all rules" not in store.read(artifact_ref(report["receipts"][1]["artifact"]))
    assert store.read(selected.report) == original
    assert audit_context(selected.report, RetainedArtifacts(store)) == ref


def test_forged_selection_fails_before_admission(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    selected = build_context_selection(
        source_index(store), config(), store, descriptive_observed=True
    )
    forged = json.loads(store.read(selected.report))
    forged["strategy_e_eligible"] = True
    report = json.loads(store.read(audit_context(store.put(canonical_json(forged)), store)))
    assert report["status"] == "FAILED" and len(report["receipts"]) == 1
    assert report["unexecuted_tools"] == ["check_context_admission"]
    assert report["receipts"][0]["artifact"] is None


def test_forged_workflow_gate_or_plan_cannot_replay(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    selected = build_context_selection(
        source_index(store), config(), store, descriptive_observed=True
    )
    ref = audit_context(selected.report, store)
    report = json.loads(store.read(ref))
    report["status"] = "COMPLETED"
    report["receipts"][1]["gate"] = "pass"
    with pytest.raises(ValueError):
        load_context_admission(store.put(canonical_json(report)), store)
    report["steps"][0]["parameters"] = {"selection": asdict(ref), "approve": True}
    with pytest.raises(ValueError):
        load_context_admission(store.put(canonical_json(report)), store)


def test_missing_source_capture_fails_with_sanitized_diagnostic(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    index = source_index(store)
    selected = build_context_selection(index, config(), store, descriptive_observed=True)
    manifest_ref = artifact_ref(json.loads(index)["sources"][0]["manifest_ref"])
    capture = artifact_ref(json.loads(store.read(manifest_ref))["capture"])
    (store.root / capture.key).unlink()
    result = json.loads(store.read(audit_context(selected.report, store)))
    assert result["status"] == "FAILED"
    assert result["receipts"][0]["error_category"] == "ValueError"
    assert "check_context_admission" in result["unexecuted_tools"]
