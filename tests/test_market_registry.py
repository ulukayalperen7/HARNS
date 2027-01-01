"""Listing updates exercised through the desktop boundary and persistent catalog."""

from base64 import b64encode
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import pytest

from harns.data.listings import ListingError, bist_directory
from harns.interfaces.cli import main
from harns.interfaces.desktop_api import DesktopAPI
from harns.storage.sqlite_connection import connect

_HEADER = "ISIN,FIGI,Ticker,Name,Status,EffectiveDate,PreviousTicker\n"


def _update(rows: str) -> dict[str, object]:
    return {
        "source": "Synthetic exchange notice for tests",
        "source_date": "2026-07-01",
        "csv": b64encode((_HEADER + rows).encode()).decode(),
        "authorized": True,
    }


def test_registry_retains_identity_ticker_assignments_and_watchlist(tmp_path: Path) -> None:
    api = DesktopAPI(tmp_path)
    original = bist_directory().resolve("GARAN")
    assert api.set_asset_watched({"symbol": "GARAN", "watched": True})["ok"]
    rename = _update("TRAGARAN91N1,,YGRAN,Test Bank,listed,2026-04-20,GARAN\n")
    with ThreadPoolExecutor(max_workers=2) as pool:
        peers = [DesktopAPI(tmp_path), DesktopAPI(tmp_path)]
        results = list(pool.map(lambda peer: peer.sync_market_registry(rename), peers))
    assert sorted(reply["data"]["changed"] for reply in results) == [0, 1]
    reopened = DesktopAPI(tmp_path)
    registry = reopened._instruments.directory()
    instrument = registry.resolve("YGRAN")
    assert instrument.identity == original.identity
    assert instrument == registry.resolve("GARAN.IS")
    assert instrument.provider_symbol("yahoo", date(2026, 4, 17), date(2026, 4, 20)) == "GARAN.IS"
    assert instrument.provider_symbol("yahoo", date(2026, 4, 20), date(2026, 4, 21)) == "YGRAN.IS"
    with pytest.raises(ListingError, match="single verified ticker"):
        instrument.provider_symbol("yahoo", date(2026, 4, 17), date(2026, 4, 21))
    assert reopened.get_asset_catalog()["data"]["watched_symbols"] == ["YGRAN"]

    retirement = _update("TRAGARAN91N1,,YGRAN,Test Bank,delisted,2026-06-01,\n")
    assert reopened.sync_market_registry(retirement)["ok"]
    assert not reopened.sync_market_registry(
        _update("TRAGARAN91N1,,YGRAN,Outdated record,listed,2026-05-20,\n")
    )["ok"]
    assert reopened._instruments.directory().resolve("GARAN").listing_status == "delisted"
    assert reopened.set_asset_watched({"symbol": "YGRAN", "watched": False})["ok"]
    assert reopened.get_asset_catalog()["data"]["watched_symbols"] == []


def test_registry_updates_atomically_and_preserves_bootstrap(tmp_path: Path) -> None:
    api = DesktopAPI(tmp_path)
    new_listing = ",BBG000BZLRX0,XNEW,Example \u0130\u015fletme,listed,2026-01-02,\n"
    invalid_merge = "US0378331005,,ASELS,Wrong issuer,listed,2026-02-01,\n"
    assert not api.sync_market_registry(_update(new_listing + invalid_merge))["ok"]
    assert not api.sync_market_registry(_update(new_listing) | {"authorized": False})["ok"]
    assert api.get_asset_catalog()["data"]["listing_sync_at"] is None
    assert api.sync_market_registry(_update(new_listing))["data"]["changed"] == 1
    directory = DesktopAPI(tmp_path)._instruments.directory()
    assert directory.resolve("XNEW").name == "Example \u0130\u015fletme"
    assert directory.resolve("ASELS") == bist_directory().resolve("ASELS")
    with connect(tmp_path / "harns.sqlite") as db:
        sync = db.execute("SELECT source, payload_digest FROM market_registry_sync").fetchall()
    assert len(sync) == 1 and len(sync[0]["payload_digest"]) == 64


def test_discovery_preserves_last_verified_data_on_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from harns.data import market_reference

    def success(*args: object, **kwargs: object) -> tuple[int, bytes]:
        return 200, (
            b'{"data":[{"figi":"BBG000BZLRX0","ticker":"GARFA","name":"GARANTI FAKTORING",'
            b'"exchCode":"TI","securityType2":"Common Stock","marketSector":"Equity"}]}'
        )

    api = DesktopAPI(tmp_path)
    monkeypatch.setattr(market_reference, "read_provider_response", success)
    query = {"query": "GARFA", "authorized": True}
    assert not api.discover_market_instruments(query | {"authorized": False})["ok"]
    assert api.discover_market_instruments(query)["data"]["changed"] == 1
    discovered = api._instruments.directory().resolve("GARFA")
    assert discovered.listing_status == "unverified"
    assert api.set_asset_watched({"symbol": "GARFA", "watched": True})["ok"]
    assert api.discover_market_instruments(query)["data"]["changed"] == 0
    monkeypatch.setattr(market_reference, "read_provider_response", lambda *a, **k: (429, b""))
    assert not api.discover_market_instruments(query)["ok"]
    assert DesktopAPI(tmp_path)._instruments.directory().resolve("GARFA") == discovered
    assert api.sync_market_registry(
        _update(",BBG000BZLRX0,XGARF,Verified name,listed,2026-01-01,GARFA\n")
    )["ok"]
    assert api._instruments.directory().resolve("GARFA").identity == discovered.identity
    assert api._instruments.directory().resolve("GARFA").listing_status == "listed"
    assert api.get_asset_catalog()["data"]["watched_symbols"] == ["XGARF"]


def test_operator_can_apply_an_authorized_export_via_cli(tmp_path: Path) -> None:
    DesktopAPI(tmp_path)
    export = tmp_path / "bist-security-list.csv"
    export.write_text(
        _HEADER + "US0378331005,,ABIST,Test PLC,listed,2026-03-02,\n", encoding="utf-8"
    )
    command = [
        "--database",
        str(tmp_path / "harns.sqlite"),
        "import-listing-updates",
        "--input",
        str(export),
        "--source",
        "Synthetic reference export",
        "--source-date",
        "2026-06-30",
    ]
    with pytest.raises(SystemExit, match="2"):
        main(command)
    assert main([*command, "--authorized"]) == 0
    assert DesktopAPI(tmp_path)._instruments.directory().resolve("ABIST").name == "Test PLC"
