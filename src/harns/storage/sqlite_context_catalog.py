"""Workspace index of explicitly registered immutable source artifacts."""

from dataclasses import asdict
from pathlib import Path

from harns.application.snapshots import ArtifactRef
from harns.application.verification import artifact_ref
from harns.storage.errors import PublicationConflict
from harns.storage.sqlite_connection import connect, database_path


class SQLiteContextCatalog:
    def __init__(self, path: Path) -> None:
        self.path = database_path(path)

    def add(self, kind: str, ref: ArtifactRef, as_of: str | None) -> None:
        ref = artifact_ref(asdict(ref))
        with connect(self.path, write=True) as connection:
            connection.execute(
                "INSERT INTO research_context_catalog "
                "(kind, digest, artifact_key, artifact_size, as_of) "
                "VALUES (?, ?, ?, ?, ?) ON CONFLICT(kind, digest) DO NOTHING",
                (kind, ref.digest, ref.key, ref.size, as_of),
            )
            row = connection.execute(
                "SELECT artifact_key, artifact_size, as_of FROM research_context_catalog "
                "WHERE kind = ? AND digest = ?",
                (kind, ref.digest),
            ).fetchone()
            assert row is not None
            if (row["artifact_key"], row["artifact_size"], row["as_of"]) != (
                ref.key,
                ref.size,
                as_of,
            ):
                raise PublicationConflict("context catalog binding differs from retained entry")

    def list(
        self, kind: str, *, as_of: str | None = None, limit: int = 25, offset: int = 0
    ) -> tuple[ArtifactRef, ...]:
        if type(limit) is not int or not 1 <= limit <= 25:
            raise ValueError("context catalog requires a page size between one and25")
        if type(offset) is not int or not 0 <= offset <= 2147483647:
            raise ValueError("invalid context catalog offset")
        with connect(self.path) as connection:
            if as_of is None:
                rows = connection.execute(
                    "SELECT digest, artifact_key, artifact_size FROM research_context_catalog "
                    "WHERE kind = ? ORDER BY rowid DESC LIMIT ? OFFSET ?",
                    (kind, limit, offset),
                ).fetchall()
            else:
                rows = connection.execute(
                    "SELECT digest, artifact_key, artifact_size FROM research_context_catalog "
                    "WHERE kind = ? AND as_of = ? ORDER BY rowid DESC LIMIT ? OFFSET ?",
                    (kind, as_of, limit, offset),
                ).fetchall()
        return tuple(
            artifact_ref(
                {"key": row["artifact_key"], "digest": row["digest"], "size": row["artifact_size"]}
            )
            for row in rows
        )
