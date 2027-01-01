"""Bounded stored-record catalog for the local desktop workspace."""

import json
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from uuid import UUID

from harns.application.research import CompletedRun
from harns.application.snapshots import SnapshotManifest
from harns.domain.reference import identifier
from harns.storage.sqlite_connection import connect, database_path

ASSET_SNAPSHOT_LIMIT = 20
WORKSPACE_RUN_LIMIT = 100
MARKET_FILTER_LIMIT = 20


@dataclass(frozen=True)
class MarketFilter:
    name: str
    query: str
    saved_prices: bool
    watchlist_only: bool


class MarketFilterError(ValueError):
    """A saved filter request the user can correct."""


def snapshot_projection(manifest: SnapshotManifest) -> dict[str, object]:
    details = json.loads(manifest.details_json)
    captured = [
        item
        for item in details.get("attempts", [])
        if item.get("capture") == asdict(manifest.capture)
    ]
    derivation = details.get("derivation") or {}
    diagnostics = details.get("warnings", [])
    if not diagnostics and captured:
        diagnostics = captured[-1].get("diagnostics", [])
    return {
        "snapshot_id": str(manifest.snapshot_id),
        "symbol": manifest.symbol,
        "start": details["start"],
        "end_exclusive": details["end_exclusive"],
        "row_count": manifest.row_count,
        "rejected": manifest.prices is None,
        "diagnostics": [
            {
                "code": item["code"],
                "severity": item["severity"],
                "session_date": None
                if item.get("session_date") in (None, "None")
                else item["session_date"],
            }
            for item in diagnostics
        ],
        "quarantine_available": manifest.prices is None
        and bool(captured)
        and captured[-1]["outcome"] == "invalid_response:missing_ohlc",
        "parent_snapshot_id": derivation.get("parent_snapshot_id"),
        "provider": details.get("provider"),
        "source": details.get("source"),
        "price_unit": details.get("price_unit"),
        "basis": details.get("basis"),
        "currency": details.get("currency"),
        "fetched_at": details.get("fetched_at"),
        "delivery": "end_of_day"
        if details.get("provider") == "twelve-data"
        else "historical_daily",
    }


