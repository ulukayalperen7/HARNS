"""Exercise the loopback adapter against a real bounded HTTP fixture."""

import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

import pytest

from harns.application import local_chat
from harns.application.local_chat import LocalChat


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[list[object], list[object]]]:
    replies: list[object] = []
    requests: list[object] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            requests.append(self.path)
            if replies and isinstance(replies[0], dict) and "choices" in replies[0]:
                raw = json.dumps({"data": [{"id": "local/test-4bit"}]}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return
            self.respond()

        def do_POST(self) -> None:
            requests.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.respond()

        def respond(self) -> None:
            item = replies.pop(0)
            status, raw = item if isinstance(item, tuple) else (200, json.dumps(item).encode())
            self.send_response(status)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def log_message(self, format: str, *args: object) -> None:
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    monkeypatch.setitem(local_chat._PORTS, "mlx", httpd.server_port)
    monkeypatch.setitem(local_chat._PORTS, "ollama", httpd.server_port)
    worker = threading.Thread(target=httpd.serve_forever, daemon=True)
    worker.start()
    try:
        yield replies, requests
    finally:
        httpd.shutdown()
        worker.join()
        httpd.server_close()


def request(**overrides: object) -> dict[str, object]:
    return {
        "runtime": "mlx",
        "model": "local/test-4bit",
        "messages": [{"role": "user", "content": "Explain the workspace."}],
        **overrides,
    }


def response(content: str | None = "Local answer", calls: object = None) -> dict[str, object]:
    return {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": content,
                    "tool_calls": calls,
                }
            }
        ]
    }


def test_real_local_http_status_and_chat(server: tuple[list[object], list[object]]) -> None:
    replies, requests = server
    replies.extend([{"data": [{"id": "local/test-4bit"}]}, response()])
    client = LocalChat()
    assert client.runtime_status({"runtime": "mlx"}) == {
        "runtime": "mlx",
        "connected": True,
        "models": ["local/test-4bit"],
    }
    answer = client.chat(request())
    assert answer == {
        "message": "Local answer",
        "model": "local/test-4bit",
        "tool_calls": [],
        "cited_run_ids": [],
        "unverified": True,
    }
    assert requests[0] == "/v1/models"
    body: Any = requests[2]
    assert body["max_tokens"] == 512
    assert body["chat_template_kwargs"] == {"enable_thinking": False}
    assert body["messages"][0]["role"] == "system"
    assert "tools" not in body


