"""Append-only binding between a harness run, selection policy and evidence artifact."""

from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from sqlite3 import Row
from typing import Any
from uuid import UUID

from harns.application.snapshots import ArtifactRef
from harns.application.verification import artifact_ref
from harns.domain.reference import identifier
from harns.storage.errors import PublicationConflict
from harns.storage.sqlite_connection import connect, database_path

_SELECT = (
    "SELECT run_id, policy_id, policy_version, digest, artifact_size, selected_at "
    "FROM study_evidence_bindings WHERE run_id = ? AND policy_id = ? AND policy_version = ?"
)


def _record(row: Row) -> dict[str, Any]:
    return {
        "run_id": row["run_id"],
        "policy_id": row["policy_id"],
        "policy_version": row["policy_version"],
        "evidence": {"key": row["digest"], "digest": row["digest"], "size": row["artifact_size"]},
        "selected_at": row["selected_at"],
    }


class SQLiteStudyEvidence:
    def __init__(self, path: Path) -> None:
        self.path = database_path(path)

    def register(
        self, run_id: UUID, policy_id: str, policy_version: str, ref: ArtifactRef
    ) -> dict[str, Any]:
        identifier(run_id)
        ref = artifact_ref(asdict(ref))
        key = (str(run_id), policy_id, policy_version)
        with connect(self.path, write=True) as connection:
            row = connection.execute(_SELECT, key).fetchone()
            if row is None:
                row = connection.execute(
                    "INSERT INTO study_evidence_bindings "
                    "(run_id, policy_id, policy_version, digest, artifact_size, selected_at) "
                    "VALUES (?, ?, ?, ?, ?, ?) RETURNING *",
                    (*key, ref.digest, ref.size, datetime.now(UTC).isoformat()),
                ).fetchone()
            assert row is not None
            if (row["digest"], row["artifact_size"]) != (ref.digest, ref.size):
                raise PublicationConflict("study evidence binding differs from retained entry")
            return _record(row)

    def get(self, run_id: UUID, policy_id: str, policy_version: str) -> dict[str, Any] | None:
        identifier(run_id)
        with connect(self.path) as connection:
            table = connection.execute(
                "SELECT 1 FROM sqlite_schema WHERE type = 'table' "
                "AND name = 'study_evidence_bindings'"
            ).fetchone()
            if table is None:
                version = connection.execute(
                    "SELECT max(version) FROM schema_migrations"
                ).fetchone()[0]
                if isinstance(version, int) and 1 <= version < 7:
                    return None
            row = connection.execute(_SELECT, (str(run_id), policy_id, policy_version)).fetchone()
        return None if row is None else _record(row)
