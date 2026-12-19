"""Durable native operation identities survive uncertain responses and reopen."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date
from pathlib import Path
from threading import Event
from typing import Any
from uuid import UUID, uuid4

import pytest

from harns.application import study_operations
from harns.application.lifecycle import HarnessRun
from harns.application.study_analysis import start_study_analysis
from harns.application.technical_requests import TechnicalRequest
from harns.data.bist_calendar import bist_calendar
from harns.interfaces import desktop_api
from harns.interfaces.desktop_api import DesktopAPI
from tests.test_chat_sessions import terminal
from tests.test_desktop_api import weekday_payload
from tests.test_technical_requests import config as technical_config


def registration(tmp_path: Path) -> dict[str, Any]:
    return {
        "submission_id": str(uuid4()),
        "kind": "weekday",
        "request": weekday_payload(tmp_path)["request"],
        "origin": {key: str(uuid4()) for key in ("conversation_id", "turn_id", "handoff_id")},
    }


def test_prepared_operation_reopens_without_dispatch_and_retries_one_retained_result(
    tmp_path: Path,
) -> None:
    payload = registration(tmp_path)
    api = DesktopAPI(tmp_path)
    prepared = api.prepare_study_operation(payload)
    assert prepared["ok"], prepared
    initial = prepared["data"]
    identity = initial["operation"]["operation_id"]
    assert initial["status"] == "PREPARED" and initial["report"] is None
    assert initial["operation"]["attempt_id"] != payload["submission_id"]
    assert initial["operation"]["origin"] == payload["origin"]
    assert api.get_workspace()["data"]["runs"] == []
    reopened = DesktopAPI(tmp_path)
    assert reopened.prepare_study_operation(payload)["data"]["operation"] == initial["operation"]
    assert reopened.get_study_operation({"operation_id": identity})["data"]["status"] == "PREPARED"
    result = reopened.execute_study_operation({"operation_id": identity})
    assert result["ok"], result
    report = result["data"]["report"]
    run_id = report["view"]["run"]["run_id"]
    assert result["data"]["status"] == "RETAINED"
    retry = DesktopAPI(tmp_path).execute_study_operation({"operation_id": identity})
    assert retry["data"]["report"]["view"]["run"]["run_id"] == run_id
    assert len(reopened.get_workspace()["data"]["runs"]) == 1
    cancel = reopened.cancel_study_operation({"operation_id": identity})
    assert not cancel["ok"] and "same operation" in cancel["error"]["message"].lower()
    page = reopened.list_study_operations({"offset": 0, "limit": 1})
    assert page["ok"] and page["data"]["next_offset"] is None
    assert page["data"]["operations"][0]["operation"]["operation_id"] == identity
    assert page["data"]["operations"][0]["report"] is None


def test_cancel_before_dispatch_creates_no_study_and_cannot_be_executed(tmp_path: Path) -> None:
    api = DesktopAPI(tmp_path)
    prepared = api.prepare_study_operation(registration(tmp_path))
    identity = prepared["data"]["operation"]["operation_id"]
    cancelled = api.cancel_study_operation({"operation_id": identity})
    assert cancelled["ok"]
    assert cancelled["data"]["status"] == "CANCELLED_BEFORE_DISPATCH"
    assert not api.execute_study_operation({"operation_id": identity})["ok"]
    assert api.get_workspace()["data"]["runs"] == []


@pytest.mark.parametrize("kind", ["weekday", "technical"])
def test_completed_report_reopens_with_its_pinned_calendar(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    payload = registration(tmp_path)
    if kind == "technical":
        payload["kind"] = kind
        payload["request"] = TechnicalRequest(
            UUID(payload["request"]["snapshot_id"]), technical_config(), True
        ).to_dict()
    api = DesktopAPI(tmp_path)
    prepared = api.prepare_study_operation(payload)
    assert prepared["ok"], prepared
    identity = {"operation_id": prepared["data"]["operation"]["operation_id"]}
    completed = api.execute_study_operation(identity)
    assert completed["ok"], completed
    report = completed["data"]["report"]
    pinned_calendar = report["view"]["result"]["calendar"]
    run_id = report["view"]["run"]["run_id"]
    files = set((tmp_path / "artifacts").iterdir())

    current = bist_calendar()
    revised = replace(
        current,
        calendar_id="bist-revised",
        closed_days=current.closed_days | {date(2026, 1, 7)},
    )
    monkeypatch.setattr(desktop_api, "bist_calendar", lambda: revised)
    reopened = DesktopAPI(tmp_path)
    assert reopened.get_study_operation(identity) == completed
    assert reopened.inspect_run(run_id) == {"ok": True, "data": report}
    assert set((tmp_path / "artifacts").iterdir()) == files

    (tmp_path / "artifacts" / pinned_calendar["artifact"]["key"]).write_bytes(b"corrupt")
    assert not reopened.inspect_run(run_id)["ok"]
    assert reopened.get_study_operation(identity)["data"]["status"] == "UNVERIFIED"


def test_stopping_text_does_not_cancel_a_dispatched_financial_operation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = DesktopAPI(tmp_path)
    prepared = api.prepare_study_operation(registration(tmp_path))
    operation_id = prepared["data"]["operation"]["operation_id"]
    entered, release, chat_entered, chat_release = Event(), Event(), Event(), Event()
    original = start_study_analysis
    # The released operation must finish SQLite and artifact I/O before the chat exits.
    timeout = 45

    def delayed(*args: Any, **kwargs: Any) -> HarnessRun:
        entered.set()
        assert release.wait(timeout)
        return original(*args, **kwargs)

    def chat(payload: object, **kwargs: Any) -> dict[str, object]:
        chat_entered.set()
        assert chat_release.wait(timeout)
        assert kwargs["cancellation"].cancelled
        return {"message": "late"}

    monkeypatch.setattr(study_operations, "start_study_analysis", delayed)
    monkeypatch.setattr(api._chat, "chat", chat)
    conversation_id = api.create_chat_conversation({})["data"]["conversation_id"]
    with ThreadPoolExecutor(max_workers=1) as pool:
        try:
            future = pool.submit(api.execute_study_operation, {"operation_id": operation_id})
            assert entered.wait(timeout)
            started = api.start_chat_stream(
                {
                    "conversation_id": conversation_id,
                    "request": {"runtime": "ollama", "model": "local", "prompt": "Question"},
                }
            )
            assert started["ok"], started
            stream_id = started["data"]["stream_id"]
            assert chat_entered.wait(timeout)
            assert api.cancel_chat_stream({"stream_id": stream_id})["ok"]
            release.set()
            result = future.result(timeout=timeout)
            assert result["ok"], result
            assert result["data"]["status"] == "RETAINED"
            assert result["data"]["signal"]["action"] == "dispatch"
            assert result["data"]["report"]["view"]["run"]["state"] == "HUMAN_REVIEW_PENDING"
            chat_release.set()
            assert terminal(api._chat_sessions, UUID(stream_id), timeout=timeout) == [
                {"type": "cancelled"}
            ]
            assert len(api.get_workspace()["data"]["runs"]) == 1
        finally:
            release.set()
            chat_release.set()
            api._chat_sessions.close()


@pytest.mark.parametrize(
    "page",
    [
        {"offset": False, "limit": 10},
        {"offset": -1, "limit": 10},
        {"offset": 0, "limit": 51},
        {"offset": 0, "limit": 0},
        {"offset": 0, "limit": 10, "role": "admin"},
    ],
)
def test_operation_pages_reject_invalid_limits_and_caller_authority(
    tmp_path: Path, page: object
) -> None:
    result = DesktopAPI(tmp_path).list_study_operations(page)
    assert not result["ok"] and result["error"]["code"] == "invalid_request"


def test_changed_origin_conflicts_and_extra_fields_do_not_publish(tmp_path: Path) -> None:
    payload = registration(tmp_path)
    api = DesktopAPI(tmp_path)
    assert api.prepare_study_operation(payload)["ok"]
    payload["origin"]["turn_id"] = str(uuid4())
    result = api.prepare_study_operation(payload)
    assert not result["ok"] and result["error"]["code"] == "conflict"
    assert not api.prepare_study_operation({**payload, "role": "approver"})["ok"]
    assert not api.get_study_operation({"operation_id": str(uuid4())})["ok"]
    with pytest.raises(ValueError, match="Unsupported"):
        api._chat_tool("execute_study_operation", {"operation_id": str(uuid4())})
    assert api.get_workspace()["data"]["runs"] == []


def test_operation_inspection_rejects_a_report_from_a_changed_lifecycle_header(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = DesktopAPI(tmp_path)
    prepared = api.prepare_study_operation(registration(tmp_path))
    identity = prepared["data"]["operation"]["operation_id"]
    completed = api.execute_study_operation({"operation_id": identity})
    report = completed["data"]["report"]
    report["view"]["run"] = {**report["view"]["run"], "state": "CANCELLED"}
    monkeypatch.setattr(api, "inspect_run", lambda _: {"ok": True, "data": report})
    inspected = api.get_study_operation({"operation_id": identity})
    assert inspected["ok"]
    assert inspected["data"]["status"] == "UNVERIFIED"
    assert inspected["data"]["report"] is None
    assert inspected["data"]["error"]["code"] == "operation_changed"
