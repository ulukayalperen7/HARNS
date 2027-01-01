"""Exercise retained asset browsing through the native bridge and SQLite."""

import json
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from harns.analytics.weekday import WeekdayConfig
from harns.application.snapshots import SnapshotManifest, canonical_json
from harns.application.weekday_requests import WeekdayRequest
from harns.data.bist_calendar import bist_calendar
from harns.domain.calendar import MarketCalendar
from harns.domain.prices import BASIS, PriceBar
from harns.interfaces.cli import main
from harns.interfaces.desktop_api import DesktopAPI
from harns.storage.prices import encode_prices
from harns.storage.sqlite_connection import connect

START = date(2026, 1, 5)
END = date(2026, 3, 16)


def _publish(
    api: DesktopAPI,
    symbol: str,
    *,
    missing: date | None = None,
    unknown_volume: date | None = None,
    calendar: MarketCalendar | None = None,
    embed_calendar: bool = True,
    rejected: bool = False,
    currency: str = "TRY",
    daily_change: Decimal = Decimal(1),
    start: date = START,
    fetched_at: str = "2026-09-14T00:00:00+00:00",
) -> SnapshotManifest:
    schedule = calendar or bist_calendar()
    identity = uuid4()
    bars = tuple(
        PriceBar(
            instrument_id=identity,
            session_date=day,
            timestamp=None,
            timezone=schedule.timezone,
            open=price,
            high=price + 1,
            low=price - 1,
            close=price,
            volume=None if day == unknown_volume else Decimal(100),
            currency=currency,
            volume_unit="shares",
            basis=BASIS,
        )
        for index, day in enumerate(schedule.sessions(start, END))
        if day != missing
        for price in (Decimal("10.25") + index * daily_change,)
    )
    manifest = SnapshotManifest(
        uuid4(),
        uuid4(),
        identity,
        symbol,
        api._artifacts.put(b"synthetic capture"),
        None if rejected else api._artifacts.put(encode_prices(bars)),
        0 if rejected else len(bars),
        canonical_json(
            {
                "dataset_type": "daily_prices",
                "start": start.isoformat(),
                "end_exclusive": END.isoformat(),
                "fetched_at": fetched_at,
                "provider": "synthetic",
                "source": "fixture-capture",
                "venue": schedule.venue,
                "timezone": schedule.timezone,
                "interval": "1d",
                "quote_asset": currency,
                "currency": currency,
                "price_unit": "quote-per-share",
                "volume_unit": "shares",
                "basis": BASIS,
                "calendar": {"document": schedule.to_dict(), "digest": schedule.digest}
                if embed_calendar
                else None,
            }
        ).decode(),
    )
    return api._research.publish(manifest)


def _request(
    primary: SnapshotManifest,
    start: date,
    end: date,
    comparison: SnapshotManifest | None = None,
) -> dict[str, object]:
    return {
        "snapshot_id": str(primary.snapshot_id),
        "start": start.isoformat(),
        "as_of": end.isoformat(),
        "compare_snapshot_id": str(comparison.snapshot_id) if comparison else None,
    }


