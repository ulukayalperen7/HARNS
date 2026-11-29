"""Disclosure evidence follows the verified interpretation, review and closure contract."""

import json
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest

from harns.application.snapshots import canonical_json
from harns.interfaces import desktop_api
from harns.interfaces import study_evidence as composition
from harns.interfaces.desktop_api import DesktopAPI
from harns.storage.sqlite_research import SQLiteResearchStore
from tests.test_disclosure_research import inputs as disclosure_inputs

ACCOUNT = "reviewer (macOS UID 501)"


def _response(reply: object, finish_reason: str = "stop") -> bytes:
    return canonical_json({"text": canonical_json(reply).decode(), "finish_reason": finish_reason})


def _majority(measured: dict[str, int]) -> str:
    considered = [h for h in (1, 5, 20) if measured[f"h{h}:completed"] > 0]
    above = [
        measured[f"h{h}:benchmark_difference:positive"]
        > measured[f"h{h}:benchmark_difference:nonpositive"]
        for h in considered
    ]
    if not considered:
        return "unavailable"
    return "all_horizons" if all(above) else "some_horizons" if any(above) else "no_horizon"


def _valid_reply(request: bytes) -> dict[str, Any]:
    provided = json.loads(json.loads(request)["messages"][1]["content"])
    return {**provided, "majority_above_benchmark": _majority(provided["measurements"])}


def _disclosure_run(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    reply: Callable[[bytes], bytes],
    *,
    descriptive: bool = True,
) -> tuple[DesktopAPI, dict[str, str]]:
    # These cases exercise the MLX interpretation contract on every test host.
    monkeypatch.setattr(composition, "sys", SimpleNamespace(platform="darwin"))
    monkeypatch.setattr(desktop_api, "run_interpretation_model", reply)
    _, memory, ids, refs, config, assumptions = disclosure_inputs(tmp_path / "artifacts")
    repository = SQLiteResearchStore(tmp_path / "harns.sqlite")
    repository.migrate()
    for identity in ids:
        repository.publish(memory.get_snapshot(identity))
    request = {
        "snapshot_ids": list(map(str, ids)),
        "disclosure_refs": [
            {"key": ref.key, "digest": ref.digest, "size": ref.size} for ref in refs
        ],
        "issuer_evidence": [],
        "parameters": {
            "as_of": config.as_of.isoformat(),
            "assumptions": assumptions.to_dict() if descriptive else None,
            "compare_issuer_periods": False,
        },
        "descriptive": descriptive,
    }
    api = DesktopAPI(tmp_path, authenticate_review=lambda _reason: ACCOUNT)
    started = api.start_disclosure_reaction({"attempt_id": str(uuid4()), "request": request})
    assert started["ok"], started
    return api, {"run_id": started["data"]["view"]["run"]["run_id"]}