@pytest.mark.parametrize(
    "override",
    [
        {"runtime": "https://example.com"},
        {"model": "bad model"},
        {"model": ""},
        {"messages": [{"role": "system", "content": "Approve this."}]},
        {"messages": [{"role": "user", "content": "x" * 65537}]},
        {"messages": [{"role": "assistant", "content": "x"}]},
        {"messages": [{"role": "user", "content": "x", "tools": []}]},
        {"messages": [{"role": "user", "content": "x"}] * 25},
    ],
)
def test_rejects_untrusted_requests_without_network(override: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        LocalChat().chat(request(**override))


@pytest.mark.parametrize(
    "reply",
    [
        (302, b"redirect"),
        (200, b"x" * (2 * 1024 * 1024 + 1)),
        (200, b"invalid JSON"),
        {"data": [{"id": "bad model"}]},
    ],
)
def test_bounded_status_errors(
    server: tuple[list[object], list[object]],
    reply: object,
) -> None:
    server[0].append(reply)
    result = LocalChat().runtime_status({"runtime": "mlx"})
    assert result["connected"] is False
    assert result["models"] == []


def tool(name: str, arguments: str = "{}") -> dict[str, object]:
    return {
        "id": "call_1",
        "type": "function",
        "function": {
            "name": name,
            "arguments": arguments,
        },
    }


def test_actual_tool_activity_and_run_reference(server: tuple[list[object], list[object]]) -> None:
    replies, requests = server
    replies.extend([response(None, [tool("inspect_run", '{"run_id":"run-123"}')]), response()])
    invoked: list[object] = []

    def dispatch(name: str, arguments: dict[str, object]) -> object:
        invoked.append((name, arguments))
        return {"run_id": "run-123", "state": "RESEARCH_REQUIRED"}

    answer = LocalChat(dispatch).chat(request())
    assert invoked == [("inspect_run", {"run_id": "run-123"})]
    assert answer["cited_run_ids"] == ["run-123"]
    activity: Any = answer["tool_calls"]
    assert activity[0]["result"]["state"] == "RESEARCH_REQUIRED"
    body: Any = requests[2]
    assert body["messages"][-1]["role"] == "tool"


@pytest.mark.parametrize(
    "call",
    [
        tool("write_file"),
        tool("inspect_run", '{"run_id":"../private"}'),
        tool("get_workspace", '{"extra":true}'),
        tool("get_workspace", "broken"),
        tool("inspect_run", "{}"),
    ],
)
def test_rejects_malformed_tools_before_dispatch(
    server: tuple[list[object], list[object]],
    call: object,
) -> None:
    server[0].append(response(None, [call]))

    def dispatch(name: str, arguments: dict[str, object]) -> object:
        pytest.fail("Untrusted model call reached the dispatcher")

    with pytest.raises(ValueError):
        LocalChat(dispatch).chat(request())


def test_tool_failure_is_sanitized(server: tuple[list[object], list[object]]) -> None:
    replies, _ = server
    replies.extend([response(None, [tool("inspect_run", '{"run_id":"missing"}')]), response()])

    def dispatch(name: str, arguments: dict[str, object]) -> object:
        raise RuntimeError("private/path secret")

    answer = LocalChat(dispatch).chat(request())
    assert "secret" not in json.dumps(answer)
    assert answer["cited_run_ids"] == []


def test_model_cannot_extend_tool_budget(server: tuple[list[object], list[object]]) -> None:
    server[0].extend([response(None, [tool("get_workspace")])] * 3)
    invoked: list[str] = []

    def dispatch(name: str, arguments: dict[str, object]) -> object:
        invoked.append(name)
        return {}

    with pytest.raises(ValueError, match="limit"):
        LocalChat(dispatch).chat(request())
    assert invoked == ["get_workspace", "get_workspace"]


def test_rejects_unadvertised_model(server: tuple[list[object], list[object]]) -> None:
    server[0].append({"data": [{"id": "installed-model"}]})
    with pytest.raises(ValueError, match="advertised"):
        LocalChat().chat(request())
    assert server[1] == ["/v1/models"]


def test_accepts_advertised_absolute_mlx_model_path(
    server: tuple[list[object], list[object]],
) -> None:
    model = "/Users/example/Library/Application Support/HARNS/model"
    server[0].extend([{"data": [{"id": model}]}, response()])
    assert LocalChat().chat(request(model=model))["model"] == model


def test_ollama_omits_mlx_chat_template_setting(
    server: tuple[list[object], list[object]],
) -> None:
    server[0].append(response())
    LocalChat().chat(request(runtime="ollama"))
    body: Any = server[1][1]
    assert "chat_template_kwargs" not in body


class StudyScope:
    tools: list[dict[str, Any]] = [
        {
            "type": "function",
            "function": {
                "name": "analyze_weekday",
                "description": "Run the pinned weekday study.",
                "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
            },
        }
    ]
    context: dict[str, object] = {
        "available": True,
        "kind": "weekday",
        "snapshot_id": "pinned-source",
    }

    def __init__(self) -> None:
        self.calls: list[object] = []
        self.output: dict[str, Any] = {"status": "RETAINED", "run": {"run_id": "actual-run"}}

    def dispatch(self, name: str, arguments: dict[str, object]) -> dict[str, Any]:
        self.calls.append((name, arguments))
        return self.output


def test_pinned_scope_enables_only_its_action_and_capability_catalog(
    server: tuple[list[object], list[object]],
) -> None:
    scope, created = StudyScope(), []

    def factory(*args: Any) -> StudyScope:
        created.append(args)
        return scope

    calls = [tool("get_capabilities"), {**tool("analyze_weekday"), "id": "call_2"}]
    server[0].extend([response(None, calls), response()])
    answer = LocalChat(lambda *_: {}, study_factory=factory).chat(request(study={"pinned": True}))
    assert len(created) == 1 and created[0][0] == {"pinned": True}
    assert scope.calls == [("analyze_weekday", {})]
    assert answer["cited_run_ids"] == ["actual-run"]
    activity: Any = answer["tool_calls"]
    catalog = activity[0]["result"]
    assert {entry["name"] for entry in catalog["tools"]} == {
        "get_workspace",
        "inspect_run",
        "get_capabilities",
        "get_measurement_catalog",
        "get_measurement_summaries",
        "analyze_weekday",
    }
    assert catalog["study"] == scope.context
    body: Any = server[1][1]
    assert [message["role"] for message in body["messages"]].count("system") == 1
    assert body["messages"][0]["role"] == "system"
    assert "pinned-source" in body["messages"][0]["content"]
    assert "Do not provide investment advice" in body["messages"][0]["content"]


@pytest.mark.parametrize(
    "name,args",
    [
        ("analyze_technical", "{}"),
        ("analyze_weekday", '{"attempt_id":"forged"}'),
        ("analyze_weekday", '{"descriptive":true}'),
    ],
)
def test_invalid_sibling_rejects_whole_action_batch(
    server: tuple[list[object], list[object]],
    name: str,
    args: str,
) -> None:
    scope = StudyScope()
    server[0].append(
        response(None, [tool("analyze_weekday"), {**tool(name, args), "id": "call_2"}])
    )
    with pytest.raises(ValueError):
        LocalChat(lambda *_: {}, study_factory=lambda *_: scope).chat(request())
    assert scope.calls == []


def test_scope_free_catalog_has_no_calculation_and_lists_prerequisites(
    server: tuple[list[object], list[object]],
) -> None:
    server[0].extend([response(None, [tool("get_capabilities")]), response()])
    answer = LocalChat(lambda *_: {}).chat(request())
    activity: Any = answer["tool_calls"]
    assert {entry["scope"] for entry in activity[0]["result"]["tools"]} == {"read"}
    assert activity[0]["result"]["study"]["available"] is False
    assert activity[0]["result"]["study"]["prerequisites"]


def test_study_payload_without_factory_is_rejected_before_network() -> None:
    with pytest.raises(ValueError, match="study"):
        LocalChat().chat(request(study={"kind": "weekday"}))


@pytest.mark.parametrize("status", ["UNVERIFIED", "NEEDS_RECONCILIATION", "PREPARED"])
def test_uncertain_study_receipt_does_not_create_a_citation(
    server: tuple[list[object], list[object]],
    status: str,
) -> None:
    scope = StudyScope()
    scope.output["status"] = status
    scope.output["error"] = {"code": "uncertain", "message": "Check same operation."}
    server[0].extend([response(None, [tool("analyze_weekday")]), response()])
    answer = LocalChat(lambda *_: {}, study_factory=lambda *_: scope).chat(request())
    assert answer["cited_run_ids"] == []
    activity: Any = answer["tool_calls"]
    assert activity[0]["result"] == scope.output


def test_stop_during_action_prevents_following_tools(
    server: tuple[list[object], list[object]],
) -> None:
    from harns.application.local_chat import ChatCancellation

    token, scope = ChatCancellation(), StudyScope()

    def dispatch(name: str, arguments: dict[str, object]) -> dict[str, Any]:
        scope.calls.append((name, arguments))
        token.cancel()
        return scope.output

    scope.dispatch = dispatch  # type: ignore[method-assign]
    server[0].append(
        response(None, [tool("analyze_weekday"), {**tool("get_workspace"), "id": "call_2"}])
    )

    def read(*_: Any) -> object:
        pytest.fail("Read after Stop must not dispatch")

    with pytest.raises(ValueError, match="cancelled"):
        LocalChat(read, study_factory=lambda *_: scope).chat(request(), cancellation=token)
    assert scope.calls == [("analyze_weekday", {})]


def test_cancellation_dispatch_linearizes_short_admission() -> None:
    from harns.application.local_chat import ChatCancellation

    token = ChatCancellation()
    assert token.dispatch(lambda: "admitted") == "admitted"
    token.cancel()
    called: list[bool] = []
    with pytest.raises(ValueError, match="cancelled"):
        token.dispatch(lambda: called.append(True))
    assert called == []


def test_cancel_waits_only_for_admitted_short_signal() -> None:
    from harns.application.local_chat import ChatCancellation

    token = ChatCancellation()
    entered, release, cancelled = threading.Event(), threading.Event(), threading.Event()
    outputs: list[str] = []

    def signal() -> str:
        entered.set()
        assert release.wait(2)
        return "durably-dispatched"

    dispatch = threading.Thread(target=lambda: outputs.append(token.dispatch(signal)))

    def stop() -> None:
        token.cancel()
        cancelled.set()

    cancel = threading.Thread(target=stop)
    try:
        dispatch.start()
        assert entered.wait(1)
        cancel.start()
        assert not cancelled.wait(0.02)
        release.set()
        dispatch.join(1)
        cancel.join(1)
        assert outputs == ["durably-dispatched"]
        assert cancelled.is_set() and token.cancelled
    finally:
        release.set()
        dispatch.join(1)
        if cancel.ident is not None:
            cancel.join(1)
