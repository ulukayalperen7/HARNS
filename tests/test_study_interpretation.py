"""A local model can publish only the permitted interpretation of approved evidence."""

import json
import sqlite3
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from threading import Event
from typing import Any
from uuid import UUID, uuid4

import pytest

from harns.application.fx_stock_analysis import inspect_fx_stock_analysis, start_fx_stock_analysis
from harns.application.fx_stock_requests import FxStockRequest
from harns.application.local_model_install import LocalModelError
from harns.application.local_runtime import interpretation_model_profile
from harns.application.snapshots import canonical_json
from harns.application.study_evidence import StudyEvidence
from harns.application.study_interpretation import StudyInterpretation
from harns.application.verification import artifact_ref
from harns.storage.artifacts import ArtifactError, LocalArtifacts
from harns.storage.sqlite_connection import connect, migrate
from harns.storage.sqlite_lifecycle import SQLiteLifecycleStore
from harns.storage.sqlite_study_evidence import SQLiteStudyEvidence
from harns.storage.sqlite_study_interpretations import SQLiteStudyInterpretations
from tests.test_evidence_verification import retained_fx


def _valid_reply(request: bytes) -> dict[str, Any]:
    payload = json.loads(request)
    provided = json.loads(payload["messages"][1]["content"])
    coefficient = provided["measurements"].get("pearson_correlation")
    direction = "unavailable"
    if coefficient is not None:
        value = Decimal(coefficient)
        direction = "positive" if value > 0 else "negative" if value < 0 else "zero"
    return {**provided, "direction": direction}


def _response(reply: object, finish_reason: str = "stop") -> bytes:
    return canonical_json({"text": canonical_json(reply).decode(), "finish_reason": finish_reason})


def _service(
    tmp_path: Path,
    generate: Callable[[bytes], bytes],
    *,
    committed: bool = True,
    require_more_pairs: bool = False,
) -> tuple[StudyInterpretation, UUID]:
    view, _, artifacts, research, _, calendar = retained_fx(tmp_path)
    path = tmp_path / "harns.sqlite"
    migrate(path)
    lifecycle = SQLiteLifecycleStore(path)
    request = FxStockRequest.from_dict(view["request"])
    if require_more_pairs:
        request = replace(request, config=replace(request.config, minimum_pairs=10))
    run = start_fx_stock_analysis(
        uuid4(), request, artifacts, research, lifecycle, calendar=calendar
    )
    evidence = StudyEvidence(
        artifacts,
        SQLiteStudyEvidence(path),
        lambda run_id: inspect_fx_stock_analysis(
            run_id, artifacts, research, lifecycle, calendar=calendar
        ),
    )
    if committed:
        evidence.commit(run.run_id)
    return (
        StudyInterpretation(
            evidence,
            artifacts,
            SQLiteStudyInterpretations(path),
            interpretation_model_profile(),
            generate,
        ),
        run.run_id,
    )


def test_verified_representation_and_retained_model_bytes(tmp_path: Path) -> None:
    requests = []
    responses = []

    def generate(request: bytes) -> bytes:
        requests.append(request)
        response = _response(_valid_reply(request))
        responses.append(response)
        return response

    service, run_id = _service(tmp_path, generate)
    attempt = uuid4()
    selected = deepcopy(service.evidence.get(run_id))
    assert selected is not None
    first = service.start(run_id, attempt)
    assert first["state"] == "verified"
    assert service.artifacts.read(artifact_ref(first["request"])) == requests[0]
    assert service.artifacts.read(artifact_ref(first["response"])) == responses[0]
    assert first["interpretation"]["verification"]["bundle_id"] == selected["bundle"]["bundle_id"]
    assert first["model"] == interpretation_model_profile()
    assert service.evidence.get(run_id) == selected
    assert service.start(run_id, attempt) == first
    assert service.get(run_id, attempt) == first
    assert len(requests) == 1
    with pytest.raises(ValueError, match="different study"):
        service.get(uuid4(), attempt)

    artifacts = service.artifacts
    assert isinstance(artifacts, LocalArtifacts)
    (artifacts.root / first["response"]["key"]).write_bytes(b"changed")
    with pytest.raises(ArtifactError, match="integrity"):
        service.get(run_id, attempt)


def test_compact_interpretation_keeps_and_replays_the_model_decision(tmp_path: Path) -> None:
    def generate(request: bytes) -> bytes:
        payload = json.loads(request)
        assert payload["settings"]["max_tokens"] == 80
        content = json.loads(payload["messages"][1]["content"])
        assert set(content["measurements"]) == {"pearson_correlation"}
        return _response({"direction": _valid_reply(request)["direction"]})

    original, run_id = _service(tmp_path, generate)
    service = StudyInterpretation(
        original.evidence,
        original.artifacts,
        original.repository,
        interpretation_model_profile(blended=True),
        generate,
    )
    attempt_id = uuid4()
    result = service.start(run_id, attempt_id, question="Estimate the direction.")
    assert result["state"] == "verified"
    raw = json.loads(service.artifacts.read(artifact_ref(result["response"])))
    assert set(json.loads(raw["text"])) == {"direction"}
    assert service.get(run_id, attempt_id) == result
    service.generate = lambda _: _response({"direction": "positive", "measurements": {}})
    assert service.start(run_id, uuid4())["state"] == "rejected"


