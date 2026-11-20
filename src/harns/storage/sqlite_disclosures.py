"""Index explicitly selected local disclosure evidence references."""

from dataclasses import asdict
from pathlib import Path

from harns.application.snapshots import ArtifactRef, canonical_json
from harns.application.verification import artifact_ref, read_json
from harns.storage.sqlite_connection import connect, database_path


class SQLiteDisclosureCatalog:
    def __init__(self, path: Path) -> None:
        self._path = database_path(path)

    def add(self, ref: ArtifactRef) -> None:
        with connect(self._path, write=True) as connection:
            connection.execute(
                "INSERT INTO desktop_disclosure_inputs (digest, ref) VALUES (?, ?) "
                "ON CONFLICT(digest) DO NOTHING",
                (ref.digest, canonical_json(asdict(ref)).decode()),
            )

    def recent(self, limit: int) -> tuple[ArtifactRef, ...]:
        with connect(self._path) as connection:
            rows = connection.execute(
                "SELECT ref FROM desktop_disclosure_inputs ORDER BY rowid DESC LIMIT ?", (limit,)
            ).fetchall()
        return tuple(artifact_ref(read_json(row["ref"].encode())) for row in rows)
