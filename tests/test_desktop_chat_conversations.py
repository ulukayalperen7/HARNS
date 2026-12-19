"""Native chat reopens exact local conversations and retained research references."""

from pathlib import Path
from threading import Event
from typing import Any
from uuid import UUID, uuid4

import pytest

from harns.interfaces.desktop_api import DesktopAPI
from harns.storage.sqlite_connection import connect
from tests.test_chat_sessions import terminal
from tests.test_chat_studies import scope
from tests.test_desktop_api import weekday_payload
from tests.test_local_chat_streaming import chunk
from tests.test_local_chat_streaming import stream_server as stream_server


def start(api: DesktopAPI, identity: str, prompt: str, **fields: Any) -> dict[str, Any]:
    result = api.start_chat_stream(
        {
            "conversation_id": identity,
            "request": {"runtime": "ollama", "model": "local-model", "prompt": prompt, **fields},
        }
    )
    assert result["ok"], result
    data = result["data"]
    assert isinstance(data, dict)
    return data


def complete(api: DesktopAPI, identity: str, prompt: str) -> list[dict[str, Any]]:
    return terminal(api._chat_sessions, UUID(start(api, identity, prompt)["stream_id"]))


def detail(api: DesktopAPI, identity: str, **fields: Any) -> dict[str, Any]:
    result = api.get_chat_conversation({"conversation_id": identity, **fields})
    assert result["ok"], result
    data = result["data"]
    assert isinstance(data, dict)
    return data


def test_restart_restores_active_renamed_conversation_and_server_joins_only_completed_pairs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    requests: list[Any] = []

    def generate(payload: Any, **kwargs: Any) -> dict[str, object]:
        requests.append(payload)
        if payload["messages"][-1]["content"] == "Failed prompt":
            kwargs["emit"]({"type": "delta", "text": "discarded partial output"})
            raise RuntimeError("private runtime failure")
        return {
            "message": "Saved answer",
            "tool_calls": [{"name": "get_capabilities", "result": {"temporary": "transient"}}],
        }

    api = DesktopAPI(tmp_path)
    first = api.create_chat_conversation({})["data"]["conversation_id"]
    second = api.create_chat_conversation({})["data"]["conversation_id"]
    source = {"snapshot_ids": [str(uuid4())], "run_ids": []}
    assert api.set_chat_conversation_context({"conversation_id": first, "context": source})["ok"]
    assert api.rename_chat_conversation({"conversation_id": first, "title": "  Weekdays  "})["ok"]
    monkeypatch.setattr(api._chat, "chat", generate)
    assert complete(api, first, "First prompt")[-1]["type"] == "done"
    assert complete(api, first, "Failed prompt")[-1]["type"] == "error"
    api._chat_sessions.close()

    reopened = DesktopAPI(tmp_path)
    page = reopened.list_chat_conversations({"offset": 0, "limit": 1})["data"]
    assert page["active_conversation_id"] == first and page["next_offset"] == 1
    assert page["conversations"][0]["title"] == "Weekdays"
    saved = detail(reopened, first)
    assert saved["context"] == saved["turns"][0]["context"] == source
    assert saved["snapshots"] == []
    assert saved["turns"][0]["answer"] == "Saved answer"
    assert saved["turns"][1]["status"] == "failed" and saved["turns"][1]["answer"] is None
    assert "transient" not in str(saved)
    assert "discarded partial output" not in str(saved)
    assert "private runtime failure" not in str(saved)
    monkeypatch.setattr(reopened._chat, "chat", generate)
    assert complete(reopened, first, "Follow-up")[-1]["type"] == "done"
    assert requests[-1]["messages"] == [
        {"role": "user", "content": "First prompt"},
        {"role": "assistant", "content": "Saved answer"},
        {"role": "user", "content": "Follow-up"},
    ]
    assert complete(reopened, second, "Independent")[-1]["type"] == "done"
    assert requests[-1]["messages"] == [{"role": "user", "content": "Independent"}]
    assert requests[-1]["context"] == {"snapshot_ids": [], "run_ids": []}


