"""Transactional, attempt-idempotent publication in a dedicated PostgreSQL schema."""

import re
from hashlib import sha256
from importlib.resources import files
from uuid import UUID

import psycopg
from psycopg import sql
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from harns.application.research import CompletedRun
from harns.application.snapshots import SnapshotManifest
from harns.domain.reference import identifier
from harns.storage.errors import PublicationConflict as PublicationConflict


class PostgresResearchStore:
    def __init__(self, dsn: str, *, schema: str = "harns") -> None:
        if re.fullmatch(r"[a-z][a-z0-9_]{0,62}", schema) is None:
            raise ValueError("invalid research schema")
        self.dsn = dsn
        self.schema = schema

    def migrate(self) -> None:
        with psycopg.connect(self.dsn) as connection:
            connection.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (self.schema,))
            connection.execute(
                sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(self.schema))
            )
            connection.execute(
                sql.SQL("SET LOCAL search_path TO {}, pg_catalog").format(
                    sql.Identifier(self.schema)
                )
            )
            connection.execute("""CREATE TABLE IF NOT EXISTS schema_migrations (
                version integer PRIMARY KEY, digest text NOT NULL)""")
            migrations = []
            for version, filename in enumerate(
                ("schema.sql", "research.sql", "lifecycle.sql", "operations.sql"), start=1
            ):
                migration = files("harns.storage").joinpath(filename).read_text()
                digest = sha256(migration.encode()).hexdigest()
                migrations.append((version, digest, migration))
            existing = connection.execute(
                "SELECT version, digest FROM schema_migrations ORDER BY version"
            ).fetchall()
            expected = [(version, digest) for version, digest, _ in migrations]
            if existing != expected[: len(existing)] or len(existing) > len(expected):
                raise ValueError("migration version or checksum mismatch")
            for version, digest, migration in migrations[len(existing) :]:
                connection.execute(migration)
                connection.execute(
                    "INSERT INTO schema_migrations (version, digest) VALUES (%s, %s)",
                    (version, digest),
                )

    def publish(self, manifest: SnapshotManifest) -> SnapshotManifest:
        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
            try:
                row = connection.execute(
                    sql.SQL("""INSERT INTO {}.snapshots
                        (snapshot_id, attempt_id, fingerprint, manifest) VALUES (%s, %s, %s, %s)
                        ON CONFLICT (attempt_id) DO NOTHING RETURNING manifest""").format(
                        sql.Identifier(self.schema)
                    ),
                    (
                        manifest.snapshot_id,
                        manifest.attempt_id,
                        manifest.fingerprint,
                        Jsonb(manifest.to_dict()),
                    ),
                ).fetchone()
            except psycopg.errors.UniqueViolation as error:
                raise PublicationConflict("snapshot identity conflict") from error
            if row is None:
                row = connection.execute(
                    sql.SQL("SELECT manifest FROM {}.snapshots WHERE attempt_id = %s").format(
                        sql.Identifier(self.schema)
                    ),
                    (manifest.attempt_id,),
                ).fetchone()
            assert row is not None
            stored = SnapshotManifest.from_dict(row["manifest"])
            if stored.fingerprint != manifest.fingerprint:
                raise PublicationConflict("publication attempt has different content")
            return stored

    def get_snapshot(self, snapshot_id: UUID) -> SnapshotManifest:
        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
            row = connection.execute(
                sql.SQL("SELECT manifest FROM {}.snapshots WHERE snapshot_id = %s").format(
                    sql.Identifier(self.schema)
                ),
                (snapshot_id,),
            ).fetchone()
        if row is None:
            raise KeyError("unknown snapshot")
        return SnapshotManifest.from_dict(row["manifest"])

    def save_run(self, record: CompletedRun) -> CompletedRun:
        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
            try:
                row = connection.execute(
                    sql.SQL("""INSERT INTO {}.completed_runs
                        (run_id, attempt_id, fingerprint, record) VALUES (%s, %s, %s, %s)
                        ON CONFLICT (attempt_id) DO NOTHING RETURNING record""").format(
                        sql.Identifier(self.schema)
                    ),
                    (record.run_id, record.attempt_id, record.fingerprint, Jsonb(record.to_dict())),
                ).fetchone()
            except psycopg.errors.UniqueViolation as error:
                raise PublicationConflict("run identity conflict") from error
            if row is None:
                row = connection.execute(
                    sql.SQL("SELECT record FROM {}.completed_runs WHERE attempt_id = %s").format(
                        sql.Identifier(self.schema)
                    ),
                    (record.attempt_id,),
                ).fetchone()
                assert row is not None
                stored = CompletedRun.from_dict(row["record"])
                if stored.fingerprint != record.fingerprint:
                    raise PublicationConflict("run attempt has different content")
                return stored
            for snapshot_id in record.snapshot_ids:
                connection.execute(
                    sql.SQL(
                        "INSERT INTO {}.run_inputs (run_id, snapshot_id) VALUES (%s, %s)"
                    ).format(sql.Identifier(self.schema)),
                    (record.run_id, snapshot_id),
                )
        return record

    def get_run(self, run_id: UUID) -> CompletedRun:
        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
            row = connection.execute(
                sql.SQL("SELECT record FROM {}.completed_runs WHERE run_id = %s").format(
                    sql.Identifier(self.schema)
                ),
                (run_id,),
            ).fetchone()
        if row is None:
            raise KeyError("unknown research run")
        return CompletedRun.from_dict(row["record"])

    def find_run_attempt(self, attempt_id: UUID) -> CompletedRun | None:
        identifier(attempt_id)
        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
            row = connection.execute(
                sql.SQL("SELECT record FROM {}.completed_runs WHERE attempt_id = %s").format(
                    sql.Identifier(self.schema)
                ),
                (attempt_id,),
            ).fetchone()
        return None if row is None else CompletedRun.from_dict(row["record"])