class SQLiteWorkspaceCatalog:
    def __init__(self, path: Path) -> None:
        self._path = database_path(path)

    def watched_symbols(self) -> set[str]:
        with connect(self._path) as connection:
            rows = connection.execute("SELECT symbol FROM watchlist").fetchall()
        return {str(row["symbol"]) for row in rows}

    def set_watched(self, symbol: str, watched: bool, *, previous: tuple[str, ...] = ()) -> None:
        with connect(self._path, write=True) as connection:
            if watched:
                connection.execute(
                    "INSERT INTO watchlist VALUES (?) ON CONFLICT(symbol) DO NOTHING",
                    (symbol,),
                )
            else:
                connection.execute(
                    "DELETE FROM watchlist WHERE symbol IN (SELECT value FROM json_each(?))",
                    (json.dumps((symbol, *previous)),),
                )

    def market_filters(self) -> list[MarketFilter]:
        with connect(self._path) as connection:
            rows = connection.execute(
                "SELECT name, query, saved_prices, watchlist_only "
                "FROM market_filters ORDER BY name COLLATE NOCASE, name LIMIT ?",
                (MARKET_FILTER_LIMIT,),
            ).fetchall()
        return [
            MarketFilter(
                row["name"], row["query"], bool(row["saved_prices"]), bool(row["watchlist_only"])
            )
            for row in rows
        ]

    def save_market_filter(self, selected: MarketFilter) -> None:
        values = (
            selected.name,
            selected.query,
            int(selected.saved_prices),
            int(selected.watchlist_only),
        )
        with connect(self._path, write=True) as connection:
            retained = connection.execute(
                "SELECT name, query, saved_prices, watchlist_only "
                "FROM market_filters WHERE name = ?",
                (selected.name,),
            ).fetchone()
            if retained is not None:
                if tuple(retained) == values:
                    return
                raise MarketFilterError(
                    "Choose a different name or remove the saved filter with this name."
                )
            if (
                connection.execute("SELECT count(*) FROM market_filters").fetchone()[0]
                >= MARKET_FILTER_LIMIT
            ):
                raise MarketFilterError(
                    f"Remove a filter before saving more than {MARKET_FILTER_LIMIT}."
                )
            connection.execute(
                "INSERT INTO market_filters (name, query, saved_prices, watchlist_only) "
                "VALUES (?, ?, ?, ?)",
                values,
            )

    def remove_market_filter(self, name: str) -> None:
        with connect(self._path, write=True) as connection:
            connection.execute("DELETE FROM market_filters WHERE name = ?", (name,))

    def price_symbols(self, provider_symbols: tuple[str, ...]) -> set[str]:
        with connect(self._path) as connection:
            rows = connection.execute(
                "SELECT DISTINCT json_extract(manifest, '$.symbol') AS symbol FROM snapshots "
                "WHERE json_extract(manifest, '$.symbol') IN (SELECT value FROM json_each(?)) "
                "AND json_extract(json_extract(manifest, '$.details_json'), '$.dataset_type') "
                "= 'daily_prices' AND json_extract(manifest, '$.prices') IS NOT NULL "
                "AND json_extract(manifest, '$.row_count') > 0",
                (json.dumps(provider_symbols),),
            ).fetchall()
        return {str(row["symbol"]) for row in rows}

    def snapshots(
        self, *, provider_symbols: tuple[str, ...] | None = None
    ) -> list[dict[str, object]]:
        query = (
            "SELECT manifest FROM snapshots "
            "WHERE json_extract(json_extract(manifest, '$.details_json'), '$.dataset_type') "
            "= 'daily_prices' "
        )
        parameters: tuple[str | int, ...] = (100,)
        if provider_symbols is not None:
            query += "AND json_extract(manifest, '$.symbol') IN (SELECT value FROM json_each(?)) "
            parameters = (json.dumps(provider_symbols), ASSET_SNAPSHOT_LIMIT)
        with connect(self._path) as connection:
            rows = connection.execute(
                query + "ORDER BY json_extract(json_extract(manifest, '$.details_json'), "
                "'$.fetched_at') DESC, rowid DESC LIMIT ?",
                parameters,
            ).fetchall()
        return [
            snapshot_projection(SnapshotManifest.from_dict(json.loads(row["manifest"])))
            for row in rows
        ]

    def reusable_price_range(
        self,
        symbol: str,
        start: date,
        end: date,
        fetched_since: str,
        basis: str,
        *,
        provider: str = "yahoo",
        instrument_id: UUID | None = None,
    ) -> SnapshotManifest | None:
        with connect(self._path) as connection:
            row = connection.execute(
                """
                WITH daily AS (
                    SELECT manifest, rowid, json_extract(manifest, '$.details_json') AS details
                    FROM snapshots
                    WHERE json_extract(manifest, '$.symbol') = ?
                      AND json_extract(manifest, '$.prices') IS NOT NULL
                )
                SELECT manifest FROM daily
                WHERE json_extract(details, '$.dataset_type') = 'daily_prices'
                  AND json_extract(details, '$.provider') = ?
                  AND json_extract(details, '$.basis') = ?
                  AND json_extract(details, '$.start') <= ?
                  AND json_extract(details, '$.end_exclusive') >= ?
                  AND julianday(json_extract(details, '$.fetched_at')) >= julianday(?)
                  AND (? IS NULL OR json_extract(manifest, '$.instrument_id') = ?)
                ORDER BY julianday(json_extract(details, '$.fetched_at')) DESC, rowid DESC
                LIMIT 1
                """,
                (
                    symbol,
                    provider,
                    basis,
                    start.isoformat(),
                    end.isoformat(),
                    fetched_since,
                    str(instrument_id) if instrument_id else None,
                    str(instrument_id) if instrument_id else None,
                ),
            ).fetchone()
        return None if row is None else SnapshotManifest.from_dict(json.loads(row["manifest"]))

    def screener_snapshots(
        self, provider_symbols: tuple[str, ...], session: date
    ) -> dict[str, SnapshotManifest]:
        day = session.isoformat()
        with connect(self._path) as connection:
            rows = connection.execute(
                """
                WITH daily AS (
                    SELECT manifest, rowid,
                           json_extract(manifest, '$.symbol') AS symbol,
                           json_extract(manifest, '$.details_json') AS details
                    FROM snapshots
                    WHERE json_extract(manifest, '$.prices') IS NOT NULL
                      AND json_extract(manifest, '$.row_count') > 0
                ), ranked AS (
                    SELECT manifest, symbol, row_number() OVER (
                        PARTITION BY symbol
                        ORDER BY julianday(json_extract(details, '$.fetched_at')) DESC, rowid DESC
                    ) AS priority
                    FROM daily
                    WHERE symbol IN (SELECT value FROM json_each(?))
                      AND json_extract(details, '$.dataset_type') = 'daily_prices'
                      AND json_extract(details, '$.start') <= ?
                      AND json_extract(details, '$.end_exclusive') > ?
                )
                SELECT symbol, manifest FROM ranked WHERE priority = 1
                """,
                (json.dumps(provider_symbols), day, day),
            ).fetchall()
        return {
            row["symbol"]: SnapshotManifest.from_dict(json.loads(row["manifest"])) for row in rows
        }

    def runs(self) -> list[dict[str, object]]:
        with connect(self._path) as connection:
            rows = connection.execute(
                "SELECT record FROM harness_sessions "
                "WHERE json_extract(record, '$.policy.name') IN "
                "('weekday_analysis', 'technical_analysis', 'catchup_analysis', "
                "'disclosure_reaction_analysis', 'fx_stock_analysis', 'retained_scenario_review') "
                "ORDER BY json_extract(record, '$.created_at') DESC, rowid DESC LIMIT ?",
                (WORKSPACE_RUN_LIMIT,),
            ).fetchall()
        return [
            {
                **{key: record[key] for key in ("run_id", "created_at", "state", "assessment")},
                "policy": record["policy"]["name"],
                "kind": {
                    "weekday_analysis": "weekday",
                    "technical_analysis": "technical-events",
                    "catchup_analysis": "catch-up",
                    "disclosure_reaction_analysis": "disclosure-reaction",
                    "fx_stock_analysis": "fx-stock",
                }.get(record["policy"]["name"]),
            }
            for row in rows
            for record in [json.loads(row["record"])]
        ]

    def studies(self) -> list[CompletedRun]:
        with connect(self._path) as connection:
            rows = connection.execute(
                """
                SELECT record FROM completed_runs WHERE NOT EXISTS (
                    SELECT 1 FROM run_inputs JOIN snapshots USING (snapshot_id)
                    WHERE run_inputs.run_id = completed_runs.run_id
                      AND json_extract(json_extract(manifest, '$.details_json'), '$.dataset_type')
                          = 'ecb_reference_rates'
                ) ORDER BY rowid DESC LIMIT 100
                """
            ).fetchall()
        return [CompletedRun.from_dict(json.loads(row["record"])) for row in rows]

    def capture_attempt(self, attempt_id: UUID) -> SnapshotManifest | None:
        identifier(attempt_id)
        with connect(self._path) as connection:
            row = connection.execute(
                "SELECT manifest FROM snapshots WHERE attempt_id = ?", (str(attempt_id),)
            ).fetchone()
        return SnapshotManifest.from_dict(json.loads(row["manifest"])) if row else None

    def fx_snapshot(self, instrument_id: UUID, start: date, end: date) -> SnapshotManifest | None:
        with connect(self._path) as connection:
            row = connection.execute(
                """
                SELECT manifest FROM snapshots
                WHERE json_extract(json_extract(manifest, '$.details_json'), '$.dataset_type')
                      = 'ecb_reference_rates'
                  AND json_extract(manifest, '$.instrument_id') = ?
                  AND json_extract(json_extract(manifest, '$.details_json'), '$.start') <= ?
                  AND json_extract(json_extract(manifest, '$.details_json'), '$.end') >= ?
                ORDER BY (json_extract(json_extract(manifest, '$.details_json'), '$.start') <= ?
                      AND json_extract(json_extract(manifest, '$.details_json'), '$.end') >= ?)
                     DESC, rowid DESC LIMIT 1
                """,
                (
                    str(instrument_id),
                    end.isoformat(),
                    start.isoformat(),
                    start.isoformat(),
                    end.isoformat(),
                ),
            ).fetchone()
        return SnapshotManifest.from_dict(json.loads(row["manifest"])) if row else None

    def fx_runs(self) -> list[CompletedRun]:
        with connect(self._path) as connection:
            rows = connection.execute(
                """
                SELECT DISTINCT completed_runs.record FROM completed_runs
                JOIN run_inputs USING (run_id) JOIN snapshots USING (snapshot_id)
                WHERE json_extract(json_extract(manifest, '$.details_json'), '$.dataset_type')
                      = 'ecb_reference_rates'
                ORDER BY completed_runs.rowid DESC LIMIT 30
                """
            ).fetchall()
        return [CompletedRun.from_dict(json.loads(row["record"])) for row in rows]
