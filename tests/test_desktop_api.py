"""The native bridge exercises stored research without network or server databases."""

import json
import socket
import sqlite3
from base64 import b64encode
from collections.abc import Callable
from dataclasses import asdict, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest

from harns.application.acquisition import acquire
from harns.application.context_selection import build_context_selection
from harns.application.fx_stock_requests import FxStockRequest
from harns.application.lifecycle import HarnessPolicy, HarnessRun
from harns.application.snapshots import canonical_json
from harns.application.technical_requests import TechnicalRequest
from harns.application.weekday_requests import WeekdayRequest
from harns.application.windows_study_runtime import one_shot_model_profile
from harns.data.providers import ProviderError
from harns.interfaces import desktop_api
from harns.interfaces import study_evidence as composition
from harns.interfaces.cli import main
from harns.interfaces.desktop_api import DesktopAPI
from harns.storage.sqlite_connection import connect
from harns.storage.sqlite_lifecycle import SQLiteLifecycleStore
from harns.storage.sqlite_research import SQLiteResearchStore
from tests.test_acquisition import Simulator, setup
from tests.test_context_selection import config as selection_config
from tests.test_context_selection import source_index as selection_index
from tests.test_disclosure_research import inputs as disclosure_inputs
from tests.test_fx_stock_research import inputs as fx_stock_inputs
from tests.test_kap import document as kap_document
from tests.test_study_interpretation import _response, _valid_reply
from tests.test_technical_requests import config as technical_config
from tests.test_weekday_research import inputs


