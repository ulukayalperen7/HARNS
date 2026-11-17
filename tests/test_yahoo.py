"""Exercise the real Yahoo adapter against an injected SDK response."""

from typing import Any

import pytest

from harns.data.yahoo import YahooPrices
from tests.test_acquisition import setup


class Frame:
    empty = False
    columns = type("Columns", (), {"nlevels": 1})()
    index = [type("Label", (), {"isoformat": lambda self: "2026-11-02T00:00:00+03:00"})()]

    def to_json(self, **kwargs: object) -> str:
        return '[{"Open":10,"High":12,"Low":9,"Close":11,"Volume":100,"Adj Close":8}]'


def test_adapter_flags_and_adjusted_close_is_not_used(monkeypatch: pytest.MonkeyPatch) -> None:
    import yfinance  # type: ignore[import-untyped]

    recorded: dict[str, Any] = {}

    class Ticker:
        history_metadata = {
            "symbol": "SYN.IS",
            "exchangeName": "IST",
            "currency": "TRY",
            "exchangeTimezoneName": "Europe/Istanbul",
            "instrumentType": "EQUITY",
        }

        def __init__(self, symbol: str) -> None:
            recorded["symbol"] = symbol

        def history(self, **kwargs: object) -> Frame:
            recorded.update(kwargs)
            return Frame()

    monkeypatch.setattr(yfinance, "Ticker", Ticker)
    _, request = setup()
    capture = YahooPrices().fetch("SYN.IS", request, 7)
    from harns.data.normalization import normalize

    assert normalize(capture)[0].close == 11
    assert recorded["auto_adjust"] is False
    assert recorded["back_adjust"] is False
    assert recorded["repair"] is False
    assert recorded["actions"] is True
    assert recorded["end"] == "2026-11-04"
    assert recorded["timeout"] == 7
    assert b'"Adj Close": 8' in capture.payload


@pytest.mark.parametrize(
    "mode,reason,retryable",
    [
        ("rate", "rate_limit", True),
        ("missing", "unavailable_or_empty", False),
        ("malformed", "invalid_response_format", False),
        ("asset", "unsupported_instrument_type", False),
    ],
)
def test_provider_failures_are_classified(
    monkeypatch: pytest.MonkeyPatch,
    mode: str,
    reason: str,
    retryable: bool,
) -> None:
    import yfinance
    from yfinance.exceptions import YFPricesMissingError, YFRateLimitError  # type: ignore[import-untyped]

    from harns.data.providers import ProviderError

    class Ticker:
        history_metadata = {
            "symbol": "SYN.IS",
            "exchangeName": "IST",
            "currency": "TRY",
            "exchangeTimezoneName": "Europe/Istanbul",
            "instrumentType": "CRYPTOCURRENCY" if mode == "asset" else "EQUITY",
        }

        def __init__(self, symbol: str) -> None:
            pass

        def history(self, **kwargs: object) -> Frame:
            if mode == "rate":
                raise YFRateLimitError()
            if mode == "missing":
                raise YFPricesMissingError("SYN.IS", "restricted remote text")
            if mode == "malformed":

                class Broken(Frame):
                    def to_json(self, **kwargs: object) -> str:
                        raise ValueError("restricted remote text")

                return Broken()
            return Frame()

    monkeypatch.setattr(yfinance, "Ticker", Ticker)
    _, request = setup()
    with pytest.raises(ProviderError) as raised:
        YahooPrices().fetch("SYN.IS", request, 10)
    assert str(raised.value) == reason
    assert raised.value.retryable is retryable
