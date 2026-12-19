"""Linked FX studies retain authenticated parent closure and independent results."""

from pathlib import Path
from uuid import UUID, uuid4

import pytest

from harns.application import windows_study_runtime
from harns.application.fx_stock_requests import FxStockRequest
from harns.application.study_operations import StudyOperations
from harns.data.bist_calendar import bist_calendar
from harns.interfaces import desktop_api
from harns.interfaces.desktop_api import DesktopAPI
from harns.storage.artifacts import LocalArtifacts
from harns.storage.sqlite_lifecycle import SQLiteLifecycleStore
from harns.storage.sqlite_operations import SQLiteOperationStore
from harns.storage.sqlite_research import SQLiteResearchStore
from tests.test_fx_stock_research import inputs
from tests.test_study_interpretation import _response, _valid_reply


def operations(workspace: Path) -> StudyOperations:
    database = workspace / "harns.sqlite"
    research = SQLiteResearchStore(database)
    return StudyOperations(
        SQLiteOperationStore(database),
        LocalArtifacts(workspace / "artifacts"),
        research,
        SQLiteLifecycleStore(database),
        research,
        calendar=bist_calendar(),
    )


@pytest.mark.parametrize("disposition", ["REQUEST_MORE_ANALYSIS", "ACCEPT", "REJECT"])
def test_authenticated_followup_reopens_without_changing_parent(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    disposition: str,
) -> None:
    def generate(raw: bytes, **_: object) -> bytes:
        return _response(_valid_reply(raw))

    monkeypatch.setattr(desktop_api, "run_interpretation_model", generate)
    monkeypatch.setattr(
        windows_study_runtime.WindowsStudyWorker, "generate", lambda _worker, raw: generate(raw)
    )
    _, _, snapshot, macro, config = inputs(tmp_path / "artifacts")
    api = DesktopAPI(tmp_path, authenticate_review=lambda _: "reviewer (macOS UID 501)")
    SQLiteResearchStore(tmp_path / "harns.sqlite").publish(snapshot)
    request = FxStockRequest(snapshot.snapshot_id, macro, None, None, config, True).to_dict()
    started = api.start_fx_stock({"attempt_id": str(uuid4()), "request": request})
    assert started["ok"], started
    run_id = UUID(started["data"]["view"]["run"]["run_id"])
    scope = {"run_id": str(run_id)}
    service = operations(tmp_path)
    changed = {**request, "parameters": {**request["parameters"], "minimum_pairs": 3}}
    review_id = uuid4()
    with pytest.raises(ValueError, match="closed parent"):
        service.register_followup(uuid4(), run_id, review_id, changed)
    assert api.commit_study_evidence(scope)["ok"]
    attempt = {**scope, "attempt_id": str(uuid4())}
    assert api.start_study_interpretation(attempt)["data"]["state"] == "verified"
    review = {
        **attempt,
        "review_id": str(review_id),
        "previous_review_id": None,
        "disposition": disposition,
        "note": "Check changed pair threshold.",
    }
    assert api.record_study_review(review)["ok"]
    assert api.close_study_run({**scope, "review_id": str(review_id)})["ok"]
    before = api.inspect_run(str(run_id))
    if disposition != "REQUEST_MORE_ANALYSIS":
        with pytest.raises(ValueError, match="REQUEST_MORE_ANALYSIS"):
            service.register_followup(uuid4(), run_id, review_id, changed)
        return
    with pytest.raises(ValueError, match="changed financial inputs"):
        service.register_followup(uuid4(), run_id, review_id, request)
    with pytest.raises(ValueError, match="closing review differs"):
        service.register_followup(uuid4(), run_id, uuid4(), changed)
    submission = uuid4()
    prepared = api.prepare_study_followup(
        {
            "submission_id": str(submission),
            "parent_run_id": str(run_id),
            "parent_review_id": str(review_id),
            "request": changed,
        }
    )
    assert prepared["ok"], prepared
    child = service.register_followup(submission, run_id, review_id, changed)
    assert prepared["data"]["operation"]["operation_id"] == str(child.operation_id)
    assert not api.prepare_study_followup(
        {
            "submission_id": str(uuid4()),
            "parent_run_id": str(run_id),
            "parent_review_id": str(review_id),
            "request": changed,
            "reviewer": "forged",
        }
    )["ok"]
    forged = {
        "follow_up": {**child.to_dict()["origin"]["follow_up"], "parent_review_id": str(uuid4())}
    }
    with pytest.raises(ValueError, match="closing review differs"):
        service.register(uuid4(), "fx-stock", changed, forged)
    assert service.register_followup(submission, run_id, review_id, changed) == child
    with pytest.raises(ValueError, match="submission conflict"):
        service.register_followup(submission, run_id, review_id, request)
    retained_origin = child.to_dict()["origin"]
    assert retained_origin["follow_up"]["parent_review_id"] == str(review_id)
    assert service.inspect(child.operation_id)["status"] == "PREPARED"
    run = service.execute(child.operation_id)
    assert run.run_id != run_id
    assert service.execute(child.operation_id) == run
    assert operations(tmp_path).inspect(child.operation_id)["status"] == "RETAINED"
    assert api.inspect_run(str(run_id)) == before
    assert api.record_study_review(
        {
            **review,
            "review_id": str(uuid4()),
            "previous_review_id": str(review_id),
            "disposition": "REJECT",
        }
    )["ok"]
    assert operations(tmp_path).inspect(child.operation_id)["status"] == "RETAINED"
    closure = retained_origin["follow_up"]["closure"]
    (tmp_path / "artifacts" / closure["key"]).unlink()
    assert operations(tmp_path).inspect(child.operation_id)["status"] == "UNVERIFIED"
    with pytest.raises((ValueError, OSError)):
        operations(tmp_path).execute(child.operation_id)
