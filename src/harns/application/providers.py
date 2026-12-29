"""Bounded structured completions over the providers' official HTTPS endpoints."""

import http.client
import io
import json
import re
import socket
import ssl
from collections.abc import Callable
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from math import ceil
from time import monotonic
from typing import Any, BinaryIO

import certifi

from harns.application.local_chat import ChatCancellation

PROVIDERS = {
    "openai": ("OpenAI", "api.openai.com", "/v1/responses"),
    "anthropic": ("Anthropic", "api.anthropic.com", "/v1/messages"),
}
OUTPUT_TOKENS = 512
MAX_REQUEST_BYTES = 24 * 1024
MAX_RESPONSE_BYTES = 128 * 1024
REQUEST_TIMEOUT = 40.0
Usage = Callable[[int, int], None]
Transport = Callable[
    [str, str, dict[str, str], bytes, ChatCancellation, float], tuple[int, str | None, bytes]
]


class ProviderError(ValueError):
    """Only locally authored provider errors are displayed to users."""

    def __init__(self, code: str, *, retry_after: int = 0) -> None:
        self.code = code
        self.retry_after = retry_after
        super().__init__(
            {
                "credentials": "The provider rejected the key. Check its permissions in Settings.",
                "model": "Check whether the configured model supports structured output.",
                "rate_limit": "The provider is limiting requests. Wait before sending again.",
                "timeout": "The provider request timed out. Check your connection and try again.",
                "offline": "The provider could not be reached. Check the connection and status.",
                "response": "The provider did not return a usable structured answer.",
                "evidence": "Attach a verified weekday or technical-event report with results.",
                "verification": "The report could not be verified. Reopen it and try again.",
            }[code]
        )


def provider_name(value: object) -> str:
    if not isinstance(value, str) or value not in PROVIDERS:
        raise ValueError("Select a supported provider.")
    return value


def provider_model(value: object) -> str:
    if (
        not isinstance(value, str)
        or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}", value) is None
    ):
        raise ValueError("Enter a supported provider model ID.")
    return value


def provider_key(value: object) -> str:
    if not isinstance(value, str) or re.fullmatch(r"[\x21-\x7e]{8,512}", value) is None:
        raise ValueError("Enter a valid API key.")
    return value


def _decode(raw: bytes | str) -> Any:
    def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON field")
            result[key] = value
        return result

    def invalid(value: str) -> Any:
        raise ValueError("Non-finite JSON value")

    try:
        return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)
    except (ValueError, RecursionError):
        raise ProviderError("response") from None


class _ProviderConnection(http.client.HTTPSConnection):
    def __init__(self, host: str, cancellation: ChatCancellation, deadline: float) -> None:
        super().__init__(
            host, timeout=None, context=ssl.create_default_context(cafile=certifi.where())
        )
        self._cancellation = cancellation
        self._deadline = deadline

    def _connect_timeout(self) -> float:
        remaining = self._deadline - monotonic()
        if remaining <= 0:
            raise ProviderError("timeout")
        return min(10.0, remaining)

    def connect(self) -> None:
        self._cancellation._check()
        self.timeout = self._connect_timeout()
        super().connect()
        self._cancellation._attach(self)
        # DNS and TLS setup can finish after the response budget has elapsed.
        timeout = self._connect_timeout()
        if self.sock is not None:
            self.sock.settimeout(timeout)


class _ResponseReader(io.RawIOBase):
    """Poll between reads so Stop also interrupts Winsock's timed receive."""

    def __init__(
        self, sock: socket.socket, handle: BinaryIO, cancellation: ChatCancellation, deadline: float
    ) -> None:
        super().__init__()
        self._socket = sock
        self._handle = handle
        self._cancellation = cancellation
        self._deadline = deadline
        self._socket.settimeout(0.25)

    def readable(self) -> bool:
        return True

    def readinto(self, buffer: Any) -> int:
        while True:
            if monotonic() >= self._deadline:
                raise ProviderError("timeout")
            if self._cancellation.cancelled:
                raise ProviderError("offline")
            try:
                return self._socket.recv_into(buffer)
            except TimeoutError:
                continue

    def close(self) -> None:
        try:
            self._handle.close()
        finally:
            super().close()


def https_post(
    host: str,
    path: str,
    headers: dict[str, str],
    body: bytes,
    cancellation: ChatCancellation,
    deadline: float,
) -> tuple[int, str | None, bytes]:
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise ProviderError("timeout")
    connection = _ProviderConnection(host, cancellation, deadline)

    class Response(http.client.HTTPResponse):
        def __init__(self, sock: socket.socket, **kwargs: Any) -> None:
            super().__init__(sock, **kwargs)
            if self.fp is not None:
                # Keep http.client's socket file alive when the server closes its HTTP connection.
                self.fp = io.BufferedReader(_ResponseReader(sock, self.fp, cancellation, deadline))

    connection.response_class = Response
    try:
        connection.request("POST", path, body=body, headers=headers)
        with connection.getresponse() as response:
            cancellation._check()
            if response.status != 200:
                return response.status, response.getheader("Retry-After"), b""
            data = bytearray()
            while len(data) <= MAX_RESPONSE_BYTES:
                cancellation._check()
                chunk = response.read1(min(8192, MAX_RESPONSE_BYTES + 1 - len(data)))
                if not chunk:
                    return response.status, None, bytes(data)
                data.extend(chunk)
            raise ProviderError("response")
    except TimeoutError:
        raise ProviderError("timeout") from None
    except (OSError, http.client.HTTPException):
        raise ProviderError("timeout" if monotonic() >= deadline else "offline") from None
    except ValueError:
        if monotonic() >= deadline:
            raise ProviderError("timeout") from None
        raise
    finally:
        connection.close()
        cancellation._attach(None)


