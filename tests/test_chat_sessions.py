"""Bounded native conversation stream lifecycle."""

from threading import Event
from time import monotonic
from typing import Any
from uuid import uuid4

import pytest

from harns.application.chat_sessions import ChatSessions
from harns.application.local_chat import LocalChat


def terminal(sessions: ChatSessions, identity: Any, *, timeout: float = 2) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        batch = sessions.read(identity)
        events.extend(batch["events"])
        if not batch["active"]:
            return events
        Event().wait(0.005)
    event_types = [event.get("type", "unknown") for event in events]
    pytest.fail(f"stream worker did not finish within {timeout:g}s; received {event_types}")


def test_partial_text_is_available_before_completion_and_drains(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    emitted, release = Event(), Event()
    reply = {"message": "AB", "unverified": True}

    def generate(payload: object, **kwargs: Any) -> dict[str, object]:
        kwargs["emit"]({"type": "reset"})
        kwargs["emit"]({"type": "delta", "text": "A"})
        kwargs["emit"]({"type": "delta", "text": "B"})
        emitted.set()
        assert release.wait(2)
        return reply

    chat = LocalChat()
    monkeypatch.setattr(chat, "chat", generate)
    sessions = ChatSessions(chat)
    identity = uuid4()
    try:
        assert sessions.start(identity, {}) == {"stream_id": str(identity)}
        assert emitted.wait(1)
        batch = sessions.read(identity)
        assert batch == {
            "events": [{"type": "reset"}, {"type": "delta", "text": "AB"}],
            "active": True,
        }
        assert sessions.read(identity) == {"events": [], "active": True}
        with pytest.raises(ValueError):
            sessions.start(uuid4(), {})
        release.set()
        assert terminal(sessions, identity) == [{"type": "done", "result": reply}]
    finally:
        release.set()
        sessions.close()


def test_stop_wins_over_late_completion_and_stale_identity_cannot_cancel(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    entered, release = Event(), Event()
    token: list[Any] = []

    def generate(payload: object, **kwargs: Any) -> dict[str, object]:
        token.append(kwargs["cancellation"])
        entered.set()
        assert release.wait(2)
        kwargs["emit"]({"type": "delta", "text": "late"})
        return {"message": "late"}

    chat = LocalChat()
    monkeypatch.setattr(chat, "chat", generate)
    sessions = ChatSessions(chat)
    identity = uuid4()
    try:
        sessions.start(identity, {})
        assert entered.wait(1)
        with pytest.raises(ValueError):
            sessions.cancel(uuid4())
        with pytest.raises(ValueError):
            sessions.read(uuid4())
        assert not token[0].cancelled
        sessions.cancel(identity)
        assert token[0].cancelled
        with pytest.raises(ValueError):
            sessions.start(uuid4(), {})
        release.set()
        assert terminal(sessions, identity) == [{"type": "cancelled"}]
    finally:
        release.set()
        sessions.close()


def test_failed_stream_has_one_sanitized_terminal_and_can_restart(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    chat = LocalChat()

    def fail(payload: object, **kwargs: Any) -> dict[str, object]:
        raise RuntimeError("PRIVATE_INTERNAL_DETAILS")

    monkeypatch.setattr(chat, "chat", fail)
    sessions = ChatSessions(chat)
    identity = uuid4()
    try:
        sessions.start(identity, {})
        events = terminal(sessions, identity)
        assert len(events) == 1 and events[0]["type"] == "error"
        assert "PRIVATE" not in str(events)
        replacement = uuid4()
        sessions.start(replacement, {})
        assert terminal(sessions, replacement)[0]["type"] == "error"
        with pytest.raises(ValueError):
            sessions.read(identity)
    finally:
        sessions.close()


def test_oversized_queued_stream_fails_without_retaining_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    chat = LocalChat()

    def generate(payload: object, **kwargs: Any) -> dict[str, object]:
        kwargs["emit"]({"type": "delta", "text": "x" * (4 * 1024 * 1024 + 1)})
        return {"message": "unexpected"}

    monkeypatch.setattr(chat, "chat", generate)
    sessions = ChatSessions(chat)
    identity = uuid4()
    try:
        sessions.start(identity, {})
        events = terminal(sessions, identity)
        assert len(events) == 1 and events[0]["type"] == "error"
        assert len(str(events)) < 512
    finally:
        sessions.close()


def test_submitted_history_and_context_are_isolated_from_caller_mutation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    entered, release = Event(), Event()
    observed: list[object] = []

    def generate(payload: object, **kwargs: Any) -> dict[str, object]:
        entered.set()
        assert release.wait(2)
        observed.append(payload)
        return {"message": "completed"}

    chat = LocalChat()
    monkeypatch.setattr(chat, "chat", generate)
    sessions = ChatSessions(chat)
    identity = uuid4()
    payload: dict[str, Any] = {
        "messages": [{"role": "user", "content": "Submitted question"}],
        "context": {"snapshot_ids": ["submitted-source"], "run_ids": []},
    }
    try:
        sessions.start(identity, payload)
        assert entered.wait(1)
        payload["messages"][0]["content"] = "Changed question"
        payload["context"]["snapshot_ids"][0] = "changed-source"
        release.set()
        assert terminal(sessions, identity)[0]["type"] == "done"
        assert observed == [
            {
                "messages": [{"role": "user", "content": "Submitted question"}],
                "context": {"snapshot_ids": ["submitted-source"], "run_ids": []},
            }
        ]
    finally:
        release.set()
        sessions.close()


def test_failed_submission_copy_does_not_leave_a_session_active(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    chat = LocalChat()
    monkeypatch.setattr(chat, "chat", lambda *args, **kwargs: {"message": "completed"})
    sessions = ChatSessions(chat)
    nested: dict[str, Any] = {}
    for _ in range(600):
        nested = {"child": nested}
    try:
        with pytest.raises(RecursionError):
            sessions.start(uuid4(), nested)
        identity = uuid4()
        sessions.start(identity, {})
        assert terminal(sessions, identity)[0]["type"] == "done"
    finally:
        sessions.close()


@pytest.mark.parametrize("ending", ["stop", "fail", "overflow"])
def test_operation_receipts_survive_stop_failure_and_queue_overflow(
    monkeypatch: pytest.MonkeyPatch,
    ending: str,
) -> None:
    entered, release = Event(), Event()
    view: dict[str, Any] = {"operation": {"operation_id": "operation-1"}, "status": "PREPARED"}

    def generate(payload: object, **kwargs: Any) -> dict[str, object]:
        kwargs["emit"]({"type": "operation", "operation": view})
        entered.set()
        assert release.wait(2)
        updated = {**view, "status": "RETAINED"}
        kwargs["emit"]({"type": "operation", "operation": updated})
        updated["status"] = "MUTATED"
        if ending == "overflow":
            kwargs["emit"]({"type": "delta", "text": "x" * (4 * 1024 * 1024 + 1)})
        if ending == "fail":
            raise RuntimeError("model failed after publication")
        return {"message": "done"}

    chat = LocalChat()
    monkeypatch.setattr(chat, "chat", generate)
    sessions, identity = ChatSessions(chat), uuid4()
    try:
        sessions.start(identity, {})
        assert entered.wait(1)
        batch = sessions.read(identity)
        assert batch["operations"] == [view]
        batch["operations"][0]["status"] = "CLIENT_MUTATION"
        if ending == "stop":
            sessions.cancel(identity)
        release.set()
        terminal(sessions, identity)
        final = sessions.read(identity)
        assert final["operations"][0]["status"] == "RETAINED"
    finally:
        release.set()
        sessions.close()


def test_second_operation_identity_cannot_replace_first_receipt(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def generate(payload: object, **kwargs: Any) -> dict[str, object]:
        for identity in ("operation-1", "operation-2"):
            kwargs["emit"](
                {
                    "type": "operation",
                    "operation": {
                        "operation": {"operation_id": identity},
                        "status": "PREPARED",
                    },
                }
            )
        return {"message": "unexpected"}

    chat = LocalChat()
    monkeypatch.setattr(chat, "chat", generate)
    sessions, identity = ChatSessions(chat), uuid4()
    try:
        sessions.start(identity, {})
        assert terminal(sessions, identity)[-1]["type"] == "error"
        assert (
            sessions.read(identity)["operations"][0]["operation"]["operation_id"] == "operation-1"
        )
    finally:
        sessions.close()


def test_operation_receipt_outlives_an_oversized_update_and_new_session_clears_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def generate(payload: object, **kwargs: Any) -> dict[str, object]:
        if payload:
            view = {"operation": {"operation_id": "operation-1"}, "status": "PREPARED"}
            kwargs["emit"]({"type": "operation", "operation": view})
            kwargs["emit"]({"type": "operation", "operation": {**view, "huge": "x" * 131072}})
        return {"message": "done"}

    chat = LocalChat()
    monkeypatch.setattr(chat, "chat", generate)
    sessions, identity = ChatSessions(chat), uuid4()
    try:
        sessions.start(identity, {"study": True})
        assert terminal(sessions, identity)[-1]["type"] == "error"
        assert sessions.read(identity)["operations"][0]["status"] == "PREPARED"
        replacement = uuid4()
        sessions.start(replacement, {})
        assert terminal(sessions, replacement)[-1]["type"] == "done"
        assert "operations" not in sessions.read(replacement)
    finally:
        sessions.close()
