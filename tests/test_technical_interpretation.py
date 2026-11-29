"""Technical evidence retains the course outcomes through interpretation and closure."""

import json
from collections.abc import Callable
from copy import deepcopy
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest

from harns.analytics.technical_events import TechnicalEventConfig
from harns.application.snapshots import canonical_json
from harns.application.study_evidence import MAX_EVIDENCE_BYTES
from harns.application.technical_requests import TechnicalRequest
from harns.interfaces import desktop_api
from harns.interfaces import study_evidence as composition
from harns.interfaces.desktop_api import DesktopAPI
from tests.test_desktop_api import weekday_payload
from tests.test_technical_requests import config as technical_config


def _response(reply: object) -> bytes:
    return canonical_json({"text": canonical_json(reply).decode(), "finish_reason": "stop"})


def _valid_reply(request: bytes) -> dict[str, Any]:
    provided = json.loads(json.loads(request)["messages"][1]["content"])
    return {**provided, "endpoint_vs_window": "within_window_more"}


def _technical_run(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    generate: Callable[[bytes], bytes],
    *,
    descriptive: bool = True,
    bb_multiplier: int = 1,
    horizons: tuple[int, ...] = (1, 3, 5, 10),
    base_config: TechnicalEventConfig | None = None,
) -> tuple[DesktopAPI, dict[str, str], dict[str, Any]]:
    # These cases exercise the MLX interpretation contract on every test host.
    monkeypatch.setattr(composition, "sys", SimpleNamespace(platform="darwin"))
    monkeypatch.setattr(desktop_api, "run_interpretation_model", generate)
    weekday = weekday_payload(tmp_path)
    base = base_config or technical_config()
    config = replace(
        base,
        indicators=replace(base.indicators, bb_period=2, bb_multiplier=Decimal(bb_multiplier)),
        horizons=horizons,
    )
    request = TechnicalRequest(UUID(weekday["request"]["snapshot_id"]), config, descriptive)
    api = DesktopAPI(tmp_path, authenticate_review=lambda _reason: "reviewer (macOS UID 501)")
    started = api.start_technical({"attempt_id": str(uuid4()), "request": request.to_dict()})
    assert started["ok"], started
    view = started["data"]["view"]
    return api, {"run_id": view["run"]["run_id"]}, view


def test_technical_evidence_pins_summaries_and_requires_opposing_rows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api, scope, view = _technical_run(
        tmp_path, monkeypatch, lambda raw: _response(_valid_reply(raw))
    )
    committed = api.commit_study_evidence(scope)
    assert committed["ok"], committed
    saved = committed["data"]
    assert saved["binding"]["policy_id"] == "technical_descriptive_measurement"
    assert saved["binding"]["evidence"]["size"] <= MAX_EVIDENCE_BYTES
    bundle = saved["bundle"]
    report, source = view["result"], view["source_run"]
    by_claim = {row["claim_id"]: row for row in bundle["evidence"]}
    assert len(by_claim) == len(bundle["evidence"]) == 48
    assert {row["period"] for row in by_claim.values()} == {"full"}
    for row in by_claim.values():
        _, _, index, *field = row["artifact_locator"].removeprefix("/").split("/")
        assert row["artifact_locator"].startswith("/measurements/summaries/")
        summary = report["measurements"]["summaries"][int(index)]
        assert summary["family"] == "bollinger_lower_touch"
        assert row["value"] == (summary[field[0]] if field else summary)
        assert row["sample_count"] == summary["completed"]
        assert row["source_refs"] == {
            "financial_run_id": source["run_id"],
            "report": source["report"],
            "snapshot_ids": source["snapshot_ids"],
        }
    assert by_claim["all:5:within_window_positive"]["value"] == 5
    assert by_claim["all:5:within_window_positive"]["role"] == "supporting"
    assert by_claim["all:5:summary"]["value"]["endpoint_positive"] == 3
    assert by_claim["all:5:endpoint_nonpositive"]["value"] == 5
    assert by_claim["all:5:endpoint_nonpositive"]["role"] == "contradicting"
    assert (
        bundle["required_context"]["unavailable_feature_days"]
        == report["measurements"]["unavailable_feature_days"]
    )
    proposal = bundle["proposal"]
    assert api.verify_study_claims(scope | {"proposal": proposal})["data"]["verification"][
        "verified"
    ]
    edited = deepcopy(proposal)
    edited["evidence_ids"].remove(by_claim["all:5:endpoint_nonpositive"]["evidence_id"])
    assert api.verify_study_claims(scope | {"proposal": edited})["error"]["code"] == (
        "claim_verification_failed"
    )