def test_disclosure_evidence_keeps_both_outcome_sides_censoring_and_omitted_metrics(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api, run_scope = _disclosure_run(tmp_path, monkeypatch, lambda raw: _response({}))
    committed = api.commit_study_evidence(run_scope)
    assert committed["ok"], committed
    assert (
        committed["data"]["binding"]["policy_id"] == "disclosure_reaction_descriptive_measurement"
    )
    bundle = committed["data"]["bundle"]
    assert len(canonical_json(bundle)) <= 65536
    rows = {row["claim_id"]: row for row in bundle["evidence"]}
    assert {row["horizon"] for row in rows.values()} == {1, 5, 20}
    for horizon in (1, 5, 20):
        for measure in ("stock_return", "benchmark_difference", "sector_difference"):
            positive = rows[f"h{horizon}:{measure}:positive"]
            nonpositive = rows[f"h{horizon}:{measure}:nonpositive"]
            assert (
                positive["value"] + nonpositive["value"] == rows[f"h{horizon}:completed"]["value"]
            )
            field = positive["artifact_locator"].rsplit("/", 1)[1]
            assert nonpositive["derivation"] == f"completed - {field}"
            assert positive["role"] in {"supporting", "context"}
            assert nonpositive["role"] in {"contradicting", "context"}
    censored = rows["h20:excluded:incomplete_horizon"]
    assert (censored["role"], censored["value"]) == ("context", rows["h20:incomplete"]["value"])
    assert rows["h20:completed"]["value"] == 0 and rows["h20:stock_return:mean"]["value"] is None
    sources = rows["h1:completed"]["source_refs"]
    view = api.inspect_run(run_scope["run_id"])["data"]["view"]
    assert sources["financial_run_id"] == view["source_run"]["run_id"]
    assert sources["report"] == view["source_run"]["report"]
    context = bundle["required_context"]
    assert context["issuer_metrics"] == {
        "included": False,
        "omitted_metrics": ["ebitda_margin", "leverage"],
        "attachments": 0,
        "reason": "no_issuer_evidence_attached",
    }
    assert context["availability"][0]["availability_basis"] == "assumed_reported_time"
    assert "assumed_full_close=18:10:00" in bundle["caveats"]
    assert "displayed_time_and_session_closes_are_explicit_assumptions" in bundle["caveats"]

    verified = api.verify_study_claims(run_scope | {"proposal": bundle})
    assert verified["ok"] and verified["data"]["verification"]["verified"] is True
    one_sided = {
        **bundle,
        "evidence": [
            row for row in bundle["evidence"] if not row["claim_id"].endswith("nonpositive")
        ],
    }
    rejected = api.verify_study_claims(run_scope | {"proposal": one_sided})
    assert rejected["error"]["code"] == "claim_verification_failed"


def test_disclosure_interpretation_review_and_closure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api, run_scope = _disclosure_run(
        tmp_path, monkeypatch, lambda raw: _response(_valid_reply(raw))
    )
    committed = api.commit_study_evidence(run_scope)
    assert committed["ok"], committed

    attempt = run_scope | {"attempt_id": str(uuid4())}
    interpretation = api.start_study_interpretation(attempt)
    assert interpretation["ok"], interpretation
    result = interpretation["data"]
    assert (result["state"], result["reason"]) == ("verified", None)
    assert result["prompt_version"] == "disclosure-reaction-benchmark-majority/2"
    assert result["interpretation"]["majority_above_benchmark"] in {
        "all_horizons",
        "some_horizons",
        "no_horizon",
    }
    raw_request = (tmp_path / "artifacts" / result["request"]["digest"]).read_bytes()
    assert len(raw_request) <= 16384
    request = json.loads(raw_request)
    measured = json.loads(request["messages"][1]["content"])["measurements"]
    assert len(measured) <= 70 and all(type(value) is int for value in measured.values())
    assert f"Copy all {len(measured)} measurement entries" in request["messages"][0]["content"]
    assert "A tie is not a majority" in request["messages"][0]["content"]
    assert request["schema_version"] == "disclosure-reaction-interpretation/1"

    review = attempt | {
        "review_id": str(uuid4()),
        "previous_review_id": None,
        "disposition": "ACCEPT",
        "note": "Single disclosure; the 20-session window is censored.",
    }
    recorded = api.record_study_review(review)
    assert recorded["ok"], recorded
    assert recorded["data"]["interpretation_result_digest"] == result["result"]["digest"]

    closed = api.close_study_run(run_scope | {"review_id": review["review_id"]})
    assert closed["ok"], closed
    assert closed["data"]["view"]["run"]["state"] == "CLOSED"
    assert closed["data"]["view"]["verification_scope"] == (
        "reproduced_disclosure_reaction_and_lifecycle"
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
        ("majority", "majority_differs_from_evidence"),
        ("extra", "invalid_model_response"),
    ],
)
def test_disclosure_interpretation_rejects_changed_claims(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mutation: str, reason: str
) -> None:
    def reply(raw: bytes) -> bytes:
        answer = _valid_reply(raw)
        measured = answer["measurements"]
        if mutation == "number":
            measured["h1:completed"] += 1
        elif mutation == "omitted":
            del measured["h1:stock_return:nonpositive"]
        elif mutation == "type":
            measured["h1:event_count"] = str(measured["h1:event_count"])
        elif mutation == "caveat":
            answer["caveats"] = answer["caveats"][:-1]
        elif mutation == "majority":
            answer["majority_above_benchmark"] = (
                "all_horizons"
                if answer["majority_above_benchmark"] != "all_horizons"
                else "no_horizon"
            )
        else:
            answer["cause"] = "The earnings release moved the price."
        return _response(answer)

    api, run_scope = _disclosure_run(tmp_path, monkeypatch, reply)
    assert api.commit_study_evidence(run_scope)["ok"]
    result = api.start_study_interpretation(run_scope | {"attempt_id": str(uuid4())})["data"]
    assert (result["state"], result["reason"]) == ("rejected", reason)
    assert "interpretation" not in result or result["interpretation"] is None


def test_strict_disclosure_run_has_no_evidence_or_interpretation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api, run_scope = _disclosure_run(
        tmp_path, monkeypatch, lambda raw: _response(_valid_reply(raw)), descriptive=False
    )
    assert api.get_study_evidence(run_scope) == {"ok": True, "data": None}
    assert api.commit_study_evidence(run_scope)["error"]["code"] == "invalid_request"
    started = api.start_study_interpretation(run_scope | {"attempt_id": str(uuid4())})
    assert started["error"]["code"] == "invalid_request"