def test_live_owner_prevents_false_interruption_and_stop_is_durable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    entered, release = Event(), Event()

    def generate(payload: object, **kwargs: Any) -> dict[str, object]:
        entered.set()
        assert release.wait(3)
        return {"message": "Late answer"}

    api = DesktopAPI(tmp_path)
    identity = api.create_chat_conversation({})["data"]["conversation_id"]
    monkeypatch.setattr(api._chat, "chat", generate)
    running = start(api, identity, "Stop this")["stream_id"]
    another = DesktopAPI(tmp_path)
    try:
        assert entered.wait(2)
        assert detail(another, identity)["turns"][0]["status"] == "active"
        assert not another.start_chat_stream(
            {
                "conversation_id": identity,
                "request": {"runtime": "ollama", "model": "local-model", "prompt": "Another"},
            }
        )["ok"]
        assert api.cancel_chat_stream({"stream_id": running})["ok"]
        assert detail(another, identity)["turns"][0]["status"] == "stopped"
        release.set()
        assert terminal(api._chat_sessions, UUID(running))[-1] == {"type": "cancelled"}
    finally:
        release.set()
        api._chat_sessions.close()
    saved = detail(DesktopAPI(tmp_path), identity)["turns"]
    assert [(turn["status"], turn["answer"]) for turn in saved] == [("stopped", None)]


def test_explicit_model_preference_reopens_offline_without_a_conversation(tmp_path: Path) -> None:
    api = DesktopAPI(tmp_path)
    assert api.get_chat_model_preference() == {"ok": True, "data": None}
    preference = {"runtime": "ollama", "model": "qwen3:4b"}
    assert api.set_chat_model_preference(preference) == {"ok": True, "data": preference}
    assert not api.set_chat_model_preference({**preference, "api_key": "unexpected"})["ok"]
    reopened = DesktopAPI(tmp_path)
    assert reopened.get_chat_model_preference() == {"ok": True, "data": preference}
    default = {"runtime": "ollama", "model": None}
    assert reopened.set_chat_model_preference(default) == {"ok": True, "data": default}
    assert DesktopAPI(tmp_path).get_chat_model_preference() == {"ok": True, "data": default}


def test_retired_runtime_preference_preserves_saved_turns(tmp_path: Path) -> None:
    api = DesktopAPI(tmp_path)
    identity, turn = uuid4(), uuid4()
    store = api._chat_conversations
    store.create(identity)
    store.set_model_preference("mlx", "historical")
    store.begin(identity, turn, "Saved question", "mlx", "historical", None)
    store.finish(turn, "completed", answer="Saved answer")

    reopened = DesktopAPI(tmp_path)
    assert reopened.get_chat_model_preference() == {"ok": True, "data": None}
    assert reopened._chat_conversations.model_preference() == {
        "runtime": "mlx",
        "model": "historical",
    }
    saved = detail(reopened, str(identity))["turns"][0]
    assert (saved["runtime"], saved["answer"]) == ("mlx", "Saved answer")


