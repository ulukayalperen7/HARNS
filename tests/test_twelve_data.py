"""Licensed price acquisition transport fixtures with real SQLite and replay."""

import json
from datetime import date, datetime, timedelta, tzinfo
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from uuid import UUID, uuid4

import pytest

from harns.data import twelve_data
from harns.data.twelve_data import TWELVE_DATA
from harns.domain.prices import BASIS, UNADJUSTED_BASIS
from harns.interfaces.desktop_api import DesktopAPI

_KEY = "test-only-" + "market-account"
_START = date(2026, 1, 5)
_END = date(2026, 1, 8)


class Keys:
    def __init__(self) -> None:
        self.values: dict[str, str] = {}

    def has(self, provider: str) -> bool:
        return provider in self.values

    def read(self, provider: str) -> str:
        return self.values[provider]

    def write(self, provider: str, key: str) -> None:
        self.values[provider] = key

    def remove(self, provider: str) -> None:
        self.values.pop(provider, None)


def _request() -> dict[str, object]:
    return {
        "attempt_id": str(uuid4()),
        "symbol": "THYAO",
        "start": _START.isoformat(),
        "end": _END.isoformat(),
        "basis": BASIS,
        "authorized": True,
    }


def _response() -> dict[str, object]:
    return {
        "status": "ok",
        "meta": {
            "mic_code": "XIST",
            "exchange_timezone": "Europe/Istanbul",
            "symbol": "THYAO",
            "interval": "1day",
            "type": "Common Stock",
            "currency": "TRY",
        },
        "values": [
            {
                "datetime": str(day),
                "open": "50.10",
                "high": "51",
                "low": "49",
                "close": "50.125",
                "volume": "300",
            }
            for day in (date(2026, 1, 5), date(2026, 1, 6), date(2026, 1, 7))
        ],
    }


def test_licensed_feed_prefers_complete_source_separated_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    keys = Keys()
    api = DesktopAPI(tmp_path, market_keys=keys)
    replies = []
    raw = json.dumps(_response()).encode()

    def feed(host: str, path: str, **kwargs: object) -> tuple[int, bytes]:
        assert host == "api.twelvedata.com" and _KEY not in path
        assert kwargs["authorization"] == "apikey " + _KEY
        params = parse_qs(urlsplit(path).query)
        assert params["mic_code"] == ["XIST"] and params["end_date"] == ["2026-01-07"]
        replies.append(params["adjust"])
        return 200, raw

    monkeypatch.setattr(twelve_data, "read_provider_response", feed)
    assert not api.retrieve_licensed_market_prices(_request())["ok"]
    configured = api.set_market_data_key({"api_key": _KEY})
    assert configured["data"]["twelve_data_configured"] is True
    assert _KEY not in str(configured)
    assert not api.retrieve_licensed_market_prices(_request() | {"authorized": False})["ok"]
    assert not replies

    request = _request()
    first = api.retrieve_licensed_market_prices(request)
    assert first["ok"], first
    captured = first["data"]["snapshot"]
    assert captured["provider"] == TWELVE_DATA and captured["delivery"] == "end_of_day"
    assert captured["row_count"] == 3 and not first["data"]["reused"]
    reopened = DesktopAPI(tmp_path, market_keys=keys)
    cached = reopened.retrieve_licensed_market_prices(_request())
    assert cached["data"]["reused"] and cached["data"]["snapshot"] == captured
    assert reopened.retrieve_licensed_market_prices(request)["data"]["reused"]
    assert not reopened.retrieve_licensed_market_prices(request | {"basis": UNADJUSTED_BASIS})["ok"]
    assert replies == [["splits"]]
    raw_prices = reopened.retrieve_licensed_market_prices(_request() | {"basis": UNADJUSTED_BASIS})
    assert raw_prices["ok"] and not raw_prices["data"]["reused"]
    assert replies == [["splits"], ["none"]]

    manifest = reopened._research.get_snapshot(UUID(captured["snapshot_id"]))
    assert reopened._artifacts.read(manifest.capture) == raw
    assert _KEY not in manifest.details_json
    assert api.set_market_data_key({"api_key": None})["data"]["twelve_data_configured"] is False
    offline = DesktopAPI(tmp_path)
    chart = offline.get_asset_history(
        {
            "snapshot_id": captured["snapshot_id"],
            "start": str(_START),
            "as_of": "2026-01-07",
            "compare_snapshot_id": None,
        }
    )
    assert chart["ok"] and chart["data"]["rows"][-1]["close"] == "50.125"


