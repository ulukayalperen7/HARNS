"""Public ECB format, storage, incremental refresh and deterministic replay."""

import csv
import io
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest

from harns.data import ecb
from harns.data.ecb import EcbDataError, read_ecb_rates
from harns.interfaces.desktop_api import DesktopAPI
from harns.interfaces.fx_markets import _fresh

_COLUMNS = (
    "KEY",
    "FREQ",
    "CURRENCY",
    "CURRENCY_DENOM",
    "EXR_TYPE",
    "EXR_SUFFIX",
    "TIME_PERIOD",
    "OBS_VALUE",
    "OBS_STATUS",
    "OBS_CONF",
    "UNIT",
    "UNIT_MULT",
    "TITLE",
)


def _csv(*entries: tuple[str, str, str]) -> bytes:
    out = io.StringIO(newline="")
    writer = csv.writer(out)
    writer.writerow(_COLUMNS)
    for ticker, day, value in entries:
        writer.writerow(
            (
                f"EXR.D.{ticker}.EUR.SP00.A",
                "D",
                ticker,
                "EUR",
                "SP00",
                "A",
                day,
                value,
                "A",
                "F",
                ticker,
                "0",
                f"{ticker} reference",
            )
        )
    return out.getvalue().encode()


def _ok(payload: dict[str, Any]) -> Any:
    assert payload["ok"], payload
    return payload["data"]


def _prices(start: str, end: str) -> dict[str, object]:
    return {
        "currency": "TRY",
        "start": start,
        "end": end,
        "attempt_id": str(uuid4()),
        "refresh": True,
    }


def test_dynamic_ecb_catalog_native_boundary_and_offline_replay(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    def transport(host: str, path: str, **kwargs: Any) -> tuple[int, bytes]:
        assert host == ecb.ECB_HOST and kwargs["accept"] == "text/csv"
        calls.append(path)
        if "lastNObservations" in path:
            return 200, _csv(("TRY", "2026-02-09", "52"), ("USD", "2026-02-09", "1.25"))
        assert "D.TRY.EUR.SP00.A" in path
        if "endPeriod=2026-02-09" in path:
            assert "startPeriod=2026-01-30" in path
            return 200, _csv(("TRY", "2026-02-03", "47"), ("TRY", "2026-02-09", "52"))
        return 200, _csv(("TRY", "2026-01-05", "40"), ("TRY", "2026-02-03", "48"))

    monkeypatch.setattr(ecb, "read_provider_response", transport)
    api = DesktopAPI(tmp_path)
    assert _ok(api.get_fx_catalog({"refresh": False}))["listings"] == []
    assert not calls
    discovery = _ok(api.get_fx_catalog({"refresh": True}))
    assert [item["symbol"] for item in discovery["listings"]] == ["EUR/TRY", "EUR/USD"]
    assert _ok(api.get_fx_catalog({"refresh": True})) == discovery
    first = _ok(api.get_fx_rates(_prices("2026-01-05", "2026-02-05")))["history"]
    assert _ok(api.get_fx_rates(_prices("2026-01-05", "2026-02-05")))["reused"]
    result = _ok(api.get_fx_rates(_prices("2026-01-05", "2026-02-09")))["history"]
    assert result["rows"] == [
        {"day": "2026-01-05", "rate": "40"},
        {"day": "2026-02-03", "rate": "47"},
        {"day": "2026-02-09", "rate": "52"},
    ]
    assert len(calls) == 3

    def offline(*args: object, **kwargs: object) -> tuple[int, bytes]:
        raise OSError("synthetic network outage")

    monkeypatch.setattr(ecb, "read_provider_response", offline)
    api = DesktopAPI(tmp_path)
    assert _ok(api.get_fx_catalog({"refresh": False})) == discovery
    old = _ok(api.get_fx_rates(_prices("2026-01-05", "2026-02-10")))
    assert old["history"]["rows"] == result["rows"] and old["warning"]
    report = _ok(
        api.analyze_fx_reference(
            {
                "snapshot_id": result["snapshot_id"],
                "attempt_id": str(uuid4()),
                "start": result["start"],
                "end": result["end"],
            }
        )
    )
    assert report["change_percent"] == "30.0"
    reopened = DesktopAPI(tmp_path)
    assert _ok(reopened.replay_fx_reference({"run_id": report["run_id"]})) == report
    assert _ok(reopened.get_fx_reports())[0]["run_id"] == report["run_id"]
    assert _ok(reopened.get_workspace())["snapshots"] == []
    assert (
        _ok(reopened.get_fx_rates(_prices("2026-01-05", "2026-02-09") | {"refresh": False}))[
            "history"
        ]
        == result
    )
    original = reopened._research.get_snapshot(UUID(first["snapshot_id"]))
    (tmp_path / "artifacts" / original.capture.key).write_bytes(b"changed")
    assert not reopened.replay_fx_reference({"run_id": report["run_id"]})["ok"]


def test_ecb_rejects_duplicates_wrong_currency_and_unavailable_dates() -> None:
    start, end = date(2026, 1, 5), date(2026, 1, 7)
    item = ("TRY", "2026-01-05", "42.1")
    with pytest.raises(EcbDataError, match="duplicate"):
        read_ecb_rates(_csv(item, item), "TRY", start, end)
    with pytest.raises(EcbDataError, match="incompatible series"):
        read_ecb_rates(_csv(item), "USD", start, end)
    with pytest.raises(EcbDataError, match="out-of-range"):
        read_ecb_rates(_csv(("TRY", "2026-01-08", "42")), "TRY", start, end)
    assert read_ecb_rates(b"", "TRY", start, end) == ()


def test_current_rate_cache_checks_after_the_publication_window() -> None:
    captured = datetime(2026, 12, 30, 14, 0, tzinfo=UTC)
    after_release = datetime(2026, 12, 30, 15, 31, tzinfo=UTC)
    ttl = timedelta(hours=4)
    assert _fresh(captured + timedelta(minutes=30), captured, ttl, current=True)
    assert not _fresh(after_release, captured, ttl, current=True)
    assert _fresh(after_release, captured, ttl, current=False)