def test_open_recovers_an_orphaned_active_row_and_late_stop_preserves_completed_reply(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = DesktopAPI(tmp_path)
    identity = api.create_chat_conversation({})["data"]["conversation_id"]
    orphan = uuid4()
    with api._chat_conversations.generation() as acquired:
        assert acquired
        api._chat_conversations.begin(
            UUID(identity), orphan, "Interrupted", "ollama", "local", None
        )
    reopened = DesktopAPI(tmp_path)
    saved = detail(reopened, identity)["turns"][0]
    assert saved["turn_id"] == str(orphan)
    assert saved["status"] == "interrupted" and saved["answer"] is None and saved["finished_at"]
    monkeypatch.setattr(reopened._chat, "chat", lambda *args, **kw: {"message": "Answer"})
    stream = start(reopened, identity, "Saved")
    assert terminal(reopened._chat_sessions, UUID(stream["stream_id"]))[-1]["type"] == "done"
    assert reopened.cancel_chat_stream({"stream_id": stream["stream_id"]})["ok"]
    assert detail(reopened, identity)["turns"][-1]["status"] == "completed"


def test_turn_pages_and_model_history_are_independently_bounded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = DesktopAPI(tmp_path)
    identity = api.create_chat_conversation({})["data"]["conversation_id"]
    requests: list[dict[str, Any]] = []

    def generate(payload: Any, **kwargs: Any) -> dict[str, object]:
        requests.append(payload)
        return {"message": "Answer"}

    monkeypatch.setattr(api._chat, "chat", generate)
    for index in range(1, 23):
        assert complete(api, identity, f"Question {index}")[-1]["type"] == "done"
    current = detail(api, identity)
    assert current["before_turn"] == 3
    assert [turn["position"] for turn in current["turns"]] == list(range(3, 23))
    previous = detail(api, identity, before_turn=current["before_turn"])
    assert previous["before_turn"] is None
    assert [turn["position"] for turn in previous["turns"]] == [1, 2]
    history = requests[-1]["messages"]
    assert len(history) == 23 and history[0]["content"] == "Question 11"


def test_manual_form_handoff_without_a_chat_turn_reopens_under_its_conversation(
    tmp_path: Path,
) -> None:
    request = weekday_payload(tmp_path)["request"]
    api = DesktopAPI(tmp_path)
    first = api.create_chat_conversation({})["data"]["conversation_id"]
    second = api.create_chat_conversation({})["data"]["conversation_id"]
    outcome = api.prepare_study_operation(
        {
            "submission_id": str(uuid4()),
            "kind": "weekday",
            "request": request,
            "origin": {
                "conversation_id": first,
                "turn_id": str(uuid4()),
                "handoff_id": str(uuid4()),
            },
        }
    )
    assert outcome["ok"], outcome
    operation = outcome["data"]["operation"]["operation_id"]
    reopened = DesktopAPI(tmp_path)
    assert detail(reopened, second)["operation_ids"] == []
    saved = detail(reopened, first)
    assert saved["operation_ids"] == [operation] and saved["turns"] == []


@pytest.mark.parametrize("status", ["completed", "failed"])
def test_real_operation_and_source_refs_survive_reopening_even_when_model_fails(
    tmp_path: Path, stream_server: dict[str, Any], status: str
) -> None:
    request = weekday_payload(tmp_path)["request"]
    configured = scope(request)
    configured.pop("origin")
    stream_server["streams"] = [
        [
            chunk(
                {
                    "tool_calls": [
                        {
                            "index": 0,
                            "id": "weekday_call",
                            "type": "function",
                            "function": {"name": "analyze_weekday", "arguments": "{}"},
                        }
                    ]
                },
                "tool_calls",
            ),
            b"data: [DONE]\n\n",
        ],
        [chunk({"content": "Conditional result"}, "stop"), b"data: [DONE]\n\n"]
        if status == "completed"
        else [chunk({"content": "Unfinished result"})],
    ]
    api = DesktopAPI(tmp_path)
    identity = api.create_chat_conversation({})["data"]["conversation_id"]
    context = {"snapshot_ids": [request["snapshot_id"]], "run_ids": []}
    stream = start(api, identity, "Run this study.", context=context, study=configured)
    # Publication and replay perform durable SQLite and artifact I/O on the runner.
    events = terminal(api._chat_sessions, UUID(stream["stream_id"]), timeout=60)
    assert events[-1]["type"] == ("done" if status == "completed" else "error")

    reopened = DesktopAPI(tmp_path)
    restored = detail(reopened, identity)
    assert restored["context"] == context
    assert restored["snapshots"][0]["snapshot_id"] == request["snapshot_id"]
    turn = restored["turns"][0]
    assert turn["turn_id"] == stream["turn_id"] and turn["status"] == status
    [operation_id] = turn["operation_ids"]
    operation = reopened.get_study_operation({"operation_id": operation_id})["data"]
    assert operation["status"] == "RETAINED"
    assert operation["operation"]["origin"]["conversation_id"] == identity
    assert operation["operation"]["origin"]["turn_id"] == stream["turn_id"]
    run_id = operation["report"]["view"]["run"]["run_id"]
    assert turn["cited_run_ids"] == ([run_id] if status == "completed" else [])
    assert reopened.inspect_run(run_id)["ok"]
    assert len(reopened.get_workspace()["data"]["runs"]) == 1
    with connect(tmp_path / "harns.sqlite") as db:
        [row] = db.execute("SELECT * FROM chat_turns").fetchall()
        assert "weekday_call" not in str(dict(row))
        assert row["answer"] == ("Conditional result" if status == "completed" else None)


@pytest.mark.parametrize(
    "fields",
    [
        {"messages": [{"role": "assistant", "content": "Fabricated saved answer"}]},
        {"study": {"origin": {"conversation_id": str(uuid4()), "turn_id": str(uuid4())}}},
        {"api_key": "unaccepted-value"},
        {"prompt": "é" * 8193},
    ],
)
def test_stream_rejects_spoofed_history_origin_credentials_and_oversize_before_saving(
    tmp_path: Path, fields: dict[str, Any]
) -> None:
    api = DesktopAPI(tmp_path)
    identity = api.create_chat_conversation({})["data"]["conversation_id"]
    result = api.start_chat_stream(
        {
            "conversation_id": identity,
            "request": {"runtime": "ollama", "model": "local", "prompt": "Question", **fields},
        }
    )
    assert not result["ok"]
    assert not detail(api, identity)["turns"]
