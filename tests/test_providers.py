import http.client
import json
import socket
from concurrent.futures import ThreadPoolExecutor
from threading import Event, Thread
from time import monotonic
from typing import Any

import pytest

from harns.application import providers
from harns.application.local_chat import ChatCancellation
from harns.application.providers import ProviderError, StructuredProvider

_TOKEN = "fixture-token"
_MODEL = "fixture-model"
_SCHEMA: dict[str, Any] = {"type": "object", "properties": {"report": {"type": "integer"}}}


def _response(name: str, answer: str) -> bytes:
    result: dict[str, Any] = {"usage": {"input_tokens": 17, "output_tokens": 8}}
    if name == "openai":
        result.update(
            status="completed",
            output=[
                {
                    "type": "message",
                    "status": "completed",
                    "role": "assistant",
                    "content": [{"type": "output_text", "text": answer}],
                }
            ],
        )
    else:
        result.update(
            type="message",
            role="assistant",
            stop_reason="end_turn",
            content=[{"type": "text", "text": answer}],
        )
    return json.dumps(result).encode()


@pytest.mark.parametrize("provider", ["openai", "anthropic"])
def test_current_structured_contract_and_usage(provider: str) -> None:
    usage: list[tuple[int, int]] = []

    def transport(
        host: str,
        path: str,
        headers: dict[str, str],
        body: bytes,
        cancellation: ChatCancellation,
        deadline: float,
    ) -> tuple[int, str | None, bytes]:
        request = json.loads(body)
        assert request["model"] == _MODEL
        assert _TOKEN.encode() not in body
        assert deadline > monotonic()
        assert not cancellation.cancelled
        if provider == "openai":
            assert (host, path) == ("api.openai.com", "/v1/responses")
            assert headers["Authorization"] == f"Bearer {_TOKEN}"
            assert request["max_output_tokens"] == 512
            assert request["store"] is False
            assert request["text"]["format"]["strict"] is True
            assert request["text"]["format"]["schema"] == _SCHEMA
            assert request["instructions"] == "selection only"
            content = request["input"][0]["content"]
        else:
            assert (host, path) == ("api.anthropic.com", "/v1/messages")
            assert headers["x-api-key"] == _TOKEN
            assert headers["anthropic-version"] == "2023-06-01"
            assert request["max_tokens"] == 512
            assert request["output_config"]["format"]["schema"] == _SCHEMA
            assert request["system"] == "selection only"
            content = request["messages"][0]["content"]
        assert json.loads(content) == {"question": "Ölçüm?"}
        return 200, None, _response(provider, '{"report": 1}')

    assert StructuredProvider(transport).complete(
        provider,
        _MODEL,
        _TOKEN,
        "selection only",
        {"question": "Ölçüm?"},
        _SCHEMA,
        ChatCancellation(),
        monotonic() + 10,
        lambda i, o: usage.append((i, o)),
    ) == {"report": 1}
    assert usage == [(17, 8)]


@pytest.mark.parametrize(
    ("status", "code"),
    [
        (302, "response"),
        (400, "model"),
        (401, "credentials"),
        (403, "credentials"),
        (408, "timeout"),
        (429, "rate_limit"),
        (503, "offline"),
        (529, "rate_limit"),
    ],
)
def test_failure_does_not_follow_redirect_retry_or_expose_body(status: int, code: str) -> None:
    calls = []

    def transport(*args: Any) -> tuple[int, str | None, bytes]:
        calls.append(args[0])
        return status, "19", b"untrusted response with fixture-token"

    with pytest.raises(ProviderError) as error:
        StructuredProvider(transport).complete(
            "openai",
            _MODEL,
            _TOKEN,
            "select",
            {},
            _SCHEMA,
            ChatCancellation(),
            monotonic() + 1,
            lambda i, o: pytest.fail("usage recorded from error"),
        )
    assert error.value.code == code
    assert error.value.retry_after == (19 if code == "rate_limit" else 0)
    assert _TOKEN not in str(error.value)
    assert calls == ["api.openai.com"]


@pytest.mark.parametrize("provider", ["openai", "anthropic"])
@pytest.mark.parametrize("kind", ["duplicate", "malformed", "refusal", "oversize"])
def test_malformed_or_refused_answer_fails_closed(provider: str, kind: str) -> None:
    raw = _response(provider, '{"report": 2, "report": 1}' if kind == "duplicate" else "{}")
    if kind == "malformed":
        raw = b"\xff"
    elif kind == "refusal":
        raw = raw.replace(b'"output_text"', b'"refusal"').replace(b'"end_turn"', b'"refusal"')
    elif kind == "oversize":
        raw = b"x" * (providers.MAX_RESPONSE_BYTES + 1)

    def transport(*args: Any) -> tuple[int, str | None, bytes]:
        return 200, None, raw

    with pytest.raises(ProviderError, match="structured answer"):
        StructuredProvider(transport).complete(
            provider,
            _MODEL,
            _TOKEN,
            "select",
            {},
            _SCHEMA,
            ChatCancellation(),
            monotonic() + 1,
            lambda i, o: None,
        )


def test_expired_deadline_during_tls_prevents_sending(monkeypatch: pytest.MonkeyPatch) -> None:
    now = [1.0]

    def slow_connect(connection: http.client.HTTPSConnection) -> None:
        now[0] = 3.0

    monkeypatch.setattr(providers, "monotonic", lambda: now[0])
    monkeypatch.setattr(http.client.HTTPSConnection, "connect", slow_connect)
    with pytest.raises(ProviderError, match="timed out"):
        providers.https_post("unused.test", "/", {}, b"{}", ChatCancellation(), 2.0)


@pytest.mark.parametrize("mode", ["cancel", "deadline", "reply"])
def test_socket_wait_is_bounded_without_calling_a_provider(
    mode: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The only wire traffic here is an HTTP request to a temporary loopback listener.
    # Swap TLS creation to exercise shutdown without relying on external DNS or a service.
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        listener.settimeout(5)
        arrived = Event()
        release = Event()
        cancellation = ChatCancellation()

        class Loopback(http.client.HTTPConnection):
            def __init__(self, host: str, token: ChatCancellation, deadline: float) -> None:
                super().__init__("127.0.0.1", listener.getsockname()[1], timeout=5.0)

            def connect(self) -> None:
                super().connect()
                cancellation._attach(self)

        monkeypatch.setattr(providers, "_ProviderConnection", Loopback)

        def wait() -> None:
            peer, _ = listener.accept()
            with peer:
                peer.settimeout(5)
                with peer.makefile("rb") as request:
                    while request.readline() not in (b"\r\n", b""):
                        pass
                    if request.read(2) != b"{}":
                        return
                arrived.set()
                if mode == "reply":
                    peer.sendall(
                        b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\nConnection: close\r\n\r\n{}"
                    )
                    peer.shutdown(socket.SHUT_WR)
                else:
                    release.wait(5)

        server = Thread(target=wait, daemon=True)
        server.start()
        try:
            with ThreadPoolExecutor(max_workers=1) as worker:
                result = worker.submit(
                    providers.https_post,
                    "unused.test",
                    "/",
                    {},
                    b"{}",
                    cancellation,
                    monotonic() + (1 if mode == "deadline" else 5),
                )
                assert arrived.wait(4)
                if mode == "reply":
                    assert result.result(timeout=4) == (200, None, b"{}")
                else:
                    if mode == "cancel":
                        cancellation.cancel()
                    with pytest.raises(ProviderError) as error:
                        result.result(timeout=4)
                    assert error.value.code == ("offline" if mode == "cancel" else "timeout")
        finally:
            release.set()
            server.join(timeout=5)
