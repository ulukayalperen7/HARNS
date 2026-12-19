"""Real loopback SSE boundaries, tool assembly, failure, and cancellation."""

import json
import socket
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest

from harns.application import local_chat
from harns.application.local_chat import ChatCancellation, LocalChat

REQUEST = {
    "runtime": "ollama",
    "model": "local-model",
    "messages": [
        {"role": "user", "content": "Explain retained research."},
    ],
}


def chunk(delta: object, finish: object = None) -> bytes:
    return (
        "data: "
        + json.dumps(
            {"choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}, ensure_ascii=False
        )
        + "\n\n"
    ).encode()


@pytest.fixture
def stream_server(monkeypatch: pytest.MonkeyPatch) -> Iterator[dict[str, Any]]:
    state: dict[str, Any] = {
        "bodies": [],
        "streams": [],
        "entered": threading.Event(),
        "release": threading.Event(),
        "hold_headers": False,
    }

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            raw = json.dumps({"data": [{"id": "local-model"}]}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_POST(self) -> None:
            state["bodies"].append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            state["entered"].set()
            if state["hold_headers"]:
                state["release"].wait(3)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.end_headers()
            try:
                for part in state["streams"].pop(0):
                    if isinstance(part, threading.Event):
                        part.wait(3)
                    else:
                        self.wfile.write(part)
                        self.wfile.flush()
            except (OSError, IndexError):
                pass

        def log_message(self, format: str, *args: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    monkeypatch.setitem(local_chat._PORTS, "ollama", server.server_port)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        yield state
    finally:
        state["release"].set()
        server.shutdown()
        server.server_close()
        worker.join()


def test_incremental_text_arrives_before_eof(stream_server: dict[str, Any]) -> None:
    state = stream_server
    state["streams"] = [
        [
            chunk({"content": "Hello"}),
            state["release"],
            chunk({"content": " world"}, "stop"),
            b"data: [DONE]\n\n",
        ]
    ]
    seen = threading.Event()
    events: list[dict[str, object]] = []
    results: list[object] = []

    def emit(event: dict[str, object]) -> None:
        events.append(event)
        if event.get("type") == "delta":
            seen.set()

    worker = threading.Thread(target=lambda: results.append(LocalChat().chat(REQUEST, emit=emit)))
    worker.start()
    assert seen.wait(1)
    assert worker.is_alive()
    assert events == [{"type": "reset"}, {"type": "delta", "text": "Hello"}]
    state["release"].set()
    worker.join(2)
    assert not worker.is_alive()
    assert results[0]["message"] == "Hello world"  # type: ignore[index]
    assert state["bodies"][0]["stream"] is True


def test_split_utf8_multiline_sse_and_thinking_channel(stream_server: dict[str, Any]) -> None:
    raw = chunk({"content": "Türkçe", "reasoning_content": "private thinking"}, "stop")
    raw = raw.replace(b'"choices": [', b'"choices":\ndata: [')
    split = raw.index("ü".encode()) + 1
    stream_server["streams"] = [[b": comment\n\n", raw[:split], raw[split:], b"data: [DONE]\n\n"]]
    events: list[dict[str, object]] = []
    answer = LocalChat().chat(REQUEST, emit=events.append)
    assert answer["message"] == "Türkçe"
    assert "private thinking" not in json.dumps(events)


def test_fragmented_tool_arguments_validate_before_activity(stream_server: dict[str, Any]) -> None:
    stream_server["streams"] = [
        [
            chunk(
                {
                    "tool_calls": [
                        {
                            "index": 0,
                            "id": "call_",
                            "type": "function",
                            "function": {"name": "inspect_", "arguments": '{"run_'},
                        }
                    ]
                }
            ),
            chunk(
                {
                    "tool_calls": [
                        {
                            "index": 0,
                            "id": "1",
                            "function": {"name": "run", "arguments": 'id":"run-123"}'},
                        }
                    ]
                },
                "tool_calls",
            ),
            b"data: [DONE]\n\n",
        ],
        [chunk({"content": "Retrieved run-123"}, "stop"), b"data: [DONE]\n\n"],
    ]
    invoked: list[object] = []
    events: list[dict[str, object]] = []

    def dispatch(name: str, arguments: dict[str, object]) -> object:
        assert events[-1] == {"type": "tool", "name": "inspect_run"}
        invoked.append(arguments)
        return {"run_id": "run-123"}

    answer = LocalChat(dispatch).chat(REQUEST, emit=events.append)
    assert invoked == [{"run_id": "run-123"}]
    assert answer["cited_run_ids"] == ["run-123"]
    assert [event["type"] for event in events] == ["reset", "tool", "reset", "delta"]


@pytest.mark.parametrize(
    "stream",
    [
        [chunk({"content": "partial"})],
        [chunk({"content": "partial"}, "length"), b"data: [DONE]\n\n"],
        [b"data: [DONE]\n\n"],
        [b"data: broken\n\n"],
        [chunk({"content": 4})],
        [chunk({"tool_calls": "bad"})],
        [chunk({"tool_calls": [{"index": True}]})],
        [b"data: " + b"x" * 65537 + b"\n\n"],
        [b": " + b"x" * 64000 + b"\n"] * 33,
    ],
)
def test_invalid_or_truncated_stream_never_succeeds(
    stream_server: dict[str, Any],
    stream: list[bytes],
) -> None:
    stream_server["streams"] = [stream]
    with pytest.raises(ValueError):
        LocalChat().chat(REQUEST, emit=lambda event: None)


@pytest.mark.parametrize("before_headers", [False, True])
@pytest.mark.parametrize("shutdown_wakes_reader", [False, True])
def test_cancellation_interrupts_socket_promptly(
    stream_server: dict[str, Any],
    before_headers: bool,
    shutdown_wakes_reader: bool,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    if not shutdown_wakes_reader:
        monkeypatch.setattr(socket.socket, "shutdown", lambda self, how: None)
    state = stream_server
    state["hold_headers"] = before_headers
    state["streams"] = [[chunk({"content": "partial"}), state["release"]]]
    token = ChatCancellation()
    seen = threading.Event()
    failures: list[Exception] = []

    def run() -> None:
        try:
            LocalChat().chat(
                REQUEST,
                emit=lambda event: seen.set() if event["type"] == "delta" else None,
                cancellation=token,
            )
        except Exception as error:
            failures.append(error)

    worker = threading.Thread(target=run)
    worker.start()
    assert (state["entered"] if before_headers else seen).wait(1)
    token.cancel()
    worker.join(1)
    state["release"].set()
    assert not worker.is_alive()
    assert token.cancelled
    assert failures and "cancelled" in str(failures[0])


def test_unapproved_stream_tool_never_emits_activity_or_dispatches(
    stream_server: dict[str, Any],
) -> None:
    stream_server["streams"] = [
        [
            chunk(
                {
                    "tool_calls": [
                        {
                            "index": 0,
                            "id": "call_1",
                            "type": "function",
                            "function": {"name": "write_file", "arguments": "{}"},
                        }
                    ]
                },
                "tool_calls",
            ),
            b"data: [DONE]\n\n",
        ]
    ]
    events: list[dict[str, object]] = []

    def dispatch(name: str, arguments: dict[str, object]) -> object:
        pytest.fail("Unapproved streaming tool reached dispatcher")

    with pytest.raises(ValueError):
        LocalChat(dispatch).chat(REQUEST, emit=events.append)
    assert events == [{"type": "reset"}]


def test_partial_sse_survives_multiple_read_poll_timeouts(stream_server: dict[str, Any]) -> None:
    raw = chunk({"content": "Still complete"}, "stop")
    stream_server["streams"] = [[raw[:15], stream_server["release"], raw[15:], b"data: [DONE]\n\n"]]
    results: list[dict[str, object]] = []
    failures: list[Exception] = []

    def run() -> None:
        try:
            results.append(LocalChat().chat(REQUEST, emit=lambda event: None))
        except Exception as error:
            failures.append(error)

    worker = threading.Thread(target=run)
    worker.start()
    assert stream_server["entered"].wait(1)
    assert not stream_server["release"].wait(0.35)
    assert worker.is_alive()
    stream_server["release"].set()
    worker.join(1)
    assert not worker.is_alive()
    assert not failures
    assert results[0]["message"] == "Still complete"


def test_cancellable_reader_preserves_socket_ownership_and_io_contract() -> None:
    receiving, sending = socket.socketpair()
    retained = receiving.makefile("rb")
    receiving.settimeout(0.02)
    reader = local_chat._CancellableReader(receiving, retained, ChatCancellation(), 0.08)
    try:
        assert reader.readinto(bytearray()) == 0
        with pytest.raises(TimeoutError):
            reader.readinto(bytearray(1))
        receiving.close()
        sending.sendall(b"x")
        target = bytearray(1)
        assert reader.readinto(target) == 1
        assert target == b"x"
        sending.close()
        assert reader.readinto(target) == 0
        reader.close()
        assert retained.closed
        with pytest.raises(ValueError, match="closed"):
            reader.readinto(target)
    finally:
        reader.close()
        receiving.close()
        sending.close()
