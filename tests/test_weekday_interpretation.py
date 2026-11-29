"""Weekday evidence follows the verified interpretation, review and closure contract."""

import json
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest

from harns.application import study_interpretation
from harns.application.snapshots import canonical_json
from harns.interfaces import desktop_api
from harns.interfaces import study_evidence as composition
from harns.interfaces.desktop_api import DesktopAPI
from tests.test_desktop_api import weekday_payload

ACCOUNT = "reviewer (macOS UID 501)"


def _response(reply: object, finish_reason: str = "stop") -> bytes:
    return canonical_json({"text": canonical_json(reply).decode(), "finish_reason": finish_reason})


def _valid_reply(request: bytes) -> dict[str, Any]:
    provided = json.loads(json.loads(request)["messages"][1]["content"])
    measured = provided["measurements"]
    pattern = (
        "unavailable"
        if measured["out_of_sample:completed"] == 0
        else "observed"
        if measured["out_of_sample:full_pattern_matches"] > 0
        else "not_observed"
    )
    return {**provided, "holdout_pattern": pattern}


def _weekday_run(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    reply: Callable[[bytes], bytes],
    *,
    descriptive: bool = True,
) -> tuple[DesktopAPI, dict[str, str]]:
    # These cases exercise the MLX interpretation contract on every test host.
    monkeypatch.setattr(composition, "sys", SimpleNamespace(platform="darwin"))
    monkeypatch.setattr(desktop_api, "run_interpretation_model", reply)
    payload = weekday_payload(tmp_path)
    payload["request"]["descriptive"] = descriptive
    api = DesktopAPI(tmp_path, authenticate_review=lambda _reason: ACCOUNT)
    started = api.start_weekday(payload)
    assert started["ok"], started
    return api, {"run_id": started["data"]["view"]["run"]["run_id"]}


@pytest.mark.parametrize("legacy_prompt", [False, True])
def test_weekday_interpretation_review_and_closure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, legacy_prompt: bool
) -> None:
    api, run_scope = _weekday_run(tmp_path, monkeypatch, lambda raw: _response(_valid_reply(raw)))
    committed = api.commit_study_evidence(run_scope)
    assert committed["ok"], committed
    assert committed["data"]["binding"]["policy_id"] == "weekday_descriptive_measurement"

    attempt = run_scope | {"attempt_id": str(uuid4())}
    with monkeypatch.context() as recording:
        if legacy_prompt:
            recording.setattr(study_interpretation, "_LABEL_RULES", {})
        interpretation = api.start_study_interpretation(attempt)
    assert interpretation["ok"], interpretation
    result = interpretation["data"]
    assert (result["state"], result["reason"]) == ("verified", None)
    assert result["prompt_version"] == (
        "weekday-study-holdout/1" if legacy_prompt else "weekday-study-holdout/2"
    )
    pattern = result["interpretation"]["holdout_pattern"]
    assert pattern in {"observed", "not_observed", "unavailable"}
    request = json.loads((tmp_path / "artifacts" / result["request"]["digest"]).read_bytes())
    assert request["settings"]["max_tokens"] == 2048
    if not legacy_prompt:
        assert '"out_of_sample:full_pattern_matches"' in request["messages"][0]["content"]
        assert request["schema_version"] == "weekday-study-interpretation/1"

    review = attempt | {
        "review_id": str(uuid4()),
        "previous_review_id": None,
        "disposition": "ACCEPT",
        "note": "Holdout sample is small.",
    }
    recorded = api.record_study_review(review)
    assert recorded["ok"], recorded
    assert recorded["data"]["interpretation_result_digest"] == result["result"]["digest"]

    closed = api.close_study_run(run_scope | {"review_id": review["review_id"]})
    assert closed["ok"], closed
    assert closed["data"]["view"]["run"]["state"] == "CLOSED"
    assert closed["data"]["view"]["verification_scope"] == (
        "reproduced_weekday_and_lifecycle_not_source_approval"
    )
    assert api.get_study_evidence(run_scope)["data"] == committed["data"]
    replayed = api.get_study_interpretation(run_scope)
    assert replayed["ok"], replayed
    assert replayed["data"] == result


@pytest.mark.parametrize(
    ("mutation", "reason"),
    [
        ("number", "claims_differ_from_evidence"),
        ("omitted", "claims_differ_from_evidence"),
        ("type", "claims_differ_from_evidence"),
        ("caveat", "claims_differ_from_evidence"),
        ("pattern", "holdout_pattern_differs_from_evidence"),
        ("extra", "invalid_model_response"),
    ],
)
def test_weekday_interpretation_rejects_changed_claims(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mutation: str, reason: str
) -> None:
    def reply(raw: bytes) -> bytes:
        answer = _valid_reply(raw)
        measured = answer["measurements"]
        if mutation == "number":
            measured["in_sample:selected"] += 1
        elif mutation == "omitted":
            del measured["in_sample:nonpositive"]
        elif mutation == "type":
            measured["in_sample:selected"] = str(measured["in_sample:selected"])
        elif mutation == "caveat":
            answer["caveats"] = answer["caveats"][:-1]
        elif mutation == "pattern":
            answer["holdout_pattern"] = (
                "observed" if answer["holdout_pattern"] != "observed" else "not_observed"
            )
        else:
            answer["advice"] = "Buy on Wednesday."
        return _response(answer)

    api, run_scope = _weekday_run(tmp_path, monkeypatch, reply)
    assert api.commit_study_evidence(run_scope)["ok"]
    result = api.start_study_interpretation(run_scope | {"attempt_id": str(uuid4())})["data"]
    assert (result["state"], result["reason"]) == ("rejected", reason)
    assert "interpretation" not in result or result["interpretation"] is None


def test_strict_weekday_run_has_no_evidence_or_interpretation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api, run_scope = _weekday_run(
        tmp_path, monkeypatch, lambda raw: _response(_valid_reply(raw)), descriptive=False
    )
    assert api.get_study_evidence(run_scope) == {"ok": True, "data": None}
    assert api.commit_study_evidence(run_scope)["error"]["code"] == "invalid_request"
    started = api.start_study_interpretation(run_scope | {"attempt_id": str(uuid4())})
    assert started["error"]["code"] == "invalid_request"
