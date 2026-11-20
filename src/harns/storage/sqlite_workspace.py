"""Bounded stored-record catalog for the local desktop workspace."""

import json
from pathlib import Path
from uuid import UUID

from harns.application.snapshots import SnapshotManifest
from harns.domain.reference import identifier
from harns.storage.sqlite_connection import connect, database_path


def snapshot_projection(manifest: SnapshotManifest) -> dict[str, object]:
    details = json.loads(manifest.details_json)
    return {
        "snapshot_id": str(manifest.snapshot_id),
        "symbol": manifest.symbol,
        "start": details["start"],
        "end_exclusive": details["end_exclusive"],
        "row_count": manifest.row_count,
        "rejected": manifest.prices is None,
    }


class SQLiteWorkspaceCatalog:
    def __init__(self, path: Path) -> None:
        self._path = database_path(path)

    def snapshots(self) -> list[dict[str, object]]:
        with connect(self._path) as connection:
            rows = connection.execute(
                "SELECT manifest FROM snapshots "
                "WHERE json_extract(json_extract(manifest, '$.details_json'), "
                "'$.dataset_type') = 'daily_prices' "
                "ORDER BY json_extract(json_extract(manifest, '$.details_json'), "
                "'$.fetched_at') DESC, rowid DESC LIMIT 100"
            ).fetchall()
        return [
            snapshot_projection(SnapshotManifest.from_dict(json.loads(row["manifest"])))
            for row in rows
        ]

    def runs(self) -> list[dict[str, object]]:
        with connect(self._path) as connection:
            rows = connection.execute(
                "SELECT record FROM harness_sessions "
                "WHERE json_extract(record, '$.policy.name') = 'weekday_analysis' "
                "ORDER BY json_extract(record, '$.created_at') DESC, rowid DESC LIMIT 100"
            ).fetchall()
        return [
            {key: record[key] for key in ("run_id", "created_at", "state", "assessment")}
            for row in rows
            for record in [json.loads(row["record"])]
        ]

    def capture_attempt(self, attempt_id: UUID) -> SnapshotManifest | None:
        identifier(attempt_id)
        with connect(self._path) as connection:
            row = connection.execute(
                "SELECT manifest FROM snapshots WHERE attempt_id = ?", (str(attempt_id),)
            ).fetchone()
        return SnapshotManifest.from_dict(json.loads(row["manifest"])) if row else None