def _retry_seconds(raw: str | None) -> int:
    if raw is None:
        return 30
    if re.fullmatch(r"[0-9]{1,8}", raw.strip()):
        return max(1, min(86400, int(raw)))
    try:
        retry = parsedate_to_datetime(raw)
        seconds = ceil((retry - datetime.now(UTC)).total_seconds())
    except (TypeError, ValueError, OverflowError):
        return 30
    return max(1, min(86400, seconds))


def _response_text(provider: str, result: dict[str, Any]) -> str:
    texts = []
    if provider == "openai":
        if result.get("status") != "completed" or not isinstance(result.get("output"), list):
            raise ProviderError("response")
        for item in result["output"]:
            if isinstance(item, dict) and item.get("type") == "reasoning":
                continue
            if (
                not isinstance(item, dict)
                or item.get("type") != "message"
                or item.get("role") != "assistant"
                or item.get("status") != "completed"
                or not isinstance(item.get("content"), list)
            ):
                raise ProviderError("response")
            for block in item["content"]:
                if not isinstance(block, dict) or block.get("type") != "output_text":
                    raise ProviderError("response")
                texts.append(block.get("text"))
    else:
        blocks = result.get("content")
        if (
            result.get("type") != "message"
            or result.get("role") != "assistant"
            or result.get("stop_reason") != "end_turn"
            or not isinstance(blocks, list)
            or len(blocks) != 1
            or not isinstance(blocks[0], dict)
            or blocks[0].get("type") != "text"
        ):
            raise ProviderError("response")
        texts.append(blocks[0].get("text"))
    if len(texts) != 1 or not isinstance(texts[0], str):
        raise ProviderError("response")
    return texts[0]


class StructuredProvider:
    def __init__(self, transport: Transport = https_post) -> None:
        self._transport = transport

    def complete(
        self,
        provider: str,
        model: str,
        key: str,
        instructions: str,
        data: dict[str, Any],
        schema: dict[str, Any],
        cancellation: ChatCancellation,
        deadline: float,
        usage: Usage,
    ) -> dict[str, Any]:
        _, host, path = PROVIDERS[provider_name(provider)]
        user = json.dumps(data, ensure_ascii=False, allow_nan=False)
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        payload: dict[str, Any] = {"model": provider_model(model)}
        if provider == "openai":
            headers["Authorization"] = "Bearer " + provider_key(key)
            payload.update(
                instructions=instructions,
                input=[{"role": "user", "content": user}],
                max_output_tokens=OUTPUT_TOKENS,
                store=False,
                text={
                    "format": {
                        "type": "json_schema",
                        "name": "harns_selection",
                        "strict": True,
                        "schema": schema,
                    }
                },
            )
        else:
            headers.update({"x-api-key": provider_key(key), "anthropic-version": "2023-06-01"})
            payload.update(
                system=instructions,
                messages=[{"role": "user", "content": user}],
                max_tokens=OUTPUT_TOKENS,
                output_config={"format": {"type": "json_schema", "schema": schema}},
            )
        body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode()
        if len(body) > MAX_REQUEST_BYTES:
            raise ValueError(
                "The question and selected evidence exceed the provider request limit."
            )
        cancellation._check()
        if monotonic() >= deadline:
            raise ProviderError("timeout")
        status, retry, raw = self._transport(host, path, headers, body, cancellation, deadline)
        if monotonic() >= deadline or status == 408:
            raise ProviderError("timeout")
        if status in {401, 403}:
            raise ProviderError("credentials")
        if status in {429, 529}:
            raise ProviderError("rate_limit", retry_after=_retry_seconds(retry))
        if status in {400, 404, 422}:
            raise ProviderError("model")
        if status >= 500:
            raise ProviderError("offline")
        if status != 200 or len(raw) > MAX_RESPONSE_BYTES:
            raise ProviderError("response")
        result = _decode(raw)
        if not isinstance(result, dict):
            raise ProviderError("response")
        tokens = result.get("usage")
        if not isinstance(tokens, dict):
            raise ProviderError("response")
        incoming, outgoing = tokens.get("input_tokens"), tokens.get("output_tokens")
        if (
            type(incoming) is not int
            or not 0 <= incoming <= 10_000_000
            or type(outgoing) is not int
            or not 0 <= outgoing <= OUTPUT_TOKENS
        ):
            raise ProviderError("response")
        usage(incoming, outgoing)
        cancellation._check()
        answer = _decode(_response_text(provider, result))
        if not isinstance(answer, dict):
            raise ProviderError("response")
        return answer