@pytest.mark.parametrize(
    "change, reason",
    [
        ("measurement", "claims_differ_from_evidence"),
        ("coefficient_type", "claims_differ_from_evidence"),
        ("drop_measurement", "claims_differ_from_evidence"),
        ("omit_caveat", "claims_differ_from_evidence"),
        ("false_index", "claims_differ_from_evidence"),
        ("direction", "direction_differs_from_evidence"),
        ("unsupported_prose", "invalid_model_response"),
        ("truncated", "incomplete_generation"),
        ("malformed", "invalid_model_response"),
    ],
)
def test_invalid_model_reply_is_retained_without_approved_interpretation(
    tmp_path: Path, change: str, reason: str
) -> None:
    def generate(request: bytes) -> bytes:
        reply = _valid_reply(request)
        if change == "measurement":
            reply["measurements"]["pair_count"] += 1
        elif change == "coefficient_type":
            reply["measurements"]["pearson_correlation"] = float(
                reply["measurements"]["pearson_correlation"]
            )
        elif change == "drop_measurement":
            reply["measurements"].pop("fx_up_stock_down")
        elif change == "omit_caveat":
            reply["caveats"].pop()
        elif change == "false_index":
            reply["caveats"][0] = False
        elif change == "direction":
            reply["direction"] = "unavailable"
        elif change == "unsupported_prose":
            reply["recommendation"] = "Buy the stock"
        elif change == "truncated":
            return _response(reply, finish_reason="length")
        elif change == "malformed":
            return b'{"text":"unfinished","finish_reason":"stop"}'
        return _response(reply)

    service, run_id = _service(tmp_path, generate)
    attempt = uuid4()
    outcome = service.start(run_id, attempt)
    assert outcome["state"] == "rejected"
    assert outcome["reason"] == reason
    assert outcome["interpretation"] is None
    assert outcome["response"]["size"] > 0
    assert service.get(run_id, attempt) == outcome


def test_insufficient_pair_count_cannot_be_interpreted_as_zero(tmp_path: Path) -> None:
    def generate(request: bytes) -> bytes:
        return _response(_valid_reply(request))

    service, run_id = _service(tmp_path, generate, require_more_pairs=True)
    outcome = service.start(run_id, uuid4())
    assert outcome["state"] == "verified"
    interpretation = outcome["interpretation"]
    assert interpretation["direction"] == "unavailable"
    assert "insufficient_sample" in interpretation["verification"]["caveat_ids"]
    assert all(
        row["claim_id"] != "pearson_correlation" for row in interpretation["verification"]["claims"]
    )


def test_missing_evidence_precedes_runtime_and_failure_is_replayable(tmp_path: Path) -> None:
    requests = []

    def generate(request: bytes) -> bytes:
        requests.append(request)
        raise LocalModelError("Private local runtime path")

    service, run_id = _service(tmp_path, generate, committed=False)
    attempt = uuid4()
    with pytest.raises(ValueError, match="Commit study evidence"):
        service.start(run_id, attempt)
    assert service.get(run_id, attempt) is None
    assert not requests
    service.evidence.commit(run_id)
    outcome = service.start(run_id, attempt)
    assert outcome["state"] == "runtime_failed"
    assert "Private local runtime path" not in json.dumps(outcome)
    assert service.start(run_id, attempt) == outcome
    assert len(requests) == 1


def test_same_attempt_cannot_dispatch_twice_and_rows_are_immutable(tmp_path: Path) -> None:
    entered = Event()
    release = Event()

    def generate(request: bytes) -> bytes:
        assert not entered.is_set()
        entered.set()
        assert release.wait(30)
        return _response(_valid_reply(request))

    service, run_id = _service(tmp_path, generate)
    attempt = uuid4()
    with ThreadPoolExecutor() as pool:
        started = pool.submit(service.start, run_id, attempt)
        try:
            assert entered.wait(30)
            assert service.start(run_id, attempt)["state"] == "unresolved"
        finally:
            release.set()
        assert started.result(timeout=30)["state"] == "verified"
    for table in ("study_interpretation_attempts", "study_interpretation_results"):
        for mutation in (
            f"DELETE FROM {table}",
            f"UPDATE {table} SET attempt_id = attempt_id",
            f"INSERT OR REPLACE INTO {table} SELECT * FROM {table}",
        ):
            with (
                pytest.raises(sqlite3.IntegrityError, match="immutable"),
                connect(tmp_path / "harns.sqlite", write=True) as connection,
            ):
                connection.execute(mutation)
    saved = service.get(run_id, attempt)
    assert saved is not None
    assert saved["state"] == "verified"
