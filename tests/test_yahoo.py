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