def test_technical_interpretation_review_and_closure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api, scope, view = _technical_run(
        tmp_path, monkeypatch, lambda raw: _response(_valid_reply(raw))
    )
    committed = api.commit_study_evidence(scope)
    assert committed["ok"], committed
    attempt = scope | {"attempt_id": str(uuid4())}
    started = api.start_study_interpretation(attempt)
    assert started["ok"], started
    result = started["data"]
    assert (result["state"], result["reason"]) == ("verified", None)
    assert result["prompt_version"] == "technical-study-endpoint-vs-window/2"
    assert result["interpretation"]["endpoint_vs_window"] == "within_window_more"
    assert result["request"]["size"] <= 16384
    request = json.loads((tmp_path / "artifacts" / result["request"]["digest"]).read_bytes())
    approved = json.loads(request["messages"][1]["content"])
    system = request["messages"][0]["content"]
    assert "Copy all 67 measurement entries" in system
    assert f"array of {len(approved['caveats'])} integer indexes" in system
    assert request["schema_version"] == "technical-study-interpretation/1"
    assert len(approved["measurements"]) == 67
    assert all(type(value) is int for value in approved["measurements"].values())
    assert approved["measurements"]["all:10:completed"] == 3
    assert approved["measurements"]["all:10:incomplete"] == 5
    assert approved["measurements"]["bearish_supertrend_below_cloud:unknown_conditions"] == 8
    report = view["result"]
    warnings = list(dict.fromkeys(report["warnings"] + report["measurements"]["warnings"]))
    assert approved["caveats"] == list(range(len(warnings)))

    review = attempt | {
        "review_id": str(uuid4()),
        "previous_review_id": None,
        "disposition": "ACCEPT",
        "note": "Within-window and endpoint outcomes differ.",
    }
    recorded = api.record_study_review(review)
    assert recorded["ok"], recorded
    assert recorded["data"]["interpretation_result_digest"] == result["result"]["digest"]
    closed = api.close_study_run(scope | {"review_id": review["review_id"]})
    assert closed["ok"], closed
    assert closed["data"]["view"]["run"]["state"] == "CLOSED"
    assert closed["data"]["view"]["verification_scope"] == (
        "reproduced_technical_and_lifecycle_not_source_approval"
    )
    assert api.get_study_evidence(scope) == committed
    assert api.get_study_interpretation(scope) == started


@pytest.mark.parametrize(
    ("mutation", "reason"),
    [
        ("number", "claims_differ_from_evidence"),
        ("omitted", "claims_differ_from_evidence"),
        ("omit_other_cohorts", "claims_differ_from_evidence"),
        ("missing_label", "invalid_model_response"),
        ("type", "claims_differ_from_evidence"),
        ("caveat", "claims_differ_from_evidence"),
        ("caveat_type", "claims_differ_from_evidence"),
        ("conclusion", "endpoint_vs_window_differs_from_evidence"),
        ("extra", "invalid_model_response"),
    ],
)
def test_technical_interpretation_rejects_changed_claims(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mutation: str, reason: str
) -> None:
    def generate(raw: bytes) -> bytes:
        answer = _valid_reply(raw)
        measurements = answer["measurements"]
        if mutation == "number":
            measurements["all:5:completed"] += 1
        elif mutation == "omitted":
            del measurements["all:5:endpoint_positive"]
        elif mutation == "omit_other_cohorts":
            answer["measurements"] = {
                key: value for key, value in measurements.items() if key.startswith("all:")
            }
        elif mutation == "missing_label":
            del answer["endpoint_vs_window"]
        elif mutation == "type":
            measurements["all:5:completed"] = float(measurements["all:5:completed"])
        elif mutation == "caveat":
            answer["caveats"].pop()
        elif mutation == "caveat_type":
            answer["caveats"][0] = False
        elif mutation == "conclusion":
            answer["endpoint_vs_window"] = "equal"
        else:
            answer["extra"] = "Unsupported claim."
        return _response(answer)

    api, scope, _ = _technical_run(tmp_path, monkeypatch, generate)
    committed = api.commit_study_evidence(scope)
    assert committed["ok"], committed
    started = api.start_study_interpretation(scope | {"attempt_id": str(uuid4())})
    assert started["ok"], started
    result = started["data"]
    assert (result["state"], result["reason"], result["interpretation"]) == (
        "rejected",
        reason,
        None,
    )


def test_technical_interpretation_without_completed_windows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def generate(raw: bytes) -> bytes:
        return _response({**_valid_reply(raw), "endpoint_vs_window": "unavailable"})

    api, scope, _ = _technical_run(tmp_path, monkeypatch, generate, bb_multiplier=2)
    committed = api.commit_study_evidence(scope)
    assert committed["ok"], committed
    started = api.start_study_interpretation(scope | {"attempt_id": str(uuid4())})
    assert started["ok"], started
    assert started["data"]["state"] == "verified"
    assert started["data"]["interpretation"]["endpoint_vs_window"] == "unavailable"


def test_technical_interpretation_with_equal_counts_on_completed_horizons(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def generate(raw: bytes) -> bytes:
        reply = _valid_reply(raw)
        assert reply["measurements"]["all:1:completed"] == 3
        assert reply["measurements"]["all:10:completed"] == 0
        return _response({**reply, "endpoint_vs_window": "equal"})

    base = replace(technical_config(), split=date(2026, 1, 7), as_of=date(2026, 1, 9))
    api, scope, _ = _technical_run(tmp_path, monkeypatch, generate, base_config=base)
    committed = api.commit_study_evidence(scope)
    assert committed["ok"], committed
    started = api.start_study_interpretation(scope | {"attempt_id": str(uuid4())})
    assert started["ok"], started
    assert started["data"]["state"] == "verified"
    assert started["data"]["interpretation"]["endpoint_vs_window"] == "equal"


@pytest.mark.parametrize(("descriptive", "horizons"), [(False, (1, 3, 5, 10)), (True, (1, 3, 5))])
def test_technical_runs_outside_evidence_scope_cannot_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, descriptive: bool, horizons: tuple[int, ...]
) -> None:
    def unexpected_generate(_raw: bytes) -> bytes:
        pytest.fail("An uncommitted run cannot generate an interpretation.")

    api, scope, _ = _technical_run(
        tmp_path, monkeypatch, unexpected_generate, descriptive=descriptive, horizons=horizons
    )
    assert api.get_study_evidence(scope) == {"ok": True, "data": None}
    assert api.commit_study_evidence(scope)["error"]["code"] == "invalid_request"
    started = api.start_study_interpretation(scope | {"attempt_id": str(uuid4())})
    assert started["error"]["code"] == "invalid_request"
