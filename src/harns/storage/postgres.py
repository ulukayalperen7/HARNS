"""Transactional, attempt-idempotent publication in a dedicated PostgreSQL schema."""

import re
from hashlib import sha256
from importlib.resources import files
from uuid import UUID

import psycopg
from psycopg import sql
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from harns.application.snapshots import SnapshotManifest


class PublicationConflict(ValueError):
    """An attempt or immutable identity already refers to different content."""


class PostgresResearchStore:
    def __init__(self, dsn: str, *, schema: str = "harns") -> None:
        if re.fullmatch(r"[a-z][a-z0-9_]{0,62}", schema) is None:
            raise ValueError("invalid research schema")
        self.dsn = dsn
        self.schema = schema

    def migrate(self) -> None:
        migration = files("harns.storage").joinpath("schema.sql").read_text()
        digest = sha256(migration.encode()).hexdigest()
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
            existing = connection.execute(
                "SELECT digest FROM schema_migrations WHERE version = 1"
            ).fetchone()
            if existing is not None:
                if existing[0] != digest:
                    raise ValueError("migration checksum mismatch")
                return
            connection.execute(migration)
            connection.execute(
                "INSERT INTO schema_migrations (version, digest) VALUES (1, %s)", (digest,)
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
