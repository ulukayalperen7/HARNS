"""Atomic reservation and append-only results for retained study interpretations."""

from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from harns.application.evidence_verification import POLICY_ID, POLICY_VERSION
from harns.application.snapshots import ArtifactRef
from harns.application.study_interpretation import InterpretationAttempt
from harns.application.verification import artifact_ref
from harns.domain.reference import identifier
from harns.storage.errors import PublicationConflict
from harns.storage.sqlite_connection import connect, database_path


class SQLiteStudyInterpretations:
    def __init__(self, path: Path) -> None:
        self.path = database_path(path)

    def reserve(self, attempt_id: UUID, run_id: UUID, request: ArtifactRef) -> bool:
        identifier(attempt_id)
        identifier(run_id)
        ref = artifact_ref(asdict(request))
        key = str(attempt_id)
        scope = (str(run_id), POLICY_ID, POLICY_VERSION)
        with connect(self.path, write=True) as connection:
            row = connection.execute(
                "SELECT run_id, policy_id, policy_version, request_digest, request_size "
                "FROM study_interpretation_attempts WHERE attempt_id = ?",
                (key,),
            ).fetchone()
            if row is not None:
                if tuple(row) != (*scope, ref.digest, ref.size):
                    raise PublicationConflict(
                        "study interpretation attempt differs from reservation"
                    )
                return False
            connection.execute(
                "INSERT INTO study_interpretation_attempts VALUES (?, ?, ?, ?, ?, ?, ?)",
                (key, *scope, ref.digest, ref.size, datetime.now(UTC).isoformat()),
            )
        return True

    def finish(self, attempt_id: UUID, result: ArtifactRef) -> None:
        identifier(attempt_id)
        ref = artifact_ref(asdict(result))
        with connect(self.path, write=True) as connection:
            connection.execute(
                "INSERT INTO study_interpretation_results VALUES (?, ?, ?)",
                (str(attempt_id), ref.digest, ref.size),
            )

    def get(self, attempt_id: UUID) -> InterpretationAttempt | None:
        identifier(attempt_id)
        return self._find("WHERE a.attempt_id = ?", (str(attempt_id),))

    def latest(self, run_id: UUID) -> InterpretationAttempt | None:
        identifier(run_id)
        return self._find(
            "WHERE a.run_id = ? AND a.policy_id = ? AND a.policy_version = ? "
            "ORDER BY a.rowid DESC LIMIT 1",
            (str(run_id), POLICY_ID, POLICY_VERSION),
        )

    def _find(self, selection: str, parameters: tuple[str, ...]) -> InterpretationAttempt | None:
        with connect(self.path) as connection:
            table = connection.execute(
                "SELECT 1 FROM sqlite_schema WHERE type = 'table' "
                "AND name = 'study_interpretation_attempts'"
            ).fetchone()
            if table is None:
                version = connection.execute(
                    "SELECT max(version) FROM schema_migrations"
                ).fetchone()[0]
                if isinstance(version, int) and 1 <= version < 8:
                    return None
            row = connection.execute(
                "SELECT a.*, r.result_digest, r.result_size "
                "FROM study_interpretation_attempts AS a "
                "LEFT JOIN study_interpretation_results AS r USING (attempt_id) " + selection,
                parameters,
            ).fetchone()
        if row is None:
            return None
        if (row["policy_id"], row["policy_version"]) != (POLICY_ID, POLICY_VERSION):
            raise ValueError("Retained study interpretation policy is unsupported.")
        request = ArtifactRef(row["request_digest"], row["request_digest"], row["request_size"])
        result = (
            ArtifactRef(row["result_digest"], row["result_digest"], row["result_size"])
            if row["result_digest"] is not None
            else None
        )
        return InterpretationAttempt(
            UUID(row["attempt_id"]), UUID(row["run_id"]), request, row["created_at"], result
        )
