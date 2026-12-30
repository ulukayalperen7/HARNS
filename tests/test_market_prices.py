"""Exercise the Markets data path through real SQLite and a local artifact store."""

import json
from base64 import b64encode
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from harns.analytics.weekday import WeekdayConfig
from harns.application.weekday_requests import WeekdayRequest
from harns.data.bist_calendar import bist_calendar
from harns.data.listings import ListingError, bist_directory
from harns.data.providers import Capture, ProviderError
from harns.data.yahoo import YahooPrices
from harns.domain.prices import BASIS, UNADJUSTED_BASIS, PriceRequest
from harns.interfaces.desktop_api import DesktopAPI

_START = date(2026, 1, 5)
_END = date(2026, 2, 7)
_SYMBOL = "GARAN"
_HEADER = b"Date,Open,High,Low,Close,Volume\n"


def _csv() -> bytes:
    sessions = bist_calendar().sessions(_START, _END)
    rows = [f"{day},{100 + n},{101 + n},{100 + n},{101 + n},300" for n, day in enumerate(sessions)]
    return _HEADER + ("\n".join(rows) + "\n").encode()


def _request() -> dict[str, object]:
    return {
        "attempt_id": str(uuid4()),
        "symbol": _SYMBOL,
        "start": _START.isoformat(),
        "end": _END.isoformat(),
        "authorized": True,
    }


def test_directory_identifies_renames_without_splicing_series() -> None:
    directory = bist_directory()
    old = directory.resolve("KOZAL")
    assert old == directory.resolve("TRALT")
    assert old.identity == directory.resolve("TRALT.IS").identity
    assert old.provider_symbol("yahoo", date(2025, 11, 20), date(2025, 11, 24)) == "KOZAL.IS"
    assert old.provider_symbol("yahoo", date(2025, 11, 24), date(2025, 11, 25)) == "TRALT.IS"
    with pytest.raises(ListingError, match="one ticker assignment"):
        old.provider_symbol("yahoo", date(2025, 11, 20), date(2025, 11, 25))
    retired = directory.resolve("KIPA")
    assert retired.listing_status == "delisted"
    assert retired != directory.resolve("MGROS")
    with pytest.raises(ListingError, match="delisted"):
        retired.provider_symbol("yahoo", _START, _END)
    with pytest.raises(ListingError, match="No instrument matches"):
        directory.resolve("AAPL")


def test_offline_market_csv_chart_analysis_and_offline_replay(tmp_path: Path) -> None:
    api = DesktopAPI(tmp_path)
    catalog = api.get_asset_catalog()["data"]
    assert any(item["name"] == "Garanti BBVA" for item in catalog["assets"])
    assert api.set_asset_watched({"symbol": _SYMBOL, "watched": True})["ok"]
    contents = _csv()
    request = _request() | {
        "basis": BASIS,
        "source": "Synthetic licensed-format fixture",
        "csv": b64encode(contents).decode(),
    }
    assert not api.import_market_prices(request | {"authorized": False})["ok"]
    assert not api.import_market_prices(
        request | {"csv": b64encode(contents + b"2026-02-06,10,11,10,10,123\n").decode()}
    )["ok"]
    assert api.get_asset_sources({"symbol": _SYMBOL})["data"]["snapshots"] == []
    saved = api.import_market_prices(request)
    assert saved["ok"], saved
    assert api.import_market_prices(request) == saved
    assert not api.import_market_prices(request | {"source": "A different declaration"})["ok"]
    snapshot = saved["data"]["snapshot"]
    assert snapshot["row_count"] == len(bist_calendar().sessions(_START, _END))
    assert _SYMBOL in api.get_asset_catalog()["data"]["symbols_with_prices"]

    reopened = DesktopAPI(tmp_path)
    history_request = {
        "snapshot_id": snapshot["snapshot_id"],
        "start": _START.isoformat(),
        "as_of": "2026-02-06",
        "compare_snapshot_id": None,
    }
    chart = reopened.get_asset_history(history_request)
    assert chart["ok"] and chart["data"]["missing_sessions"] == 0
    assert chart["data"]["rows"][0]["close"] == "101"
    assert chart["data"]["study_calendar_matches"]
    manifest = reopened._research.get_snapshot(UUID(snapshot["snapshot_id"]))
    assert manifest.instrument_id == bist_directory().resolve(_SYMBOL).identity
    assert reopened._artifacts.read(manifest.capture) == contents
    assert not manifest.point_in_time_eligible

    study = reopened.start_weekday(
        {
            "attempt_id": str(uuid4()),
            "request": WeekdayRequest(
                manifest.snapshot_id,
                WeekdayConfig(_START, date(2026, 1, 22), date(2026, 2, 6), Decimal(0)),
                True,
            ).to_dict(),
        }
    )
    assert study["ok"], study
    run = study["data"]["view"]["run"]["run_id"]
    final = DesktopAPI(tmp_path)
    assert final.inspect_run(run) == study
    assert not final.close_study_run({"run_id": run})["ok"]
    assert final.get_asset_sources({"symbol": _SYMBOL})["data"]["studies"][0]["run_id"] == run

    raw = final.import_market_prices(
        request | {"attempt_id": str(uuid4()), "basis": UNADJUSTED_BASIS}
    )
    assert raw["ok"], raw
    raw_chart = final.get_asset_history(
        history_request
        | {
            "snapshot_id": raw["data"]["snapshot"]["snapshot_id"],
        }
    )
    assert raw_chart["ok"] and not raw_chart["data"]["study_calendar_matches"]


def test_authorized_network_boundary_and_recent_cache(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    api = DesktopAPI(tmp_path)
    calls: list[str] = []

    def fetch(self: YahooPrices, alias: str, request: PriceRequest, timeout: float) -> Capture:
        calls.append(alias)
        bars = [
            {
                "label": session.isoformat() + "T00:00:00+03:00",
                "Open": 15,
                "High": 17,
                "Low": 15,
                "Close": 16,
                "Volume": 100,
            }
            for session in bist_calendar().sessions(request.start, request.end)
        ]
        return Capture(
            "yahoo",
            "synthetic transport fixture",
            "fixture",
            "fixture",
            alias,
            request,
            datetime.now(UTC),
            "TRY",
            "Europe/Istanbul",
            json.dumps(bars).encode(),
            (),
        )

    monkeypatch.setattr(YahooPrices, "fetch", fetch)
    assert not api.retrieve_market_prices(_request() | {"authorized": False})["ok"]
    assert not api.retrieve_market_prices(_request() | {"symbol": "UNKNOWN"})["ok"]
    assert not calls
    first = api.retrieve_market_prices(_request())
    assert first["ok"], first
    assert not first["data"]["reused"]
    second = api.retrieve_market_prices(_request())
    assert second["data"]["reused"]
    assert second["data"]["snapshot"] == first["data"]["snapshot"]
    assert calls == ["GARAN.IS"]


def test_rate_limit_is_not_retried_by_the_adapter_or_adjacent_requests(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    api = DesktopAPI(tmp_path)
    calls: list[str] = []

    def fetch(self: YahooPrices, alias: str, request: PriceRequest, timeout: float) -> Capture:
        calls.append(alias)
        raise ProviderError("rate_limit", retryable=True)

    monkeypatch.setattr(YahooPrices, "fetch", fetch)
    for symbol in ("GARAN", "THYAO"):
        response = api.retrieve_market_prices(_request() | {"symbol": symbol})
        assert response["error"]["code"] == "price_rate_limit"
    assert calls == ["GARAN.IS"]
