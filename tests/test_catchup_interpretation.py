"""Catch-up evidence binds both outcomes to the selected reference and survives review."""

import json
from collections.abc import Callable
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from harns.application.snapshots import canonical_json
from harns.interfaces.desktop_api import DesktopAPI
from tests.reference_fixtures import HISTORICAL_LOCAL_PROFILE
from tests.test_catchup_analysis import inputs

ACCOUNT = "reviewer (macOS UID 501)"


def _response(answer: object) -> bytes:
    return canonical_json({"text": canonical_json(answer).decode(), "finish_reason": "stop"})


def _valid_reply(raw: bytes) -> dict[str, Any]:
    approved = json.loads(json.loads(raw)["messages"][1]["content"])
    return {**approved, "largest_lag_symbol": "MAVI"}


def _catchup_run(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    generate: Callable[[bytes], bytes],
    *,
    reference: str = "selected_group",
    descriptive: bool = True,
    cutoff: int = 27,
    partitioned: bool = False,
) -> tuple[DesktopAPI, dict[str, str], dict[str, Any]]:
    # These cases exercise the MLX interpretation contract on every test host.
    api = DesktopAPI(
        tmp_path,
        study_model_profile=HISTORICAL_LOCAL_PROFILE,
        generate_study=generate,
        authenticate_review=lambda _reason: ACCOUNT,
    )
    _, research, request, sessions = inputs(tmp_path / "artifacts")
    for snapshot_id in request.snapshot_ids:
        api._research.publish(research.get_snapshot(snapshot_id))
    request = replace(
        request,
        snapshot_ids=request.snapshot_ids[1:] if partitioned else request.snapshot_ids,
        config=replace(request.config, reference=reference, as_of=sessions[cutoff]),
        descriptive=descriptive,
        split=sessions[23] if partitioned else None,
    )
    started = api.start_catchup({"attempt_id": str(uuid4()), "request": request.to_dict()})
    assert started["ok"], started
    view = started["data"]["view"]
    return api, {"run_id": view["run"]["run_id"]}, view


def test_catchup_interpretation_review_and_closure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api, scope, _ = _catchup_run(tmp_path, monkeypatch, lambda raw: _response(_valid_reply(raw)))
    committed = api.commit_study_evidence(scope)
    assert committed["ok"], committed
    assert committed["data"]["binding"]["policy_id"] == "catchup_descriptive_measurement"
    assert committed["data"]["binding"]["evidence"]["size"] <= 65536

    attempt = scope | {"attempt_id": str(uuid4())}
    interpreted = api.start_study_interpretation(attempt)
    assert interpreted["ok"], interpreted
    result = interpreted["data"]
    assert (result["state"], result["reason"]) == ("verified", None)
    assert result["interpretation"]["largest_lag_symbol"] == "MAVI"
    assert result["request"]["size"] <= 16384
    request = (tmp_path / "artifacts" / result["request"]["digest"]).read_bytes()
    assert json.loads(request)["prompt_version"] == "catchup-study-largest-lag/2"
    assert "return only XYZ.IS" in json.loads(request)["messages"][0]["content"]
    answer = _valid_reply(request)
    assert len(answer["measurements"]) == 57
    assert answer["measurements"]["full_sample:MAVI:gap"] == "-0.1"
    assert answer["measurements"]["full_sample:MAVI:5:closed_gaps"] == 0
    assert answer["measurements"]["full_sample:MAVI:5:positive"] == 1
    assert answer["measurements"]["full_sample:MAVI:10:incomplete"] == 1
    assert answer["caveats"]

    review = attempt | {
        "review_id": str(uuid4()),
        "previous_review_id": None,
        "disposition": "ACCEPT",
        "note": "Positive relative return left the initial gap open.",
    }
    recorded = api.record_study_review(review)
    assert recorded["ok"], recorded
    assert recorded["data"]["interpretation_result_digest"] == result["result"]["digest"]
    closed = api.close_study_run(scope | {"review_id": review["review_id"]})
    assert closed["ok"], closed
    assert closed["data"]["view"]["run"]["state"] == "CLOSED"
    assert closed["data"]["view"]["verification_scope"] == "reproduced_catchup_and_lifecycle"
    reopened = DesktopAPI(tmp_path)
    assert reopened.get_study_evidence(scope) == committed
    assert reopened.get_study_interpretation(scope) == interpreted


