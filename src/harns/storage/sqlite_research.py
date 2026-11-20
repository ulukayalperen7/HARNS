"""Transactional, attempt-idempotent publication in a local SQLite database."""

import json
from pathlib import Path
from sqlite3 import IntegrityError
from uuid import UUID

from harns.application.research import CompletedRun
from harns.application.snapshots import SnapshotManifest, canonical_json
from harns.domain.reference import identifier
from harns.storage import sqlite_connection
from harns.storage.errors import PublicationConflict as PublicationConflict
from harns.storage.sqlite_connection import connect


class SQLiteResearchStore:
    """Stores immutable research snapshots and completed runs in a SQLite file."""

    def __init__(self, path: Path) -> None:
        self.path = sqlite_connection.database_path(path)

    def migrate(self) -> None:
        sqlite_connection.migrate(self.path)

    def publish(self, manifest: SnapshotManifest) -> SnapshotManifest:
        identifier(manifest.snapshot_id)
        identifier(manifest.attempt_id)
        snapshot_id = str(manifest.snapshot_id)
        attempt_id = str(manifest.attempt_id)
        document = canonical_json(manifest.to_dict()).decode()
        with connect(self.path, write=True) as connection:
            row = connection.execute(
                "SELECT fingerprint, manifest FROM snapshots WHERE attempt_id = ?",
                (attempt_id,),
            ).fetchone()
            if row is not None:
                stored = SnapshotManifest.from_dict(json.loads(row["manifest"]))
                if stored.fingerprint != manifest.fingerprint:
                    raise PublicationConflict("publication attempt has different content")
                return stored
            try:
                connection.execute(
                    "INSERT INTO snapshots (snapshot_id, attempt_id, fingerprint, manifest) "
                    "VALUES (?, ?, ?, ?)",
                    (snapshot_id, attempt_id, manifest.fingerprint, document),
                )
            except IntegrityError as error:
                raise PublicationConflict("snapshot identity conflict") from error
        return manifest

    def get_snapshot(self, snapshot_id: UUID) -> SnapshotManifest:
        identifier(snapshot_id)
        with connect(self.path, write=False) as connection:
            row = connection.execute(
                "SELECT manifest FROM snapshots WHERE snapshot_id = ?",
                (str(snapshot_id),),
            ).fetchone()
        if row is None:
            raise KeyError("unknown snapshot")
        return SnapshotManifest.from_dict(json.loads(row["manifest"]))

    def save_run(self, record: CompletedRun) -> CompletedRun:
        identifier(record.run_id)
        identifier(record.attempt_id)
        for snapshot_id in record.snapshot_ids:
            identifier(snapshot_id)
        run_id = str(record.run_id)
        attempt_id = str(record.attempt_id)
        document = canonical_json(record.to_dict()).decode()
        with connect(self.path, write=True) as connection:
            row = connection.execute(
                "SELECT fingerprint, record FROM completed_runs WHERE attempt_id = ?",
                (attempt_id,),
            ).fetchone()
            if row is not None:
                stored = CompletedRun.from_dict(json.loads(row["record"]))
                if stored.fingerprint != record.fingerprint:
                    raise PublicationConflict("run attempt has different content")
                return stored
            try:
                connection.execute(
                    "INSERT INTO completed_runs (run_id, attempt_id, fingerprint, record) "
                    "VALUES (?, ?, ?, ?)",
                    (run_id, attempt_id, record.fingerprint, document),
                )
            except IntegrityError as error:
                raise PublicationConflict("run identity conflict") from error
            for snapshot_id in record.snapshot_ids:
                connection.execute(
                    "INSERT INTO run_inputs (run_id, snapshot_id) VALUES (?, ?)",
                    (run_id, str(snapshot_id)),
                )
        return record

    def get_run(self, run_id: UUID) -> CompletedRun:
        identifier(run_id)
        with connect(self.path, write=False) as connection:
            row = connection.execute(
                "SELECT record FROM completed_runs WHERE run_id = ?",
                (str(run_id),),
            ).fetchone()
        if row is None:
            raise KeyError("unknown research run")
        return CompletedRun.from_dict(json.loads(row["record"]))

    def find_run_attempt(self, attempt_id: UUID) -> CompletedRun | None:
        identifier(attempt_id)
        with connect(self.path) as connection:
            row = connection.execute(
                "SELECT record FROM completed_runs WHERE attempt_id = ?", (str(attempt_id),)
            ).fetchone()
        return None if row is None else CompletedRun.from_dict(json.loads(row["record"]))
