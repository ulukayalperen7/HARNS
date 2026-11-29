import json
import sys
from dataclasses import replace
from datetime import date
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest

from harns.application.course_strategy_comparison import INDEX
from harns.application.course_workflow import CourseWorkflow
from harns.application.snapshots import canonical_json
from harns.application.verification import artifact_ref
from tests.test_desktop_api import weekday_payload


def test_ordered_study_rejects_skips_replays_and_binds_human_review(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = weekday_payload(tmp_path)
    workflow = CourseWorkflow(tmp_path)
    study = uuid4()
    with pytest.raises(ValueError, match="preceding"):
        workflow.backtest(study)
    with pytest.raises(ValueError, match="preceding"):
        workflow.explain(study)
    snapshot_id = payload["request"]["snapshot_id"]
    snapshot = workflow.repository.get_snapshot(UUID(snapshot_id))
    evidence: dict[str, Any] = {
        "prices": {snapshot.symbol: snapshot_id},
        "symbol": snapshot.symbol,
        "window_start": "2026-01-01",
        "features": {
            "margin": "0.05",
            "observed_through": "2025-12-31",
            "sma5": "1",
            "close": "1",
            "return5": "0.1",
            "peer_returns5": {},
            "peer_median_return5": "0",
            "filing": {},
            "fx": {},
            "cpi": {},
            "decision": {},
            "policy": {},
            "speech": {},
        },
        "window_end": "2026-01-31",
        "decision_as_of": "2026-01-01",
        "price_source": "test",
        "sources": {},
    }
    metrics = {
        letter: {
            "metrics": {"max_drawdown": "0.11" if letter == "A" else "0.06", "total_return": "0.01"}
        }
        for letter in "ABCDE"
    }
    comparison = SimpleNamespace(
        ARM_RULES={letter: letter for letter in "ABCDE"},
        prepared_course_evidence=lambda _: evidence,
        compare_course_strategies=lambda _: {
            "arms": metrics,
            "preview_sha256": sha256(canonical_json(evidence)).hexdigest(),
        },
    )
    monkeypatch.setitem(sys.modules, "harns.application.course_strategy_comparison", comparison)
    monkeypatch.setattr(
        workflow,
        "_patterns",
        lambda *args: {
            "sessions": 64,
            "as_of": "2025-12-31",
            "missing": 0,
            "indicators": {},
            "weekday_counts": [],
            "technical_event_counts": {},
        },
    )
    preview = workflow.preview(study, "0.10")
    assert preview["next_action"] == "run_backtest"
    assert workflow.preview(study, "0.10") == preview
    with pytest.raises(ValueError, match="different inputs"):
        workflow.preview(study, "0.50")
    evidence["features"]["margin"] = "0.07"
    with pytest.raises(ValueError, match="inputs changed"):
        workflow.backtest(study)
    evidence["features"]["margin"] = "0.05"
    backtest = workflow.backtest(study)
    assert backtest["result"]["risk"] == dict.fromkeys("BCDE", "WITHIN_LIMIT") | {"A": "BREACHED"}
    explained = workflow.explain(study)
    assert explained["requires_local_human"]
    reopened = CourseWorkflow(tmp_path)
    assert reopened.inspect(study) == explained
    digest = explained["receipts"][-1]["reference"]["digest"]
    with pytest.raises(ValueError, match="bind"):
        reopened.close(study, "0" * 64, "REJECT", "risk limit exceeded", lambda _: "test reviewer")
    with pytest.raises(ValueError, match="authentication"):
        reopened.close(study, digest, "REJECT", "risk limit exceeded", lambda _: None)
    closed = reopened.close(
        study, digest, "REJECT", "risk limit exceeded", lambda _: "unit-test reviewer"
    )
    assert closed["next_action"] is None
    assert closed["result"]["disposition"] == "REJECT"
    assert closed["result"]["observed_risk"]["A"] == "BREACHED"
    assert CourseWorkflow(tmp_path).inspect(study) == closed
    reference = artifact_ref(backtest["result"]["comparison"])
    (workflow.store.root / reference.key).write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="integrity"):
        reopened.inspect(study)


def test_index_history_rejects_another_xu100_snapshot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    payload = weekday_payload(tmp_path)
    workflow = CourseWorkflow(tmp_path)
    source = workflow.repository.get_snapshot(UUID(payload["request"]["snapshot_id"]))
    metadata = json.loads(source.details_json) | {"price_unit": "index-points"}
    pinned = replace(
        source,
        snapshot_id=UUID(INDEX),
        attempt_id=uuid4(),
        symbol="XU100.IS",
        details_json=json.dumps(metadata),
    )
    other = replace(pinned, snapshot_id=uuid4(), attempt_id=uuid4())
    workflow.repository.publish(pinned)
    workflow.repository.publish(other)
    monkeypatch.setattr(
        workflow, "_chain", lambda _: [(None, {"result": {"window_start": "2026-01-20"}})]
    )
    start, end = date(2026, 1, 5), date(2026, 1, 6)
    study = uuid4()
    assert (
        workflow.price_history(study, pinned.snapshot_id, start, end, index=True)["symbol"]
        == "XU100.IS"
    )
    with pytest.raises(ValueError, match="pinned XU100"):
        workflow.price_history(study, other.snapshot_id, start, end, index=True)
