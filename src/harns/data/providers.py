"""Acquisition port and immutable captures of library responses, not original HTTP bytes."""

import http.client
import ssl
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from time import monotonic
from typing import Protocol

import certifi

from harns.domain.instruments import AssetClass
from harns.domain.prices import BASIS, PriceRequest


@dataclass(frozen=True)
class Capabilities:
    venues: frozenset[str]
    assets: frozenset[AssetClass]
    intervals: frozenset[str] = frozenset({"1d"})
    basis: str = BASIS


class ProviderError(Exception):
    def __init__(self, reason: str, *, retryable: bool = False) -> None:
        super().__init__(reason)
        self.retryable = retryable


@dataclass(frozen=True)
class Capture:
    provider: str
    source: str
    adapter_version: str
    library_version: str
    symbol: str
    request: PriceRequest
    fetched_at: datetime
    currency: str
    timezone: str
    payload: bytes
    parameters: tuple[tuple[str, str], ...]
    volume_unit: str = "shares"
    metadata_json: str = "{}"
    price_unit: str = "quote-per-share"

    @property
    def digest(self) -> str:
        return sha256(self.payload).hexdigest()


class PriceProvider(Protocol):
    name: str
    capabilities: Capabilities

    def fetch(self, symbol: str, request: PriceRequest, timeout: float) -> Capture: ...


def read_provider_response(
    host: str,
    path: str,
    *,
    timeout: float,
    limit: int,
    body: bytes | None = None,
    authorization: str | None = None,
    accept: str = "application/json",
) -> tuple[int, bytes]:
    """Read from a caller-pinned HTTPS host without following redirects or using proxies."""
    headers = {"Accept": accept, "Connection": "close"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    if authorization is not None:
        headers["Authorization"] = authorization
    deadline = monotonic() + timeout
    connection = http.client.HTTPSConnection(
        host, timeout=timeout, context=ssl.create_default_context(cafile=certifi.where())
    )
    try:
        connection.connect()
        assert connection.sock is not None
        sock = connection.sock
        sock.settimeout(max(0.001, deadline - monotonic()))
        connection.request("POST" if body is not None else "GET", path, body, headers)
        with connection.getresponse() as response:
            if response.status != 200:
                return response.status, b""
            result = bytearray()
            while len(result) <= limit:
                remaining = deadline - monotonic()
                if remaining <= 0:
                    raise TimeoutError
                sock.settimeout(remaining)
                chunk = response.read1(min(65536, limit + 1 - len(result)))
                if not chunk:
                    return response.status, bytes(result)
                result.extend(chunk)
            raise ValueError("Provider response exceeded its size limit.")
    finally:
        connection.close()