def test_catchup_desktop_and_cli_share_the_same_durable_operation(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    api = DesktopAPI(tmp_path)
    sources = [
        _publish(api, symbol, daily_change=Decimal(change))
        for symbol, change in (("BIMAS.IS", "0.01"), ("MGROS.IS", "0.2"), ("MAVI.IS", "0.5"))
    ]
    snapshot_ids = [str(source.snapshot_id) for source in sources]
    cutoff = "2026-03-13"
    attempt = str(uuid4())
    parameters = {
        "start": START.isoformat(),
        "as_of": cutoff,
        "split": None,
        "lag_threshold": "0.05",
        "reference": "selected_group",
    }
    args = {
        "attempt_id": attempt,
        "request": {
            "snapshot_ids": snapshot_ids,
            "parameters": parameters,
            "descriptive": True,
        },
    }
    result = api.start_catchup(args)
    assert result["ok"], result
    view = result["data"]["view"]
    report = view["result"]
    assert report["snapshot_ids"] == snapshot_ids
    assert report["reference_definition"] == "explicit_group_including_target"
    assert view["run"]["assessment"] == "INCONCLUSIVE"
    assert len(report["measurements"]["ranking"]) == 3
    assert "Full gap closure" in result["data"]["report_html"]
    for symbol in ("BIMAS", "MGROS", "MAVI"):
        rows = api.get_asset_sources({"symbol": symbol})["data"]["studies"]
        assert rows[0]["run_id"] == view["run"]["run_id"]
        assert rows[0]["kind"] == "catch-up"
    assert api.get_workspace()["data"]["runs"][0]["kind"] == "catch-up"
    cli = [
        "--database",
        str(tmp_path / "harns.sqlite"),
        "analyze-catch-up",
        "--start",
        START.isoformat(),
        "--as-of",
        cutoff,
        "--reference",
        "selected_group",
        "--descriptive",
        "--attempt-id",
        attempt,
    ]
    for snapshot_id in snapshot_ids:
        cli += ["--snapshot", snapshot_id]
    assert main(cli) == 0
    cli_view = json.loads(capsys.readouterr().out)
    assert cli_view == {"operation_id": result["data"]["operation_id"], "view": view}
    assert (
        api.get_study_operation({"operation_id": result["data"]["operation_id"]})["data"]["status"]
        == "RETAINED"
    )


def test_holding_valuation_requires_matching_source_session_and_basis(tmp_path: Path) -> None:
    api = DesktopAPI(tmp_path)
    holding_id = str(uuid4())
    assert api.add_research_holding(
        {
            "holding_id": holding_id,
            "symbol": "ASELS",
            "quantity": "3.25",
            "acquired_on": START.isoformat(),
            "unit_cost_try": None,
        }
    )["ok"]
    gap = date(2026, 1, 12)
    snapshot = _publish(api, "ASELS.IS", missing=gap)
    payload = {
        "holding_id": holding_id,
        "snapshot_id": str(snapshot.snapshot_id),
        "session": START.isoformat(),
        "assume_share_basis": True,
    }
    result = api.value_research_holding(payload)
    assert result["ok"], result
    valuation = result["data"]
    assert valuation["snapshot_id"] == str(snapshot.snapshot_id)
    assert valuation["session"] == START.isoformat()
    assert Decimal(valuation["value_try"]) == Decimal("33.3125")
    assert valuation["point_in_time_eligible"] is False

    for override in (
        {"assume_share_basis": False},
        {"assume_share_basis": 1},
        {"session": "2026-01-04"},
        {"session": gap.isoformat()},
        {"snapshot_id": str(_publish(api, "THYAO.IS").snapshot_id)},
        {"snapshot_id": str(_publish(api, "ASELS.IS", currency="USD").snapshot_id)},
    ):
        assert not api.value_research_holding(payload | override)["ok"]
    assert api.remove_research_holding({"holding_id": holding_id})["ok"]
    assert not api.value_research_holding(payload)["ok"]


def test_watchlist_persists_by_workspace_and_can_be_updated_idempotently(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    api = DesktopAPI(workspace)
    assert api.get_asset_catalog()["data"]["watched_symbols"] == []
    selection = {"symbol": "ASELS", "watched": True}
    assert api.set_asset_watched(selection) == {"ok": True, "data": selection}
    assert api.set_asset_watched(selection) == {"ok": True, "data": selection}
    assert api.set_asset_watched(selection | {"symbol": "THYAO"})["ok"]
    assert not api.set_asset_watched(selection | {"symbol": "EURUSD"})["ok"]
    assert not api.set_asset_watched(selection | {"watched": 1})["ok"]
    assert not api.set_asset_watched(selection | {"path": "elsewhere"})["ok"]

    reopened = DesktopAPI(workspace)
    catalog = reopened.get_asset_catalog()["data"]
    assert catalog["watched_symbols"] == ["ASELS", "THYAO"]
    assert catalog["symbols_with_prices"] == []
    assert DesktopAPI(tmp_path / "another").get_asset_catalog()["data"]["watched_symbols"] == []

    removal = selection | {"watched": False}
    assert reopened.set_asset_watched(removal)["ok"]
    assert reopened.set_asset_watched(removal)["ok"]
    assert api.get_asset_catalog()["data"]["watched_symbols"] == ["THYAO"]


def test_market_filter_save_open_retry_and_remove_preserve_workspace_state(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    api = DesktopAPI(workspace)
    selected = {"name": "Bankalar", "query": "Banks", "saved_prices": True, "watchlist_only": False}
    assert api.get_asset_catalog()["data"]["saved_filters"] == []
    assert api.save_market_filter(selected | {"name": " Bankalar "}) == {
        "ok": True,
        "data": selected,
    }
    assert api.save_market_filter(selected)["ok"]
    conflict = api.save_market_filter(selected | {"watchlist_only": True})
    assert conflict["error"]["code"] == "invalid_market_filter"
    assert "Choose a different name" in conflict["error"]["message"]
    assert not api.save_market_filter(selected | {"saved_prices": 0})["ok"]
    assert not api.save_market_filter(selected | {"name": " "})["ok"]
    assert not api.save_market_filter(selected | {"query": "x" * 81})["ok"]
    assert not api.remove_market_filter({"name": "Bankalar", "path": "/tmp"})["ok"]

    reopened = DesktopAPI(workspace)
    assert reopened.get_asset_catalog()["data"]["saved_filters"] == [selected]
    assert DesktopAPI(tmp_path / "other").get_asset_catalog()["data"]["saved_filters"] == []
    for count in range(19):
        assert reopened.save_market_filter(selected | {"name": f"Filter {count}"})["ok"]
    assert not reopened.save_market_filter(selected | {"name": "Too many"})["ok"]
    assert len(reopened.get_asset_catalog()["data"]["saved_filters"]) == 20
    assert reopened.remove_market_filter({"name": "Bankalar"})["ok"]
    assert reopened.remove_market_filter({"name": "Bankalar"})["ok"]
    assert reopened.save_market_filter(selected | {"name": "Replacement"})["ok"]
    assert selected not in api.get_asset_catalog()["data"]["saved_filters"]


def test_catalog_and_asset_sources_are_exact_bounded_and_link_saved_studies(tmp_path: Path) -> None:
    api = DesktopAPI(tmp_path)
    catalog = api.get_asset_catalog()["data"]
    assert catalog["selection_semantics"] == "workspace_market_registry"
    assert len(catalog["assets"]) > 30
    assert any(item["symbol"] == "GARAN" for item in catalog["assets"])
    assert catalog["symbols_with_prices"] == []
    assert any(
        asset["symbol"] == "THYAO" and asset["currency"] == "TRY" for asset in catalog["assets"]
    )
    assert api.get_asset_sources({"symbol": "ASELS"})["data"]["snapshots"] == []
    assert not api.get_asset_sources({"symbol": "THYAO.IS"})["ok"]
    assert not api.get_asset_sources({"symbol": "THYAO", "role": "admin"})["ok"]

    snapshot = _publish(api, "THYAO.IS")
    rejected = _publish(api, "THYAO.IS", rejected=True)
    other = _publish(api, "ASELS.IS")
    _publish(api, "BIMAS.IS", rejected=True)
    _publish(api, "ZZZZ.IS")
    assert api.get_asset_catalog()["data"]["symbols_with_prices"] == ["ASELS", "THYAO"]
    cutoff = date(2026, 2, 23)
    request = {
        "attempt_id": str(uuid4()),
        "request": WeekdayRequest(
            snapshot.snapshot_id, WeekdayConfig(START, date(2026, 1, 26), cutoff, Decimal(0)), True
        ).to_dict(),
    }
    study = api.start_weekday(request)
    assert study["ok"], study
    run = study["data"]["view"]["run"]
    result = api.get_asset_sources({"symbol": "THYAO"})["data"]
    assert [item["snapshot_id"] for item in result["snapshots"]] == [
        str(rejected.snapshot_id),
        str(snapshot.snapshot_id),
    ]
    assert result["snapshots"][0]["rejected"] is True
    assert result["studies"] == [
        {
            "run_id": run["run_id"],
            "snapshot_id": str(snapshot.snapshot_id),
            "kind": "weekday",
            "assessment": run["assessment"],
            "as_of": cutoff.isoformat(),
        }
    ]
    assert api.inspect_run(result["studies"][0]["run_id"]) == study
    assert api.get_asset_sources({"symbol": "ASELS"})["data"]["studies"] == []

    # An asset's capture remains discoverable when newer captures fill the general workspace list.
    newer = other.details_json.replace("2026-09-14", "2026-09-15")
    for _ in range(101):
        api._research.publish(
            replace(other, snapshot_id=uuid4(), attempt_id=uuid4(), details_json=newer)
        )
    assert all(item["symbol"] != "THYAO.IS" for item in api._catalog.snapshots())
    assert api.get_asset_sources({"symbol": "THYAO"})["data"] == result
    asels = api.get_asset_sources({"symbol": "ASELS"})["data"]
    assert len(asels["snapshots"]) == asels["snapshot_limit"] == 20


def test_chart_uses_pinned_calendar_and_keeps_independent_gaps_and_warmup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = DesktopAPI(tmp_path)
    pinned = replace(bist_calendar(), calendar_id="fixture-schedule")
    dates = pinned.sessions(START, END)
    start, gap, cutoff = dates[19], dates[22], dates[33]
    primary = _publish(api, "THYAO.IS", missing=gap, unknown_volume=dates[20], calendar=pinned)
    comparison = _publish(api, "ASELS.IS", missing=dates[23], calendar=pinned)
    files = set((tmp_path / "artifacts").iterdir())

    def forbidden(*args: object, **kwargs: object) -> Any:
        pytest.fail("asset chart must not publish artifacts or fetch prices")

    monkeypatch.setattr(api._artifacts, "put", forbidden)
    monkeypatch.setattr("harns.interfaces.desktop_api.acquire_selected_price", forbidden)
    result = api.get_asset_history(_request(primary, start, cutoff, comparison))
    assert result["ok"], result
    history = result["data"]
    assert history["calendar_id"] == pinned.calendar_id
    assert history["calendar_digest"] == pinned.digest
    assert history["calendar_origin"] == history["comparison_calendar_origin"] == "retained"
    assert history["study_calendar_matches"] is False
    assert history["snapshot"]["snapshot_id"] == str(primary.snapshot_id)
    assert history["comparison"]["snapshot_id"] == str(comparison.snapshot_id)
    assert history["point_in_time_eligible"] is False
    assert (
        history["currency"],
        history["price_unit"],
        history["volume_unit"],
        history["basis"],
    ) == (
        "TRY",
        "quote-per-share",
        "shares",
        BASIS,
    )
    rows = history["rows"]
    assert [row["date"] for row in rows] == [day.isoformat() for day in dates[19:34]]
    assert rows[0]["open"] == rows[0]["close"] == "29.25"
    assert (rows[0]["low"], rows[0]["high"], rows[0]["bb_middle"]) == ("28.25", "30.25", "19.75")
    assert rows[1]["volume"] is None and rows[1]["close"] is not None
    assert rows[3] == {
        "date": gap.isoformat(),
        "open": None,
        "high": None,
        "low": None,
        "close": None,
        "volume": None,
        "bb_lower": None,
        "bb_middle": None,
        "bb_upper": None,
        "comparison_close": "32.25",
    }
    assert rows[4]["bb_middle"] is None and rows[4]["comparison_close"] is None
    assert history["missing_sessions"] == history["comparison_missing_sessions"] == 1
    assert set((tmp_path / "artifacts").iterdir()) == files
    with connect(tmp_path / "harns.sqlite") as database:
        assert database.execute("SELECT count(*) FROM snapshots").fetchone()[0] == 2
        assert database.execute("SELECT count(*) FROM completed_runs").fetchone()[0] == 0


def test_chart_rejects_incompatible_comparison_and_invalid_sources(tmp_path: Path) -> None:
    api = DesktopAPI(tmp_path)
    primary = _publish(api, "THYAO.IS")
    same_symbol = _publish(api, "THYAO.IS")
    same_instrument = api._research.publish(
        replace(primary, snapshot_id=uuid4(), attempt_id=uuid4(), symbol="ASELS.IS")
    )
    unknown = _publish(api, "SYN.IS")
    rejected = _publish(api, "ASELS.IS", rejected=True)
    different_calendar = _publish(
        api, "ASELS.IS", calendar=replace(bist_calendar(), calendar_id="different")
    )
    different_currency = _publish(api, "ASELS.IS", currency="USD")
    cutoff = date(2026, 2, 14)
    assert not api.get_asset_history(_request(unknown, START, cutoff))["ok"]
    assert not api.get_asset_history(_request(rejected, START, cutoff))["ok"]
    assert not api.get_asset_history(_request(primary, START, END))["ok"]
    assert not api.get_asset_history(_request(primary, cutoff, START))["ok"]
    for comparison in (same_symbol, same_instrument, different_calendar, different_currency):
        result = api.get_asset_history(_request(primary, START, cutoff, comparison))
        assert result["error"]["code"] == "invalid_asset_history"

    assert primary.prices is not None
    (tmp_path / "artifacts" / primary.prices.key).write_bytes(b"integrity mismatch")
    assert not api.get_asset_history(_request(primary, START, cutoff))["ok"]


def test_chart_rejects_mismatched_snapshot_identity(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = DesktopAPI(tmp_path)
    primary = _publish(api, "THYAO.IS")
    comparison = _publish(api, "ASELS.IS")
    cutoff = date(2026, 2, 14)
    monkeypatch.setattr(api._research, "get_snapshot", lambda _: comparison)
    assert not api.get_asset_history(_request(primary, START, cutoff))["ok"]
    monkeypatch.setattr(api._research, "get_snapshot", lambda _: primary)
    assert not api.get_asset_history(_request(primary, START, cutoff, comparison))["ok"]


def test_chart_names_installed_fallback_and_requires_matching_effective_calendar(
    tmp_path: Path,
) -> None:
    api = DesktopAPI(tmp_path)
    primary = _publish(api, "THYAO.IS", embed_calendar=False)
    comparison = _publish(api, "ASELS.IS")
    cutoff = date(2026, 2, 14)
    result = api.get_asset_history(_request(primary, START, cutoff, comparison))
    assert result["ok"], result
    assert result["data"]["calendar_origin"] == "installed"
    assert result["data"]["comparison_calendar_origin"] == "retained"
    assert result["data"]["calendar_digest"] == bist_calendar().digest
    assert result["data"]["study_calendar_matches"] is True


def _screener_request(session: date, **overrides: dict[str, str | None]) -> dict[str, object]:
    bounds = {metric: {"min": None, "max": None} for metric in ("close", "change_pct", "volume")}
    return {"session": session.isoformat(), "bounds": bounds | overrides}


def test_screener_uses_newest_accepted_covering_snapshot_and_retained_schedule(
    tmp_path: Path,
) -> None:
    api = DesktopAPI(tmp_path)
    session = date(2026, 1, 8)
    schedule = replace(
        bist_calendar(), closed_days=bist_calendar().closed_days | {date(2026, 1, 7)}
    )
    retained = _publish(api, "THYAO.IS", calendar=schedule, daily_change=Decimal("10.25"))
    _publish(api, "THYAO.IS", fetched_at="2026-09-13T00:00:00+00:00")
    _publish(api, "THYAO.IS", start=date(2026, 1, 9), fetched_at="2026-09-15T00:00:00+00:00")
    _publish(api, "THYAO.IS", rejected=True, fetched_at="2026-09-16T00:00:00+00:00")
    _publish(api, "XU100.IS")

    response = api.get_market_screener(_screener_request(session))
    assert response["ok"], response
    assert response["data"]["session"] == "2026-01-08"
    rows = {row["symbol"]: row for row in response["data"]["rows"]}
    assert len(rows) == 55
    assert "XU100" not in rows
    row = rows["THYAO"]
    assert row["previous_session"] == "2026-01-06"
    assert Decimal(row["close"]) == Decimal("30.75")
    assert Decimal(row["change_pct"]) == Decimal(50)
    assert Decimal(row["volume"]) == Decimal(100)
    assert row["source"]["snapshot_id"] == str(retained.snapshot_id)
    assert row["source"]["provider"] == "synthetic"
    assert row["source"]["source"] == "fixture-capture"
    assert row["source"]["fetched_at"] == "2026-09-14T00:00:00+00:00"
    assert row["source"]["calendar_origin"] == "retained"
    assert rows["ASELS"]["source"] is None
    assert rows["ASELS"]["close"] is None


def test_screener_retains_unknowns_for_gaps_and_does_not_splice_snapshots(tmp_path: Path) -> None:
    api = DesktopAPI(tmp_path)
    session = date(2026, 1, 12)
    prior = date(2026, 1, 9)
    _publish(api, "THYAO.IS", fetched_at="2026-09-13T00:00:00+00:00")
    latest = _publish(api, "THYAO.IS", missing=prior, unknown_volume=session)
    _publish(api, "ASELS.IS", missing=session)
    _publish(api, "BIMAS.IS", start=session, embed_calendar=False)

    response = api.get_market_screener(_screener_request(session))
    assert response["ok"], response
    rows = {row["symbol"]: row for row in response["data"]["rows"]}
    assert rows["THYAO"]["source"]["snapshot_id"] == str(latest.snapshot_id)
    assert rows["THYAO"]["previous_session"] == prior.isoformat()
    assert Decimal(rows["THYAO"]["close"]) == Decimal("15.25")
    assert rows["THYAO"]["change_pct"] is None
    assert rows["THYAO"]["volume"] is None
    assert rows["ASELS"]["status"] == "missing_row"
    assert rows["ASELS"]["close"] is rows["ASELS"]["change_pct"] is rows["ASELS"]["volume"] is None
    assert rows["BIMAS"]["previous_session"] == prior.isoformat()
    assert rows["BIMAS"]["change_pct"] is None
    assert rows["BIMAS"]["source"]["calendar_origin"] == "installed"

    weekend = api.get_market_screener(_screener_request(date(2026, 1, 11)))
    assert weekend["ok"], weekend
    row = next(row for row in weekend["data"]["rows"] if row["symbol"] == "THYAO")
    assert row["status"] == "not_scheduled"
    assert row["close"] is row["change_pct"] is row["volume"] is None
    assert row["source"]["snapshot_id"] == str(latest.snapshot_id)


def test_screener_bounds_are_inclusive_and_exclude_only_unknown_required_metrics(
    tmp_path: Path,
) -> None:
    api = DesktopAPI(tmp_path)
    session = date(2026, 1, 6)
    _publish(api, "THYAO.IS", daily_change=Decimal("-2.05"))
    _publish(api, "ASELS.IS", daily_change=Decimal("-2.05"), unknown_volume=session)
    _publish(api, "BIMAS.IS", daily_change=Decimal("-2.05"), missing=START)
    assert api.set_asset_watched({"symbol": "ASELS", "watched": True})["ok"]

    bounds: dict[str, dict[str, str | None]] = {
        "close": {"min": "8.20", "max": "8.20"},
        "change_pct": {"min": None, "max": "-20"},
    }
    response = api.get_market_screener(_screener_request(session, **bounds))
    assert response["ok"], response
    assert {row["symbol"] for row in response["data"]["rows"]} == {"THYAO", "ASELS"}
    response = api.get_market_screener(
        _screener_request(session, **bounds, volume={"min": "100", "max": "100"})
    )
    assert response["ok"], response
    assert [row["symbol"] for row in response["data"]["rows"]] == ["THYAO"]
    assert api.get_asset_catalog()["data"]["watched_symbols"] == ["ASELS"]


def test_screener_marks_an_unreadable_source_without_hiding_other_assets(tmp_path: Path) -> None:
    api = DesktopAPI(tmp_path)
    broken = _publish(api, "THYAO.IS")
    _publish(api, "ASELS.IS")
    assert broken.prices is not None
    (api._artifacts.root / broken.prices.key).unlink()

    response = api.get_market_screener(_screener_request(START))
    assert response["ok"], response
    rows = {row["symbol"]: row for row in response["data"]["rows"]}
    assert rows["THYAO"]["status"] == "source_unavailable"
    assert rows["THYAO"]["source"]["snapshot_id"] == str(broken.snapshot_id)
    assert rows["THYAO"]["close"] is None
    assert Decimal(rows["ASELS"]["close"]) == Decimal("10.25")


@pytest.mark.parametrize(
    "override",
    [
        {"session": "2026-01-99"},
        {"session": "20260106"},
        {"bounds": {"path": "/tmp"}},
        {"bounds": _screener_request(START, close={"min": "NaN", "max": None})["bounds"]},
        {"bounds": _screener_request(START, volume={"min": "-1", "max": None})["bounds"]},
        {"bounds": _screener_request(START, change_pct={"min": "2", "max": "1"})["bounds"]},
        {"symbol": "THYAO"},
    ],
)
def test_screener_rejects_invalid_dates_bounds_and_extra_fields(
    tmp_path: Path, override: dict[str, object]
) -> None:
    api = DesktopAPI(tmp_path)
    assert not api.get_market_screener(_screener_request(START) | override)["ok"]