@pytest.fixture(autouse=True)
def forbid_network_acquisition(monkeypatch: pytest.MonkeyPatch) -> None:
    def forbidden(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("unexpected market data acquisition")

    monkeypatch.setattr(desktop_api, "acquire_selected_price", forbidden)


@pytest.mark.parametrize(
    "descriptive, message",
    [
        (
            False,
            "Strict disclosure studies cannot use assumed clocks. "
            "Clear the assumptions or allow descriptive analysis.",
        ),
        (
            True,
            "Descriptive disclosure studies require clock assumptions. "
            "Set the timezone and both close times or switch to strict mode.",
        ),
    ],
)
def test_prepare_disclosure_study_reports_clock_mode_mismatch(
    tmp_path: Path, descriptive: bool, message: str
) -> None:
    _, _, ids, refs, config, assumptions = disclosure_inputs(tmp_path / "artifacts")
    payload = {
        "submission_id": str(uuid4()),
        "kind": "disclosure-reaction",
        "request": {
            "snapshot_ids": list(map(str, ids)),
            "disclosure_refs": [asdict(ref) for ref in refs],
            "issuer_evidence": [],
            "parameters": {
                "as_of": config.as_of.isoformat(),
                "assumptions": None if descriptive else assumptions.to_dict(),
                "compare_issuer_periods": False,
            },
            "descriptive": descriptive,
        },
        "origin": None,
    }
    assert DesktopAPI(tmp_path).prepare_study_operation(payload) == {
        "ok": False,
        "error": {"code": "study_mode_mismatch", "message": message},
    }


@pytest.mark.parametrize(
    "mismatch, message",
    [
        (
            "strict clocks",
            "Set both assumed close times for descriptive mode or clear them for strict mode.",
        ),
        (
            "descriptive clocks",
            "Set both assumed close times for descriptive mode or clear them for strict mode.",
        ),
        (
            "macro context",
            "The selected FX context uses descriptive mode. "
            "Select a strict FX context or allow descriptive analysis.",
        ),
        (
            "observed context",
            "The selected observed context uses strict mode. "
            "Select a descriptive observed context or switch to strict mode.",
        ),
    ],
)
def test_prepare_fx_stock_study_reports_mode_mismatch(
    tmp_path: Path, mismatch: str, message: str
) -> None:
    artifacts, _, snapshot, fx_ref, config = fx_stock_inputs(tmp_path / "artifacts")
    api = DesktopAPI(tmp_path)
    SQLiteResearchStore(tmp_path / "harns.sqlite").publish(snapshot)
    request = FxStockRequest(snapshot.snapshot_id, fx_ref, None, None, config, True).to_dict()
    if mismatch in {"strict clocks", "macro context"}:
        request["descriptive"] = False
    if mismatch in {"descriptive clocks", "macro context"}:
        request["parameters"]["assumed_full_close_time"] = None
    if mismatch == "macro context":
        request["parameters"]["assumed_half_close_time"] = None
    if mismatch == "observed context":
        selection = build_context_selection(
            selection_index(artifacts), replace(selection_config(), as_of=config.as_of), artifacts
        )
        request["context_selection"] = asdict(selection.report)
    result = api.prepare_study_operation(
        {"submission_id": str(uuid4()), "kind": "fx-stock", "request": request, "origin": None}
    )
    assert result == {"ok": False, "error": {"code": "study_mode_mismatch", "message": message}}


def test_prepare_study_operation_keeps_generic_error_for_an_invalid_payload(tmp_path: Path) -> None:
    assert DesktopAPI(tmp_path).prepare_study_operation({}) == {
        "ok": False,
        "error": {
            "code": "invalid_request",
            "message": "The request or retained record is invalid. "
            "Check the selected source and parameters.",
        },
    }


def test_disclosure_catalog_admits_retained_inputs_and_reopens_verified_report(
    tmp_path: Path,
) -> None:
    _, memory, ids, refs, config, assumptions = disclosure_inputs(tmp_path / "artifacts")
    api = DesktopAPI(tmp_path)
    repository = SQLiteResearchStore(tmp_path / "harns.sqlite")
    for identity in ids:
        repository.publish(memory.get_snapshot(identity))
    raw = b64encode(kap_document().replace(b"04.08.2026", b"07.01.2026")).decode()
    invalid = api.import_disclosure_input({"disclosure_id": 999, "content_base64": raw})
    assert invalid["ok"] is False
    record = api.import_disclosure_input({"disclosure_id": 123, "content_base64": raw})["data"]
    assert record["disclosure_id"] == 123
    assert record["published_at"] is None
    assert record["reported_local_time"].startswith("2026-01-07")
    ref = {"ref": asdict(refs[0])}
    registration = api.verify_disclosure_input(ref)
    assert registration["ok"] and registration == api.verify_disclosure_input(ref)
    assert len(DesktopAPI(tmp_path).get_disclosure_catalog()["data"]["records"]) == 2
    request = {
        "snapshot_ids": list(map(str, ids)),
        "disclosure_refs": [ref["ref"]],
        "issuer_evidence": [],
        "parameters": {
            "as_of": config.as_of.isoformat(),
            "assumptions": assumptions.to_dict(),
            "compare_issuer_periods": False,
        },
        "descriptive": True,
    }
    first = api.start_disclosure_reaction({"attempt_id": str(uuid4()), "request": request})
    assert first["ok"], first
    data = first["data"]
    assert "Quarterly disclosure and price reaction" in data["report_html"]
    assert "incomplete_horizon" in data["report_html"]
    assert "Quarterly margin and leverage claims are unavailable" in data["report_html"]
    run_id = data["view"]["run"]["run_id"]
    reopened = DesktopAPI(tmp_path)
    assert reopened.inspect_run(run_id)["data"]["report_html"] == data["report_html"]
    assert reopened.get_disclosure_catalog()["data"]["bundles"][0]["request"] == request
    assert reopened.get_workspace()["data"]["runs"][0]["kind"] == "disclosure-reaction"
    (tmp_path / "artifacts" / data["view"]["source_run"]["report"]["key"]).unlink()
    assert reopened.inspect_run(run_id)["ok"] is False
    workspace = reopened.get_workspace()["data"]
    assert workspace["studies"] == [] and len(workspace["snapshots"]) == 4


def test_fx_stock_desktop_filters_late_context_and_reopens_same_operation(tmp_path: Path) -> None:
    _, _, snapshot, fx_ref, config = fx_stock_inputs(tmp_path / "artifacts")
    api = DesktopAPI(tmp_path)
    SQLiteResearchStore(tmp_path / "harns.sqlite").publish(snapshot)
    fx = api.register_research_context({"kind": "macro_context", "reference": asdict(fx_ref)})
    assert fx["ok"] and fx["data"]["as_of"] == config.as_of.isoformat()
    releases = []
    for suffix, publication, body in (
        ("before", "2026-09-11T15:00:00+00:00", b"Rate context with stock & FX observations."),
        (
            "counterclaim",
            "2026-09-11T15:30:00+00:00",
            b"Rate context disagrees with the other source.",
        ),
        ("later", "2026-09-11T17:00:00+00:00", b"Rate text beyond cutoff. Never include."),
    ):
        payload = {
            "content_base64": b64encode(body).decode(),
            "retrieved_at": "2026-09-12T15:00:00+00:00",
            "source": {
                "kind": "news",
                "title": f"Fixture {suffix}",
                "source_url": f"https://example.org/{suffix}",
                "declared_publication_at": publication,
                "speaker": None,
                "channel": None,
                "media_duration_seconds": None,
            },
        }
        assert api.import_observed_context(payload | {"approval_status": "approved"})["ok"] is False
        imported = api.import_observed_context(payload)
        assert imported["ok"] and imported["data"]["approval_status"] == "unverified"
        releases.append(
            {
                "manifest_ref": imported["data"]["reference"],
                "assumed_available_at": publication,
            }
        )
    selected = api.select_observed_context(
        {
            "sources": releases,
            "as_of": config.as_of.isoformat(),
            "terms": ["rate"],
            "max_items": 5,
            "max_text_bytes": 4096,
            "descriptive_observed": True,
        }
    )
    assert selected["ok"] and selected["data"]["selected_count"] == 2
    assert selected["data"]["excluded_source_count"] == 1
    assert "Never include" not in json.dumps(api.get_research_context_catalog())
    request = {
        "snapshot_id": str(snapshot.snapshot_id),
        "macro_context": asdict(fx_ref),
        "macro_bundle": None,
        "context_selection": selected["data"]["reference"],
        "parameters": {
            "start": config.start.isoformat(),
            "as_of": config.as_of.isoformat(),
            "currency": "USD",
            "minimum_pairs": 2,
            "assumed_full_close_time": "18:00:00",
            "assumed_half_close_time": "13:00:00",
        },
        "descriptive": True,
    }
    payload = {"attempt_id": str(uuid4()), "request": request}
    first = api.start_fx_stock(payload)
    assert first["ok"], first
    data = first["data"]
    assert data["view"]["result"]["measurements"]["pair_count"] == 3
    assert "stock &amp; FX observations" in data["report_html"]
    assert "disagrees with the other source" in data["report_html"]
    assert "Never include" not in data["report_html"]
    assert "assumed_availability_after_cutoff" in data["report_html"]
    opened = DesktopAPI(tmp_path)
    assert opened.start_fx_stock(payload) == first
    assert opened.get_workspace()["data"]["runs"][0]["kind"] == "fx-stock"


def test_committed_fx_evidence_is_reproducible_and_does_not_change_the_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def offline(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("offline research tried to connect to a model or data service")

    monkeypatch.setattr(socket, "getaddrinfo", offline)
    monkeypatch.setattr(socket.socket, "connect", offline)
    monkeypatch.setattr(composition, "sys", SimpleNamespace(platform="win32"))
    _, _, snapshot, fx_ref, config = fx_stock_inputs(tmp_path / "artifacts")
    api = DesktopAPI(tmp_path, allow_environment_remote=False)
    SQLiteResearchStore(tmp_path / "harns.sqlite").publish(snapshot)
    run = api.start_fx_stock(
        {
            "attempt_id": str(uuid4()),
            "request": FxStockRequest(
                snapshot.snapshot_id, fx_ref, None, None, config, True
            ).to_dict(),
        }
    )
    assert run["ok"], run
    run_id = run["data"]["view"]["run"]["run_id"]
    request = {"run_id": run_id}
    assert api.get_study_evidence(request) == {"ok": True, "data": None}
    assert api.verify_study_claims(request | {"proposal": {}})["ok"] is False
    assert api.commit_study_evidence(request | {"policy_id": "caller"})["ok"] is False
    committed = api.commit_study_evidence(request)
    assert committed["ok"], committed
    unavailable = api.start_study_interpretation(request | {"attempt_id": str(uuid4())})
    assert unavailable["ok"] and unavailable["data"]["state"] == "runtime_failed"
    assert unavailable["data"]["reason"] == "model_unavailable"
    api._close()
    proposal = committed["data"]["bundle"]["proposal"]
    reopened = DesktopAPI(tmp_path, allow_environment_remote=False)
    assert reopened.commit_study_evidence(request) == committed
    assert reopened.get_study_interpretation(request) == unavailable
    retained = set((tmp_path / "artifacts").iterdir())
    assert reopened.get_study_evidence(request) == committed
    assert reopened.verify_study_claims(request | {"proposal": proposal})["ok"]
    tampered = proposal | {
        "claims": [{**proposal["claims"][0], "value": "999"}, *proposal["claims"][1:]]
    }
    assert reopened.verify_study_claims(request | {"proposal": tampered})["ok"] is False
    assert set((tmp_path / "artifacts").iterdir()) == retained
    assert reopened.inspect_run(run_id)["data"]["view"] == run["data"]["view"]
    (tmp_path / "artifacts" / committed["data"]["binding"]["evidence"]["key"]).unlink()
    assert reopened.get_study_evidence(request)["ok"] is False
    assert reopened.verify_study_claims(request | {"proposal": proposal})["ok"] is False
    reopened._close()


@pytest.mark.parametrize("profile", ["mlx", "windows_one_shot"])
def test_native_interpretation_reads_the_latest_attempt_without_running_the_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, profile: str
) -> None:
    executed: list[bytes] = []
    second_attempt = {"attempt_id": str(uuid4())}

    def generate(request: bytes) -> bytes:
        executed.append(request)
        if len(executed) == 1:
            concurrent = api.start_study_interpretation(report_request | second_attempt)
            assert concurrent["error"]["code"] == "interpretation_in_progress"
            return _response(_valid_reply(request))
        return canonical_json({"text": "Unverified model text", "finish_reason": "stop"})

    monkeypatch.setattr(composition, "sys", SimpleNamespace(platform="darwin"))
    monkeypatch.setattr(desktop_api, "run_interpretation_model", generate)
    _, _, snapshot, fx_ref, config = fx_stock_inputs(tmp_path / "artifacts")
    api = DesktopAPI(tmp_path)
    if profile == "windows_one_shot":
        api._study_interpretation.profile = one_shot_model_profile()
    SQLiteResearchStore(tmp_path / "harns.sqlite").publish(snapshot)
    run = api.start_fx_stock(
        {
            "attempt_id": str(uuid4()),
            "request": FxStockRequest(
                snapshot.snapshot_id, fx_ref, None, None, config, True
            ).to_dict(),
        }
    )
    assert run["ok"], run
    run_id = run["data"]["view"]["run"]["run_id"]
    report_request = {"run_id": run_id}
    first_attempt = report_request | {"attempt_id": str(uuid4())}
    assert api.get_study_interpretation(report_request) == {"ok": True, "data": None}
    assert api.start_study_interpretation(first_attempt)["ok"] is False
    assert api.commit_study_evidence(report_request)["ok"]
    assert api.start_study_interpretation(first_attempt | {"role": "human"})["ok"] is False
    assert (
        api.get_study_interpretation(report_request | {"attempt_id": str(uuid4())})["ok"] is False
    )
    assert not executed

    first = api.start_study_interpretation(first_attempt)
    assert first["ok"] and first["data"]["state"] == "verified"
    assert DesktopAPI(tmp_path).get_study_interpretation(report_request) == first
    assert api.start_study_interpretation(first_attempt) == first
    assert len(executed) == 1

    latest = api.start_study_interpretation(report_request | second_attempt)
    assert latest["ok"] and latest["data"]["state"] == "rejected"
    assert "Unverified model text" not in json.dumps(latest)
    reopened = DesktopAPI(tmp_path)
    assert reopened.get_study_interpretation(report_request) == latest
    assert reopened.get_study_interpretation({"run_id": str(uuid4())}) == {"ok": True, "data": None}
    assert reopened.start_study_interpretation(first_attempt) == first
    assert len(executed) == 2
    assert reopened.inspect_run(run_id)["data"]["view"] == run["data"]["view"]


def test_review_requires_native_auth_and_preserves_the_measured_result(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    reasons: list[str] = []
    authorized = False
    account = "reviewer (macOS UID 501)"
    during_auth: Callable[[], None] | None = None

    def authenticate(reason: str) -> str | None:
        reasons.append(reason)
        if during_auth is not None:
            during_auth()
        return account if authorized else None

    monkeypatch.setattr(composition, "sys", SimpleNamespace(platform="darwin"))
    monkeypatch.setattr(
        desktop_api, "run_interpretation_model", lambda raw: _response(_valid_reply(raw))
    )
    _, _, snapshot, fx_ref, config = fx_stock_inputs(tmp_path / "artifacts")
    api = DesktopAPI(tmp_path, authenticate_review=authenticate)
    database = tmp_path / "harns.sqlite"
    SQLiteResearchStore(database).publish(snapshot)
    run = api.start_fx_stock(
        {
            "attempt_id": str(uuid4()),
            "request": FxStockRequest(
                snapshot.snapshot_id, fx_ref, None, None, config, True
            ).to_dict(),
        }
    )
    assert run["ok"], run
    run_scope = {"run_id": run["data"]["view"]["run"]["run_id"]}
    assert api.commit_study_evidence(run_scope)["ok"]
    attempt_scope = run_scope | {"attempt_id": str(uuid4())}
    review = attempt_scope | {
        "review_id": str(uuid4()),
        "previous_review_id": None,
        "disposition": "REJECT",
        "note": "  Insufficient context.  ",
    }
    assert api.get_study_reviews(run_scope)["data"] == {"can_record": True, "reviews": []}
    assert api.record_study_review(review)["error"]["code"] == "invalid_request"
    assert (
        api.record_study_review(review | {"reviewer": "forged"})["error"]["code"]
        == "invalid_request"
    )
    assert not reasons
    interpretation = api.start_study_interpretation(attempt_scope)
    assert interpretation["data"]["state"] == "verified"
    original = api.inspect_run(run_scope["run_id"])
    assert (
        DesktopAPI(tmp_path).record_study_review(review)["error"]["code"]
        == "review_authentication_required"
    )
    assert not reasons
    assert api.record_study_review(review)["error"]["code"] == "review_authentication_required"
    assert len(reasons) == 1
    assert api.get_study_reviews(run_scope)["data"]["reviews"] == []

    authorized = True
    first = api.record_study_review(review)
    record = first["data"]
    assert record["reviewer"] == "reviewer (macOS UID 501)"
    assert record["note"] == "Insufficient context."
    assert record["interpretation_result_digest"] == interpretation["data"]["result"]["digest"]
    assert api.record_study_review(review) == first
    assert api.record_study_review(review | {"note": "Changed"})["error"]["code"] == "conflict"
    second = review | {"review_id": str(uuid4()), "disposition": "REQUEST_MORE_ANALYSIS"}
    assert api.record_study_review(second)["error"]["code"] == "review_history_conflict"
    assert len(reasons) == 2
    second_result = api.record_study_review(second | {"previous_review_id": record["review_id"]})
    assert second_result["ok"], second_result

    reopened = DesktopAPI(tmp_path)
    assert reopened.get_study_reviews(run_scope)["data"] == {
        "can_record": False,
        "reviews": [second_result["data"], record],
    }
    assert reopened.inspect_run(run_scope["run_id"]) == original
    for mutation in (
        "UPDATE study_reviews SET note = 'rewrite'",
        "DELETE FROM study_reviews",
        "INSERT OR REPLACE INTO study_reviews SELECT * FROM study_reviews",
    ):
        with (
            pytest.raises(sqlite3.IntegrityError, match="immutable"),
            connect(database, write=True) as transaction,
        ):
            transaction.execute(mutation)

    closing = run_scope | {"review_id": second["review_id"]}
    assert reopened.close_study_run(closing)["error"]["code"] == "review_authentication_required"
    assert (
        api.close_study_run(closing | {"actor_role": "human"})["error"]["code"] == "invalid_request"
    )
    assert (
        api.close_study_run(run_scope | {"review_id": review["review_id"]})["error"]["code"]
        == "review_history_conflict"
    )
    authorized = False
    assert api.close_study_run(closing)["error"]["code"] == "review_authentication_required"
    authorized = True
    account = "different (macOS UID 502)"
    assert api.close_study_run(closing)["error"]["code"] == "review_authentication_required"
    account = "reviewer (macOS UID 501)"

    third = second | {
        "review_id": str(uuid4()),
        "previous_review_id": second["review_id"],
        "note": "Revised note.",
    }

    def replace_review() -> None:
        writer = DesktopAPI(tmp_path, authenticate_review=lambda _reason: account)
        assert writer.record_study_review(third)["ok"]

    during_auth = replace_review
    assert api.close_study_run(closing)["error"]["code"] == "review_history_conflict"
    assert reopened.inspect_run(run_scope["run_id"]) == original
    during_auth = None
    closing = run_scope | {"review_id": third["review_id"]}
    closed = api.close_study_run(closing)
    assert closed["ok"], closed
    checked = closed["data"]
    assert checked["view"]["run"]["state"] == "CLOSED"
    assert checked["events"][:-1] == original["data"]["events"]
    event = checked["events"][-1]["command"]
    assert event["attempt_id"] == third["review_id"]
    assert event["actor_role"] == "human"
    assert checked["view"]["run"]["assessment"] == original["data"]["view"]["run"]["assessment"]
    assert checked["view"]["result"] == original["data"]["view"]["result"]
    assert checked["view"]["source_run"] == original["data"]["view"]["source_run"]
    assert reopened.get_study_interpretation(run_scope) == interpretation
    assert reopened.inspect_run(run_scope["run_id"]) == closed
    assert (
        main(["--database", str(database), "inspect-fx-stock", "--run-id", run_scope["run_id"]])
        == 0
    )
    assert json.loads(capsys.readouterr().out)["view"] == checked["view"]
    before_retry = len(reasons)
    assert api.close_study_run(closing) == closed
    assert len(reasons) == before_retry
    assert (
        api.close_study_run(run_scope | {"review_id": second["review_id"]})["error"]["code"]
        == "review_history_conflict"
    )
    assert len(reopened.get_study_reviews(run_scope)["data"]["reviews"]) == 3
    assert api.record_study_review(
        third | {"review_id": str(uuid4()), "previous_review_id": third["review_id"]}
    )["ok"]
    assert reopened.inspect_run(run_scope["run_id"]) == closed
    proof = tmp_path / "artifacts" / event["artifact"]["key"]
    proof.unlink()
    assert reopened.inspect_run(run_scope["run_id"])["ok"] is False


def test_empty_workspace_and_private_services(tmp_path: Path) -> None:
    api = DesktopAPI(tmp_path / "new-workspace")
    assert api.get_workspace() == {
        "ok": True,
        "data": {
            "snapshots": [],
            "studies": [],
            "runs": [],
            "runtime": {"local": True, "model_connected": False},
        },
    }
    assert (tmp_path / "new-workspace" / "harns.sqlite").is_file()
    assert (tmp_path / "new-workspace" / "artifacts").is_dir()
    assert {name for name in dir(api) if not name.startswith("_")} == {
        "measure_market_window",
        "replay_market_window",
        "get_workspace",
        "get_asset_catalog",
        "get_market_screener",
        "get_research_portfolio",
        "add_research_holding",
        "value_research_holding",
        "remove_research_holding",
        "set_asset_watched",
        "save_market_filter",
        "remove_market_filter",
        "get_asset_sources",
        "get_asset_history",
        "start_weekday",
        "start_technical",
        "start_catchup",
        "start_disclosure_reaction",
        "get_disclosure_catalog",
        "import_disclosure_input",
        "verify_disclosure_input",
        "retain_issuer_manifest",
        "start_fx_stock",
        "start_lead_lag_event",
        "start_pair_correlation_regime",
        "get_research_context_catalog",
        "register_research_context",
        "import_observed_context",
        "select_observed_context",
        "commit_study_evidence",
        "get_study_evidence",
        "verify_study_claims",
        "get_study_interpretation",
        "start_study_interpretation",
        "get_study_reviews",
        "record_study_review",
        "close_study_run",
        "get_chat_status",
        "get_client_config",
        "chat",
        "list_chat_conversations",
        "create_chat_conversation",
        "get_chat_conversation",
        "rename_chat_conversation",
        "set_chat_conversation_context",
        "get_chat_model_preference",
        "set_chat_model_preference",
        "start_chat_stream",
        "read_chat_stream",
        "cancel_chat_stream",
        "start_local_model",
        "get_local_model_settings",
        "install_local_model",
        "prepare_study_operation",
        "prepare_study_followup",
        "execute_study_operation",
        "get_study_operation",
        "list_study_operations",
        "cancel_study_operation",
        "capture_prices",
        "inspect_run",
        "get_measurement_catalog",
        "get_measurement_summaries",
        "review_scenario",
        "quarantine_prices",
    }
    assert all(name.startswith("_") for name in vars(api))


def weekday_payload(tmp_path: Path) -> dict[str, Any]:
    _, memory, snapshot, config = inputs(tmp_path / "artifacts")
    repository = SQLiteResearchStore(tmp_path / "harns.sqlite")
    repository.migrate()
    for record in memory.records.values():
        repository.publish(record)
    return {
        "attempt_id": str(uuid4()),
        "request": WeekdayRequest(snapshot.snapshot_id, config, True).to_dict(),
    }


def test_real_start_retry_inspection_and_catalog(tmp_path: Path) -> None:
    payload = weekday_payload(tmp_path)
    api = DesktopAPI(tmp_path)
    first = api.start_weekday(payload)
    assert first["ok"], first
    view = first["data"]["view"]
    run_id = view["run"]["run_id"]
    assert view["result"]["measurements"]["summaries"][0]["mean_return"] == "0.0625"
    assert first["data"]["events"][-1]["after"]["state"] == "HUMAN_REVIEW_PENDING"
    assert api.inspect_run(run_id) == first
    assert "<!doctype html>" in first["data"]["report_html"].lower()
    before = sorted((tmp_path / "artifacts").iterdir())
    assert api.start_weekday(payload) == first
    assert DesktopAPI(tmp_path).inspect_run(run_id) == first
    assert sorted((tmp_path / "artifacts").iterdir()) == before
    workspace = api.get_workspace()["data"]
    assert len(workspace["snapshots"]) == len(workspace["runs"]) == 1
    assert workspace["runs"][0]["run_id"] == run_id
    assert workspace["runs"][0]["state"] == "HUMAN_REVIEW_PENDING"
    assert api.inspect_run(str(uuid4()))["error"]["code"] == "not_found"
    payload["request"]["descriptive"] = False
    assert api.start_weekday(payload)["error"]["code"] == "conflict"


def test_strict_request_returns_application_quality_block(tmp_path: Path) -> None:
    payload = weekday_payload(tmp_path)
    payload["request"]["descriptive"] = False
    response = DesktopAPI(tmp_path).start_weekday(payload)
    assert response["ok"]
    assert response["data"]["view"]["result"]["measurements"] is None
    assert response["data"]["view"]["run"]["assessment"] == "BLOCKED_BY_DATA_QUALITY"


@pytest.mark.parametrize(
    "value",
    [
        None,
        [],
        {},
        "{}",
        {"unknown": True},
        {"attempt_id": str(uuid4()), "request": {}, "role": "human"},
    ],
)
def test_invalid_start_payloads(tmp_path: Path, value: object) -> None:
    assert DesktopAPI(tmp_path).start_weekday(value)["error"]["code"] == "invalid_request"


@pytest.mark.parametrize(
    "field,value",
    [
        ("descriptive", 1),
        ("descriptive", "false"),
        ("descriptive", None),
        ("snapshot_id", "00000000-0000-0000-0000-000000000000"),
        ("snapshot_id", "not-a-uuid"),
        ("extra", True),
    ],
)
def test_invalid_weekday_request_fields(tmp_path: Path, field: str, value: object) -> None:
    payload = weekday_payload(tmp_path)
    payload["request"][field] = value
    assert DesktopAPI(tmp_path).start_weekday(payload)["error"]["code"] == "invalid_request"


@pytest.mark.parametrize("cost", ["NaN", "Infinity", "-Infinity", 1, float("nan"), None])
def test_nonfinite_or_nonstring_costs(tmp_path: Path, cost: object) -> None:
    payload = weekday_payload(tmp_path)
    payload["request"]["parameters"]["per_side_cost_bps"] = cost
    assert DesktopAPI(tmp_path).start_weekday(payload)["error"]["code"] == "invalid_request"


@pytest.mark.parametrize(
    "value", [None, 1, {}, "bad", "0" * 65537, "00000000-0000-0000-0000-000000000000"]
)
def test_invalid_inspection_identifier(tmp_path: Path, value: object) -> None:
    assert DesktopAPI(tmp_path).inspect_run(value)["error"]["code"] == "invalid_request"


def capture_payload() -> dict[str, str]:
    return {
        "attempt_id": str(uuid4()),
        "symbol": "SYN.IS",
        "start": "2026-11-01",
        "end": "2026-11-04",
    }


def patch_capture(monkeypatch: pytest.MonkeyPatch, *, rejected: bool = False) -> list[int]:
    calls = []
    registry, request = setup()

    class Prices(Simulator):
        def fetch(self, *args: Any, **kwargs: Any) -> Any:
            capture = super().fetch(*args, **kwargs)
            return replace(capture, payload=capture.payload.replace(b'"Open": 10', b'"Open": null'))

    def acquisition(symbol: str, start: Any, end: Any, *, index: bool, calendar: Any) -> Any:
        assert (symbol, start, end) == ("SYN.IS", request.start, request.end)
        assert index is False
        calls.append(1)
        result = acquire(
            registry, request, (Prices() if rejected else Simulator(),), calendar=calendar
        )
        return request.instrument_id, result

    monkeypatch.setattr(desktop_api, "acquire_selected_price", acquisition)
    return calls


@pytest.mark.parametrize("rejected", [False, True])
def test_capture_publication_retry_conflict(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, rejected: bool
) -> None:
    calls = patch_capture(monkeypatch, rejected=rejected)
    api, payload = DesktopAPI(tmp_path), capture_payload()
    response = api.capture_prices(payload)
    assert response["ok"], response
    snapshot = response["data"]["snapshot"]
    assert snapshot["rejected"] is rejected
    assert snapshot["row_count"] == (0 if rejected else 1)
    assert DesktopAPI(tmp_path).capture_prices(payload) == response
    assert len(calls) == 1
    assert api.get_workspace()["data"]["snapshots"] == [snapshot]
    for field, value in (("symbol", "OTHER.IS"), ("start", "2026-11-02"), ("end", "2026-11-05")):
        changed = payload | {field: value}
        assert api.capture_prices(changed)["error"]["code"] == "conflict"
    assert len(calls) == 1


@pytest.mark.parametrize(
    "field,value",
    [
        ("symbol", "syn.IS"),
        ("symbol", "^XU100"),
        ("symbol", "../../secret"),
        ("symbol", "A.IS"),
        ("symbol", "LONGERTHANTWELVE.IS"),
        ("start", "2026-1101"),
        ("start", "2026-11-04"),
        ("start", "2023-01-01"),
        ("end", "2026-11-01"),
        ("end", "2099-01-01"),
        ("attempt_id", "00000000-0000-0000-0000-000000000000"),
        ("attempt_id", "bad"),
        ("unknown", "value"),
        ("symbol", None),
    ],
)
def test_invalid_capture_payload(tmp_path: Path, field: str, value: object) -> None:
    payload: dict[str, object] = dict(capture_payload())
    payload[field] = value
    assert DesktopAPI(tmp_path).capture_prices(payload)["error"]["code"] == "invalid_request"


def test_bist_100_uses_index_provider_role(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    seen = []

    def unavailable(symbol: str, *args: Any, index: bool, **kwargs: Any) -> Any:
        seen.append((symbol, index))
        raise ProviderError("fixture unavailable")

    monkeypatch.setattr(desktop_api, "acquire_selected_price", unavailable)
    result = DesktopAPI(tmp_path).capture_prices(capture_payload() | {"symbol": "XU100.IS"})
    assert result["error"]["code"] == "provider_error"
    assert seen == [("XU100.IS", True)]


def test_payload_bounds_and_non_json(tmp_path: Path) -> None:
    api = DesktopAPI(tmp_path)
    for value in ({"padding": "x" * 65536}, {"bad": object()}, {1: "bad"}, {"bad": ()}):
        assert api.start_weekday(value)["error"]["code"] == "invalid_request"
        assert api.capture_prices(value)["error"]["code"] == "invalid_request"


def test_provider_and_internal_failures_are_sanitized(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = DesktopAPI(tmp_path)
    for error in (
        ProviderError("SQL SELECT password /private/path", retryable=True),
        OSError("SQL SELECT password /private/path"),
    ):

        def failed(*args: Any, failure: Exception = error, **kwargs: Any) -> Any:
            raise failure

        monkeypatch.setattr(desktop_api, "acquire_selected_price", failed)
        response = api.capture_prices(capture_payload())
        assert not response["ok"]
        assert response["error"]["code"] == (
            "provider_error" if isinstance(error, ProviderError) else "workspace_error"
        )
        assert "SELECT" not in json.dumps(response) and "/private" not in json.dumps(response)
    registry, request = setup()
    failure = acquire(registry, request, (Simulator(failure=True),), backoff=0)
    monkeypatch.setattr(desktop_api, "acquire_selected_price", lambda *a, **k: (None, failure))
    assert api.capture_prices(capture_payload())["error"]["code"] == "provider_error"
    assert api.get_workspace()["data"]["snapshots"] == []


def test_catalog_is_bounded_newest_first_and_filters_other_workflows(tmp_path: Path) -> None:
    _, _, source, _ = inputs(tmp_path / "artifacts")
    api = DesktopAPI(tmp_path)
    research = SQLiteResearchStore(tmp_path / "harns.sqlite")
    lifecycle = SQLiteLifecycleStore(tmp_path / "harns.sqlite")
    created = datetime(2026, 11, 1, tzinfo=UTC)
    expected_snapshots: list[str] = []
    expected_runs: list[str] = []
    for number in range(102):
        at = created + timedelta(seconds=number)
        details = json.loads(source.details_json) | {"fetched_at": at.isoformat()}
        snapshot = replace(
            source, snapshot_id=uuid4(), attempt_id=uuid4(), details_json=json.dumps(details)
        )
        research.publish(snapshot)
        run = HarnessRun(
            uuid4(),
            uuid4(),
            source.capture,
            HarnessPolicy("weekday_analysis", "1", True, False),
            at,
        )
        lifecycle.create(run)
        expected_snapshots.insert(0, str(snapshot.snapshot_id))
        expected_runs.insert(0, str(run.run_id))
    other = replace(
        source,
        snapshot_id=uuid4(),
        attempt_id=uuid4(),
        details_json=json.dumps(json.loads(source.details_json) | {"dataset_type": "other"}),
    )
    research.publish(other)
    lifecycle.create(
        HarnessRun(
            uuid4(),
            uuid4(),
            source.capture,
            HarnessPolicy("other", "1", True, False),
            created + timedelta(days=1),
        )
    )
    workspace = api.get_workspace()["data"]
    assert [item["snapshot_id"] for item in workspace["snapshots"]] == expected_snapshots[:100]
    assert [item["run_id"] for item in workspace["runs"]] == expected_runs[:100]


@pytest.mark.parametrize(
    "kind", ["catch-up", "weekday", "technical-events", "disclosure-reaction", "fx-stock"]
)
@pytest.mark.parametrize("descriptive", [False, True])
def test_saved_scenario_reviews_and_verified_history(
    tmp_path: Path, kind: str, descriptive: bool
) -> None:
    from tests.test_scenario_sources import source as make_source

    _, memory, source, cutoff = make_source(tmp_path / "artifacts", kind, descriptive)
    api = DesktopAPI(tmp_path)
    repository = SQLiteResearchStore(tmp_path / "harns.sqlite")
    for snapshot in memory.records.values():
        repository.publish(snapshot)
    for record in memory.runs.values():
        repository.save_run(record)
    studies = api.get_workspace()["data"]["studies"]
    assert len(studies) == 1
    assert studies[0]["run_id"] == str(source.run_id)
    assert studies[0]["kind"] == kind
    assert studies[0]["as_of"] == cutoff.isoformat()
    payload = {
        "attempt_id": str(uuid4()),
        "source_run_id": str(source.run_id),
        "kind": kind,
        "as_of": cutoff.isoformat(),
        "descriptive": descriptive,
    }
    response = api.review_scenario(payload)
    assert response["ok"], response
    data = response["data"]
    assert data["view"]["request"] == {k: v for k, v in payload.items() if k != "attempt_id"}
    assert data["view"]["result"]["workflow"]
    assert data["events"][-1]["after"]["state"] == "HUMAN_REVIEW_PENDING"
    run_id = data["view"]["run"]["run_id"]
    assert "<!doctype html>" in data["report_html"].lower()
    files = sorted((tmp_path / "artifacts").iterdir())
    assert api.review_scenario(payload) == response
    assert DesktopAPI(tmp_path).inspect_run(run_id) == response
    assert sorted((tmp_path / "artifacts").iterdir()) == files
    assert repository.get_run(source.run_id) == source
    assert api.get_workspace()["data"]["runs"][0]["kind"] == kind
    wrong = payload | {"descriptive": not descriptive}
    assert not api.review_scenario(wrong)["ok"]


@pytest.mark.parametrize(
    "value", [None, {}, [], {"kind": "shell"}, {"padding": "x" * 65536}, {"bad": object()}]
)
def test_review_and_quarantine_reject_unbounded_or_malformed_payloads(
    tmp_path: Path, value: object
) -> None:
    api = DesktopAPI(tmp_path)
    assert api.review_scenario(value)["error"]["code"] == "invalid_request"
    assert api.quarantine_prices(value)["error"]["code"] == "invalid_request"


def test_explicit_quarantine_preserves_parent_and_idempotency(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    patch_capture(monkeypatch, rejected=True)
    api = DesktopAPI(tmp_path)
    parent = api.capture_prices(capture_payload())["data"]["snapshot"]
    assert parent["quarantine_available"] and parent["rejected"]
    assert any(d["code"] == "missing_ohlc" for d in parent["diagnostics"])
    assert len(api.get_workspace()["data"]["snapshots"]) == 1
    payload = {"attempt_id": str(uuid4()), "snapshot_id": parent["snapshot_id"]}
    response = api.quarantine_prices(payload)
    # The all-missing fixture cannot be promoted into an invented usable series.
    assert not response["ok"]
    assert api.get_workspace()["data"]["snapshots"] == [parent]

    from tests.test_quarantine import parent_snapshot

    _, memory, rejected = parent_snapshot(tmp_path / "artifacts")
    repository = SQLiteResearchStore(tmp_path / "harns.sqlite")
    for snapshot in memory.records.values():
        repository.publish(snapshot)
    payload = {"attempt_id": str(uuid4()), "snapshot_id": str(rejected.snapshot_id)}
    response = api.quarantine_prices(payload)
    assert response["ok"], response
    child = response["data"]["snapshot"]
    assert child["parent_snapshot_id"] == str(rejected.snapshot_id)
    assert not child["rejected"] and not child["quarantine_available"]
    assert any(item["code"] == "missing_ohlc_quarantined" for item in child["diagnostics"])
    assert DesktopAPI(tmp_path).quarantine_prices(payload) == response
    assert repository.get_snapshot(rejected.snapshot_id) == rejected
    assert not api.quarantine_prices(payload | {"snapshot_id": child["snapshot_id"]})["ok"]


def test_report_escapes_source_text_and_unsupported_runs_are_not_dispatched(tmp_path: Path) -> None:
    from harns.interfaces.desktop_reports import render_scenario_report

    html = render_scenario_report(
        {
            "request": {"kind": "<script>x</script>", "source_run_id": "source", "as_of": "date"},
            "run": {"run_id": "id", "state": "FAILED", "assessment": None},
            "verification_scope": "diagnostics",
            "result": None,
            "transcript": {"error": "<script>private</script>"},
        }
    )
    assert "<script>" not in html and "&lt;script&gt;" in html
    api = DesktopAPI(tmp_path)
    lifecycle = SQLiteLifecycleStore(tmp_path / "harns.sqlite")
    _, _, source, _ = inputs(tmp_path / "artifacts")
    run = HarnessRun(
        uuid4(),
        uuid4(),
        source.capture,
        HarnessPolicy("shell", "1", True, False),
        datetime.now(UTC),
    )
    lifecycle.create(run)
    assert api.inspect_run(str(run.run_id))["error"]["code"] == "invalid_request"
    assert api.inspect_run(str(uuid4()))["error"]["code"] == "not_found"


@pytest.mark.parametrize(
    "field,value",
    [
        ("descriptive", "false"),
        ("descriptive", 1),
        ("kind", "shell"),
        ("source_run_id", "00000000-0000-0000-0000-000000000000"),
        ("attempt_id", "bad"),
        ("as_of", "not-a-date"),
        ("role", "human"),
    ],
)
def test_invalid_review_fields_do_not_create_a_run(
    tmp_path: Path, field: str, value: object
) -> None:
    api = DesktopAPI(tmp_path)
    payload = {
        "attempt_id": str(uuid4()),
        "source_run_id": str(uuid4()),
        "kind": "weekday",
        "as_of": "2026-09-10",
        "descriptive": True,
    }
    assert api.review_scenario(payload | {field: value})["error"]["code"] == "invalid_request"
    assert api.get_workspace()["data"]["runs"] == []


def test_failed_reproduction_does_not_present_unverified_source_measurements(
    tmp_path: Path,
) -> None:
    from harns.application.snapshots import canonical_json
    from tests.test_scenario_sources import source as make_source

    store, memory, source, cutoff = make_source(tmp_path / "artifacts", "weekday", True)
    api = DesktopAPI(tmp_path)
    repository = SQLiteResearchStore(tmp_path / "harns.sqlite")
    for snapshot in memory.records.values():
        repository.publish(snapshot)
    report = json.loads(store.read(source.report))
    report["warnings"].append("UNVERIFIED_SOURCE_TEXT")
    forged = replace(source, report=store.put(canonical_json(report)))
    repository.save_run(forged)
    payload = {
        "attempt_id": str(uuid4()),
        "source_run_id": str(source.run_id),
        "kind": "weekday",
        "as_of": cutoff.isoformat(),
        "descriptive": True,
    }
    response = api.review_scenario(payload)
    assert response["ok"], response
    assert response["data"]["view"]["run"]["state"] == "FAILED"
    assert response["data"]["view"]["result"] is None
    assert "UNVERIFIED_SOURCE_TEXT" not in json.dumps(response)
    assert response["data"]["events"][-1]["command"]["target"] == "FAILED"
    assert api.inspect_run(response["data"]["view"]["run"]["run_id"]) == response


def test_study_catalog_bounds_and_unsupported_contracts(tmp_path: Path) -> None:
    from harns.application.snapshots import canonical_json
    from tests.test_scenario_sources import source as make_source

    store, memory, source, _ = make_source(tmp_path / "artifacts", "weekday", True)
    api = DesktopAPI(tmp_path)
    repository = SQLiteResearchStore(tmp_path / "harns.sqlite")
    for snapshot in memory.records.values():
        repository.publish(snapshot)
    report = json.loads(store.read(source.report))
    report["workflow_version"] = "unsupported"
    repository.save_run(replace(source, report=store.put(canonical_json(report))))
    assert api.get_workspace()["data"]["studies"] == []
    expected: list[str] = []
    for _ in range(102):
        record = replace(source, run_id=uuid4(), attempt_id=uuid4())
        repository.save_run(record)
        expected.insert(0, str(record.run_id))
    assert [item["run_id"] for item in api.get_workspace()["data"]["studies"]] == expected[:100]


def test_scenario_report_bounds_preview_and_retains_full_source_values() -> None:
    from harns.interfaces.desktop_reports import render_scenario_report

    view = {
        "request": {"kind": "weekday", "source_run_id": "source", "as_of": "2026-09-10"},
        "run": {"run_id": "run", "state": "HUMAN_REVIEW_PENDING", "assessment": "INCONCLUSIVE"},
        "verification_scope": "retained reproduction",
        "transcript": None,
        "result": {
            "parameters": {"start": "2024-01-01"},
            "measurements": {
                "events": [{"event": number, "value": "<script>"} for number in range(1000)]
            },
        },
    }
    html = render_scenario_report(view)
    assert "<dl>" in html and "<table>" in html and "<details>" in html
    assert html.count("<tr>") <= 41
    assert "999" in html and "Table preview is bounded" in html
    assert "<script>" not in html and "&lt;script&gt;" in html
    view["result"] = {"oversized": "x" * (16 * 1024 * 1024 + 1)}
    with pytest.raises(ValueError, match="size limit"):
        render_scenario_report(view)


@pytest.mark.parametrize("descriptive", [False, True])
def test_technical_origination_catalog_and_read_only_inspection(
    tmp_path: Path, descriptive: bool
) -> None:
    weekday = weekday_payload(tmp_path)
    request = TechnicalRequest(
        UUID(weekday["request"]["snapshot_id"]), technical_config(), descriptive
    )
    payload: dict[str, Any] = {"attempt_id": str(uuid4()), "request": request.to_dict()}
    api = DesktopAPI(tmp_path)
    result = api.start_technical(payload)
    assert result["ok"], result
    view = result["data"]["view"]
    assert view["run"]["policy"]["name"] == "technical_analysis"
    assert view["run"]["state"] == "HUMAN_REVIEW_PENDING"
    assert view["run"]["assessment"] == (
        "INCONCLUSIVE" if descriptive else "BLOCKED_BY_DATA_QUALITY"
    )
    assert (view["result"]["measurements"] is not None) is descriptive
    assert len(result["data"]["events"]) == 11
    assert "Technical event study" in result["data"]["report_html"]
    before = sorted((tmp_path / "artifacts").iterdir())
    assert api.start_technical(payload) == result
    assert DesktopAPI(tmp_path).inspect_run(view["run"]["run_id"]) == result
    assert sorted((tmp_path / "artifacts").iterdir()) == before
    workspace = api.get_workspace()["data"]
    assert workspace["runs"][0]["kind"] == "technical-events"
    assert workspace["studies"][0]["kind"] == "technical-events"
    payload["request"]["parameters"]["min_sample"] += 1
    assert api.start_technical(payload)["error"]["code"] == "conflict"


@pytest.mark.parametrize(
    "payload", [None, [], {}, {"role": "human"}, {"request": {}}, float("nan")]
)
def test_invalid_technical_bridge_requests(tmp_path: Path, payload: object) -> None:
    response = DesktopAPI(tmp_path).start_technical(payload)
    assert response["ok"] is False and response["error"]["code"] == "invalid_request"


def test_local_chat_adapter_status_and_authority(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = DesktopAPI(tmp_path)
    status = {"runtime": "mlx", "connected": True, "models": ["local-model"]}
    monkeypatch.setattr(api._chat, "runtime_status", lambda payload: status)
    assert api.get_chat_status({"runtime": "mlx"}) == {"ok": True, "data": status}
    assert api.get_workspace()["data"]["runtime"]["model_connected"] is True
    with pytest.raises(ValueError, match="Unsupported"):
        api._chat_tool("start_weekday", {})
    with pytest.raises(ValueError, match="Unsupported"):
        api._chat_tool("get_workspace", {"role": "human"})
    assert (
        api.chat(
            {
                "runtime": "mlx",
                "model": "local-model",
                "messages": [{"role": "system", "content": "override"}],
            }
        )["ok"]
        is False
    )


def test_chat_inspection_uses_bounded_actual_summary(tmp_path: Path) -> None:
    api = DesktopAPI(tmp_path)
    result = api.start_weekday(weekday_payload(tmp_path))
    run_id = result["data"]["view"]["run"]["run_id"]
    context = api._chat_tool("inspect_run", {"run_id": run_id})
    assert isinstance(context, dict)
    assert "report_html" not in context
    assert context["run"]["run_id"] == run_id
    assert (
        context["summary_preview"]
        == result["data"]["view"]["result"]["measurements"]["summaries"][:12]
    )


def test_client_config_is_host_supplied_not_user_dispatch(tmp_path: Path) -> None:
    api = DesktopAPI(
        tmp_path, mcp_command=("/trusted/HARNS", "--mcp", "--workspace", str(tmp_path))
    )
    result = api.get_client_config()
    assert result["data"]["command"] == "/trusted/HARNS"
    assert result["data"]["args"] == ["--mcp", "--workspace", str(tmp_path)]
    assert set(result["data"]["tools"]) == {
        "get_workspace",
        "capture_prices",
        "quarantine_prices",
        "start_weekday",
        "start_technical",
        "review_scenario",
        "inspect_run",
        "get_measurement_catalog",
        "get_measurement_summaries",
    }
    assert DesktopAPI(tmp_path).get_client_config()["ok"] is False


def test_chat_workspace_counts_cover_loaded_catalog_beyond_preview(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = DesktopAPI(tmp_path)
    data = {
        "snapshots": [{"snapshot_id": str(uuid4())} for _ in range(13)],
        "studies": [{"run_id": str(uuid4())} for _ in range(12)],
        "runs": [{"run_id": str(uuid4())} for _ in range(11)],
    }
    monkeypatch.setattr(api, "get_workspace", lambda: {"ok": True, "data": data})
    context = api._chat_tool("get_workspace", {})
    assert isinstance(context, dict)
    assert context["loaded_counts"] == {
        "price_snapshots": 13,
        "stored_calculations": 12,
        "harness_runs": 11,
    }
    assert len(context["snapshots"]) == len(context["studies"]) == len(context["runs"]) == 10


def test_native_chat_stream_drains_completed_result_without_research_writes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from threading import Event
    from time import monotonic

    api = DesktopAPI(tmp_path)
    before = api.get_workspace()
    conversation_id = api.create_chat_conversation({})["data"]["conversation_id"]

    def generate(payload: object, **kwargs: Any) -> dict[str, object]:
        kwargs["emit"]({"type": "delta", "text": "hello"})
        return {"message": "hello", "unverified": True}

    monkeypatch.setattr(api._chat, "chat", generate)
    started = api.start_chat_stream(
        {
            "conversation_id": conversation_id,
            "request": {"runtime": "mlx", "model": "local", "prompt": "Question"},
        }
    )
    assert started["ok"], started
    identity = started["data"]["stream_id"]
    events = []
    deadline = monotonic() + 2
    while monotonic() < deadline:
        result = api.read_chat_stream({"stream_id": identity})
        assert result["ok"]
        events.extend(result["data"]["events"])
        if not result["data"]["active"]:
            break
        Event().wait(0.005)
    assert events[-1] == {"type": "done", "result": {"message": "hello", "unverified": True}}
    assert api.read_chat_stream({"stream_id": str(uuid4())})["ok"] is False
    assert api.cancel_chat_stream({"stream_id": identity, "role": "human"})["ok"] is False
    assert api.get_workspace() == before
    api._chat_sessions.close()


@pytest.mark.parametrize(
    "question",
    [
        "SYN 01.01.2024 toplam getiri ve maksimum düşüş nedir?",
        "How did SYN perform and what was its maximum drawdown?",
    ],
)
def test_plain_chat_does_not_dispatch_research_without_a_tool_call(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, question: str
) -> None:
    api = DesktopAPI(tmp_path)
    before = api.get_workspace()
    monkeypatch.setattr(
        api._chat,
        "runtime_status",
        lambda *args, **kwargs: {"connected": True, "models": ["local"]},
    )

    def generate(*args: Any, **kwargs: Any) -> dict[str, Any]:
        request = args[2]
        assert request["messages"][-1]["content"] == question
        return {"choices": [{"message": {"role": "assistant", "content": "Select evidence."}}]}

    monkeypatch.setattr(api._chat, "_request", generate)
    response = api.chat(
        {"runtime": "ollama", "model": "local", "messages": [{"role": "user", "content": question}]}
    )
    assert response["ok"], response
    assert response["data"]["tool_calls"] == []
    assert api.get_workspace()["data"]["runs"] == before["data"]["runs"]


@pytest.mark.parametrize(
    "payload",
    [
        None,
        {},
        {"stream_id": "not-an-id"},
        {"stream_id": str(uuid4()), "request": {}, "role": "system"},
    ],
)
def test_native_stream_rejects_invalid_start(tmp_path: Path, payload: object) -> None:
    assert DesktopAPI(tmp_path).start_chat_stream(payload)["ok"] is False