@pytest.mark.parametrize(
    ("reference", "definition", "gap"),
    [
        ("selected_group", "explicit_group_including_target", "-0.1"),
        ("other_peers", "explicit_group_excluding_target", "-0.15"),
    ],
)
def test_catchup_claims_bind_reference_and_opposing_rows(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    reference: str,
    definition: str,
    gap: str,
) -> None:
    api, scope, view = _catchup_run(
        tmp_path, monkeypatch, lambda raw: _response(_valid_reply(raw)), reference=reference
    )
    committed = api.commit_study_evidence(scope)
    assert committed["ok"], committed
    bundle = committed["data"]["bundle"]
    assert bundle["reference_definition"] == definition
    rows = {row["claim_id"]: row for row in bundle["evidence"]}
    assert rows["full_sample:MAVI:gap"]["value"] == gap
    assert rows["full_sample:MAVI:5:positive"]["role"] == "supporting"
    assert rows["full_sample:MAVI:5:unclosed_gaps"]["role"] == "contradicting"
    for row in rows.values():
        value = view["result"]
        for segment in row["artifact_locator"].split("/")[1:]:
            value = value[int(segment)] if isinstance(value, list) else value[segment]
        assert row["value"] == value
        assert row["source_refs"] == {
            "financial_run_id": view["source_run"]["run_id"],
            "report": view["source_run"]["report"],
            "snapshot_ids": view["source_run"]["snapshot_ids"],
        }

    proposal = bundle["proposal"]
    assert api.verify_study_claims(scope | {"proposal": proposal})["data"]["verification"][
        "verified"
    ]
    changed = deepcopy(proposal)
    changed["reference_definition"] = "different_reference"
    assert not api.verify_study_claims(scope | {"proposal": changed})["ok"]
    changed = deepcopy(proposal)
    del changed["measurements"]["full_sample:MAVI:5:unclosed_gaps"]
    assert not api.verify_study_claims(scope | {"proposal": changed})["ok"]


@pytest.mark.parametrize(
    ("mutation", "reason"),
    [
        ("number", "claims_differ_from_evidence"),
        ("omitted", "claims_differ_from_evidence"),
        ("type", "claims_differ_from_evidence"),
        ("decimal", "claims_differ_from_evidence"),
        ("caveat", "claims_differ_from_evidence"),
        ("caveat_type", "claims_differ_from_evidence"),
        ("conclusion", "largest_lag_symbol_differs_from_evidence"),
        ("extra", "invalid_model_response"),
    ],
)
def test_catchup_interpretation_rejects_changed_claims(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mutation: str, reason: str
) -> None:
    def generate(raw: bytes) -> bytes:
        answer = _valid_reply(raw)
        measured = answer["measurements"]
        count_key = "full_sample:MAVI:5:positive"
        if mutation == "number":
            measured[count_key] += 1
        elif mutation == "omitted":
            del measured["full_sample:MAVI:5:unclosed_gaps"]
        elif mutation == "type":
            measured[count_key] = str(measured[count_key])
        elif mutation == "decimal":
            measured["full_sample:MAVI:gap"] = "-0.10"
        elif mutation == "caveat":
            answer["caveats"].pop()
        elif mutation == "caveat_type":
            answer["caveats"][0] = False
        elif mutation == "conclusion":
            answer["largest_lag_symbol"] = "BIMAS"
        else:
            answer["classification"] = "temporary"
        return _response(answer)

    api, scope, _ = _catchup_run(tmp_path, monkeypatch, generate)
    assert api.commit_study_evidence(scope)["ok"]
    result = api.start_study_interpretation(scope | {"attempt_id": str(uuid4())})["data"]
    assert (result["state"], result["reason"]) == ("rejected", reason)
    assert result.get("interpretation") is None


def test_partitioned_catchup_keeps_periods_separate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api, scope, view = _catchup_run(
        tmp_path, monkeypatch, lambda raw: _response(_valid_reply(raw)), partitioned=True
    )
    committed = api.commit_study_evidence(scope)
    assert committed["ok"], committed
    bundle = committed["data"]["bundle"]
    assert (
        bundle["required_context"]["measurement_warnings"]
        == (view["result"]["measurements"]["warnings"])
    )
    rows = {row["claim_id"]: row for row in bundle["evidence"]}
    assert rows["in_sample:MAVI:5:incomplete"]["value"] == 1
    assert rows["out_of_sample:MAVI:5:incomplete"]["value"] == 1

    interpreted = api.start_study_interpretation(scope | {"attempt_id": str(uuid4())})
    assert interpreted["ok"], interpreted
    result = interpreted["data"]
    assert result["state"] == "verified"
    request = (tmp_path / "artifacts" / result["request"]["digest"]).read_bytes()
    approved = _valid_reply(request)
    assert all(key.startswith("out_of_sample:") for key in approved["measurements"])
    assert approved["caveats"] == list(range(len(set(view["result"]["warnings"]))))