def test_provider_failure_leaves_saved_capture_and_rate_limits_retry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = DesktopAPI(tmp_path, market_keys=Keys())
    assert api.set_market_data_key({"api_key": _KEY})["ok"]
    responses = iter(
        [
            (200, json.dumps(_response()).encode()),
            (401, b"vendor error text and unexpected details"),
            (429, b""),
        ]
    )
    calls: list[int] = []

    def fetch(*args: object, **kwargs: object) -> tuple[int, bytes]:
        calls.append(1)
        return next(responses)

    monkeypatch.setattr(twelve_data, "read_provider_response", fetch)
    assert api.retrieve_licensed_market_prices(_request())["ok"]
    second = _request() | {"basis": UNADJUSTED_BASIS}
    auth = api.retrieve_licensed_market_prices(second)
    assert not auth["ok"] and "entitlement" in auth["error"]["message"]
    assert "vendor error text" not in str(auth)
    assert api.retrieve_licensed_market_prices(second)["error"]["code"] == "price_rate_limit"
    assert api.retrieve_licensed_market_prices(second)["error"]["code"] == "price_rate_limit"
    assert len(calls) == 3
    assert len(api.get_asset_sources({"symbol": "THYAO"})["data"]["snapshots"]) == 1


def test_expired_capture_is_retained_but_refresh_fetches_a_new_vintage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class TwoDaysAgo:
        @classmethod
        def now(cls, tz: tzinfo | None = None) -> datetime:
            return datetime.now(tz) - timedelta(days=2)

    api = DesktopAPI(tmp_path, market_keys=Keys())
    assert api.set_market_data_key({"api_key": _KEY})["ok"]
    payload = json.dumps(_response()).encode()
    monkeypatch.setattr(twelve_data, "read_provider_response", lambda *a, **k: (200, payload))
    with monkeypatch.context() as fixture:
        fixture.setattr(twelve_data, "datetime", TwoDaysAgo)
        old = api.retrieve_licensed_market_prices(_request())["data"]["snapshot"]
    new = api.retrieve_licensed_market_prices(_request())
    assert new["ok"] and not new["data"]["reused"]
    fresh = new["data"]["snapshot"]
    assert datetime.fromisoformat(fresh["fetched_at"]) > datetime.fromisoformat(old["fetched_at"])
    history = api.get_asset_sources({"symbol": "THYAO"})["data"]["snapshots"]
    assert [item["snapshot_id"] for item in history] == [fresh["snapshot_id"], old["snapshot_id"]]
    assert len(list((tmp_path / "artifacts").iterdir())) == 2


@pytest.mark.parametrize("condition", ["duplicate", "missing", "venue", "echo"])
def test_invalid_provider_payloads_do_not_seed_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, condition: str
) -> None:
    api = DesktopAPI(tmp_path, market_keys=Keys())
    assert api.set_market_data_key({"api_key": _KEY})["ok"]
    reply = _response()
    rows = reply["values"]
    assert isinstance(rows, list)
    if condition == "duplicate":
        rows.insert(0, rows[0])
    if condition == "missing":
        rows.pop()
    if condition == "venue":
        meta = reply["meta"]
        assert isinstance(meta, dict)
        meta["mic_code"] = "XNAS"
    if condition == "echo":
        reply["unexpected"] = _KEY
    calls: list[int] = []

    def feed(*args: object, **kwargs: object) -> tuple[int, bytes]:
        calls.append(1)
        return 200, json.dumps(reply).encode()

    monkeypatch.setattr(twelve_data, "read_provider_response", feed)
    first = api.retrieve_licensed_market_prices(_request())
    second = api.retrieve_licensed_market_prices(_request())
    assert len(calls) == 2
    if condition in {"duplicate", "missing"}:
        assert second["ok"] and not second["data"]["reused"]
        item = first["data"]["snapshot"]
        assert item["rejected"] == (condition == "duplicate")
        assert any(
            row["code"] == ("duplicate" if condition == "duplicate" else "missing_session")
            for row in item["diagnostics"]
        )
    else:
        assert not first["ok"] and not second["ok"]
        assert api.get_asset_sources({"symbol": "THYAO"})["data"]["snapshots"] == []
        assert not any((tmp_path / "artifacts").iterdir())
