"""Manual portfolio validation and workspace isolation through the native bridge."""

from pathlib import Path
from uuid import uuid4

import pytest

from harns.interfaces.desktop_api import DesktopAPI
from harns.storage.sqlite_connection import connect, migrate


def holding() -> dict[str, object]:
    return {
        "holding_id": str(uuid4()),
        "symbol": "ASELS",
        "quantity": "123.000000000001",
        "acquired_on": "2026-11-20",
        "unit_cost_try": "0.123456789012",
    }


def test_manual_lots_persist_exactly_and_retry_without_duplicates(tmp_path: Path) -> None:
    api = DesktopAPI(tmp_path / "workspace")
    assert api.get_research_portfolio() == {"ok": True, "data": {"holdings": []}}
    first = holding()
    assert api.add_research_holding(first) == {"ok": True, "data": first}
    assert api.add_research_holding(first)["ok"]
    assert not api.add_research_holding(first | {"quantity": "2"})["ok"]
    second = holding() | {"unit_cost_try": None}
    assert api.add_research_holding(second)["ok"]
    reopened = DesktopAPI(tmp_path / "workspace")
    assert {
        item["holding_id"] for item in reopened.get_research_portfolio()["data"]["holdings"]
    } == {first["holding_id"], second["holding_id"]}
    assert first in reopened.get_research_portfolio()["data"]["holdings"]
    assert DesktopAPI(tmp_path / "other").get_research_portfolio()["data"]["holdings"] == []
    removal = {"holding_id": first["holding_id"]}
    assert reopened.remove_research_holding(removal) == {"ok": True, "data": removal}
    assert reopened.remove_research_holding(removal)["ok"]
    assert not reopened.add_research_holding(first)["ok"]
    assert reopened.get_research_portfolio()["data"]["holdings"] == [second]
    with connect(tmp_path / "workspace" / "harns.sqlite") as connection:
        assert connection.execute("SELECT count(*) FROM snapshots").fetchone()[0] == 0
        assert connection.execute("SELECT count(*) FROM completed_runs").fetchone()[0] == 0


@pytest.mark.parametrize(
    "field,value",
    [
        ("symbol", "UNKNOWN"),
        ("symbol", "ASELS.IS"),
        ("holding_id", "bad"),
        ("quantity", "0"),
        ("quantity", "-1"),
        ("quantity", "NaN"),
        ("quantity", "1e2"),
        ("quantity", 1),
        ("quantity", True),
        ("quantity", "1.1234567890123"),
        ("quantity", "9" * 19),
        ("acquired_on", "20261120"),
        ("acquired_on", "2026-02-30"),
        ("acquired_on", "2026-11-20T00:00:00"),
        ("unit_cost_try", "-1"),
        ("unit_cost_try", "Infinity"),
        ("unit_cost_try", 1.2),
    ],
)
def test_invalid_manual_inputs_never_write(tmp_path: Path, field: str, value: object) -> None:
    api = DesktopAPI(tmp_path)
    assert not api.add_research_holding(holding() | {field: value})["ok"]
    assert api.get_research_portfolio()["data"]["holdings"] == []
    assert not api.remove_research_holding({"holding_id": "bad"})["ok"]
    assert not api.add_research_holding(holding() | {"path": "elsewhere"})["ok"]


def test_portfolio_failures_are_envelopes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    api = DesktopAPI(tmp_path)

    def failed() -> None:
        raise OSError("workspace unavailable")

    monkeypatch.setattr(api._portfolio, "holdings", failed)
    result = api.get_research_portfolio()
    assert not result["ok"]
    assert "retry the same request" in result["error"]["message"]


def test_additive_upgrade_preserves_prior_migrations_and_workspace_records(tmp_path: Path) -> None:
    path = tmp_path / "harns.sqlite"
    migrate(path)
    with connect(path, write=True) as connection:
        connection.execute("DROP TABLE research_holdings")
        connection.execute("DROP TABLE provider_settings")
        connection.execute("DROP TABLE market_listings")
        connection.execute("DROP TABLE market_registry_sync")
        connection.execute("DROP INDEX market_prices_symbol_time")
        connection.execute("DROP INDEX market_prices_instrument")
        connection.execute("DROP INDEX ecb_reference_capture_lookup")
        connection.execute("DELETE FROM schema_migrations WHERE version >= 12")
        connection.execute("INSERT INTO watchlist VALUES ('ASELS')")
        before = [
            tuple(row)
            for row in connection.execute("SELECT * FROM schema_migrations ORDER BY version")
        ]
    migrate(path)
    with connect(path) as connection:
        after = [
            tuple(row)
            for row in connection.execute("SELECT * FROM schema_migrations ORDER BY version")
        ]
        assert after[:11] == before
        assert len(after) == 16
        assert connection.execute("SELECT symbol FROM watchlist").fetchone()[0] == "ASELS"
        assert connection.execute("SELECT count(*) FROM research_holdings").fetchone()[0] == 0


def test_active_lot_limit_and_zero_cost(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("harns.storage.sqlite_portfolio.HOLDING_LIMIT", 1)
    api = DesktopAPI(tmp_path)
    first = holding() | {"unit_cost_try": "0"}
    assert api.add_research_holding(first)["ok"]
    assert api.add_research_holding(first)["ok"]
    assert not api.add_research_holding(holding())["ok"]
    assert api.remove_research_holding({"holding_id": first["holding_id"]})["ok"]
    assert api.add_research_holding(holding())["ok"]
