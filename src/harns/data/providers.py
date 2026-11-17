"""Acquisition port and immutable captures of library responses, not original HTTP bytes."""

from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from typing import Protocol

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