def test_catchup_without_ranking_concludes_null(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def generate(raw: bytes) -> bytes:
        return _response(_valid_reply(raw) | {"largest_lag_symbol": None})

    api, scope, view = _catchup_run(tmp_path, monkeypatch, generate, cutoff=19)
    assert view["result"]["measurements"]["ranking"] == []
    assert api.commit_study_evidence(scope)["ok"]
    result = api.start_study_interpretation(scope | {"attempt_id": str(uuid4())})["data"]
    assert result["state"] == "verified"
    assert result["interpretation"]["largest_lag_symbol"] is None


def test_strict_catchup_run_has_no_evidence_or_interpretation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api, scope, view = _catchup_run(
        tmp_path, monkeypatch, lambda raw: _response(_valid_reply(raw)), descriptive=False
    )
    assert view["run"]["assessment"] == "BLOCKED_BY_DATA_QUALITY"
    assert api.get_study_evidence(scope) == {"ok": True, "data": None}
    assert api.commit_study_evidence(scope)["error"]["code"] == "invalid_request"
    started = api.start_study_interpretation(scope | {"attempt_id": str(uuid4())})
    assert started["error"]["code"] == "invalid_request"


@pytest.mark.parametrize(
    "profile",
    [
        HISTORICAL_LOCAL_PROFILE,
        {
            "model_id": "Qwen/Qwen3.5-4B",
            "revision": "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a",
            "assets_digest": "fa57d958147c1dbcae44fc7d94eeef5cdcf2785817a5035fb4607f9671a5410c",
            "runtime": "windows_transformers_cpu_fp32",
            "runtime_version": "5.10.1",
            "python": "3.13.18",
            "packages": (
                '{"accelerate":"1.15.0","filelock":"4.6.1","huggingface-hub":"1.5.0",'
                '"peft":"0.19.1","safetensors":"0.7.0","setuptools":"84.2.1",'
                '"tokenizers":"0.22.2","torch":"2.13.0+cpu","transformers":"5.10.1"}'
            ),
            "worker_digest": "abf6138d5a2e2d5ac1c00ce4829c9efc484b4a76124dde5677446dbe9e91da78",
        },
        {
            "variant": "base",
            "runtime": "remote_openai_vllm_bf16",
            "model_id": "Qwen/Qwen3.5-9B",
            "revision": "c202236235762e1c871ad0ccb60c8ee5ba337b9a",
            "tokenizer_revision": "c202236235762e1c871ad0ccb60c8ee5ba337b9a",
            "precision": "bfloat16",
            "server_model": "Qwen/Qwen3.5-9B",
            "max_model_len": "24576",
        },
    ],
    ids=["historical-mlx", "historical-windows", "historical-remote"],
)
def test_saved_study_replays_without_any_model_provider(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, profile: dict[str, str]
) -> None:
    api, scope, _ = _catchup_run(tmp_path, monkeypatch, lambda raw: _response(_valid_reply(raw)))
    assert api.commit_study_evidence(scope)["ok"]
    api = DesktopAPI(
        tmp_path,
        study_model_profile=profile,
        generate_study=lambda raw: _response(_valid_reply(raw)),
    )
    attempt = scope | {"attempt_id": str(uuid4())}
    verified = api.start_study_interpretation(attempt)
    assert verified["ok"] and verified["data"]["state"] == "verified"

    reopened = DesktopAPI(tmp_path)
    assert reopened.get_study_interpretation(scope)["data"] == verified["data"]
    assert reopened.start_study_interpretation(attempt) == verified

    new_attempt = scope | {"attempt_id": str(uuid4())}
    unavailable = reopened.start_study_interpretation(new_attempt)
    assert unavailable["error"]["code"] == "model_unavailable"
    assert "deterministic study" in unavailable["error"]["message"]
    assert reopened.get_study_interpretation(scope)["data"] == verified["data"]
