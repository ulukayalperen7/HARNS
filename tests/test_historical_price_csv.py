from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest

from harns.application.acquisition import Acquisition
from harns.application.snapshots import publish_acquisition
from harns.data.bist_calendar import bist_archived_calendar
from harns.data.historical_price_csv import read_historical_yahoo_csv
from harns.data.providers import Capture
from harns.domain.prices import PriceRequest
from harns.interfaces.desktop_api import DesktopAPI

HEADER = b"Date,Open,High,Low,Close,Adj Close,Volume\n"
ROW = b"2022-07-08,25,27,24,26,21,103\n"


def test_preserves_published_close_and_never_infers_dividends_or_availability() -> None:
    calendar = bist_archived_calendar()
    request = PriceRequest(uuid4(), date(2022, 7, 7), date(2022, 7, 13))
    assert calendar.sessions(request.start, request.end) == (date(2022, 7, 7), date(2022, 7, 8))
    assert calendar.is_half_day(date(2022, 7, 8))
    (bar,) = read_historical_yahoo_csv(HEADER + ROW, request, calendar)
    assert bar.close == Decimal(26) and bar.volume == Decimal(103)
    assert bar.dividend is None and bar.split is None and bar.known_at is None
    assert bar.timestamp is None


@pytest.mark.parametrize(
    "payload",
    [
        HEADER + ROW + ROW,
        HEADER + ROW.replace(b"07-08", b"07-11"),
        HEADER + ROW.replace(b",27,", b",25,"),
        HEADER + ROW.replace(b",103", b",1.5"),
        HEADER + ROW.replace(b",103", b",1_03"),
        HEADER + ROW.replace(b",21,", b",NaN,"),
        HEADER.replace(b"Adj Close", b"AdjClose") + ROW,
    ],
)
def test_rejects_invalid_archive_member(payload: bytes) -> None:
    request = PriceRequest(uuid4(), date(2022, 7, 1), date(2022, 8, 1))
    with pytest.raises(ValueError):
        read_historical_yahoo_csv(payload, request, bist_archived_calendar())


def test_desktop_archived_window_replays_without_promoting_prices(tmp_path: Path) -> None:
    api = DesktopAPI(tmp_path)
    request = PriceRequest(uuid4(), date(2022, 7, 8), date(2022, 7, 9))
    calendar = bist_archived_calendar()
    raw = HEADER + ROW
    capture = Capture(
        "fixture",
        "historical CSV fixture",
        "1",
        "1",
        "SYN.IS",
        request,
        datetime(2023, 1, 1, tzinfo=UTC),
        "TRY",
        calendar.timezone,
        raw,
        (),
    )
    acquisition = Acquisition(
        read_historical_yahoo_csv(raw, request, calendar),
        capture,
        (),
        (),
        venue="XIST",
        quote_asset="TRY",
    )
    snapshot = publish_acquisition(uuid4(), acquisition, api._artifacts, api._research)
    args = {
        "snapshot_id": str(snapshot.snapshot_id),
        "start": "2022-07-08",
        "end": "2022-07-08",
        "descriptive": True,
        "measurement": "ohlcv",
        "parameters": {},
    }
    accepted = api.measure_market_window(args)
    assert accepted["ok"], accepted
    assert accepted["data"]["measurements"][0]["bar"]["close"] == "26"
    assert (
        DesktopAPI(tmp_path).replay_market_window({"receipt_id": accepted["data"]["receipt_id"]})
        == accepted
    )
    strict = api.measure_market_window(args | {"descriptive": False})
    assert strict["data"]["measurements"] is None
    assert "point_in_time_eligibility_unverified" in strict["data"]["blocked"]
    assert not api.measure_market_window(args | {"start": "2021-12-31"})["ok"]
