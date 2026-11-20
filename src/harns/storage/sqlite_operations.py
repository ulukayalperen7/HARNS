"""Immutable local study bindings and atomic dispatch/cancel arbitration."""

import json
from datetime import datetime
from pathlib import Path
from sqlite3 import IntegrityError
from uuid import UUID

from harns.application.operation_records import OperationReceipt, OperationSignal, StudyOperation
from harns.application.snapshots import canonical_json
from harns.domain.reference import identifier
from harns.storage.errors import PublicationConflict
from harns.storage.sqlite_connection import connect, database_path, migrate


def _page(offset: int, limit: int) -> None:
    if type(offset) is not int or not 0 <= offset <= 2147483647:
        raise ValueError("invalid operation page offset")
    if type(limit) is not int or not 1 <= limit <= 51:
        raise ValueError("invalid operation page limit")


def _receipt(operation: str, signal: str | None) -> OperationReceipt:
    if len(operation.encode()) > 131072 or signal is not None and len(signal.encode()) > 1024:
        raise ValueError("operation metadata exceeded its size limit")
    return OperationReceipt(
        StudyOperation.from_dict(json.loads(operation)),
        None if signal is None else OperationSignal.from_dict(json.loads(signal)),
    )


class SQLiteOperationStore:
    def __init__(self, path: Path) -> None:
        self.path = database_path(path)

    def migrate(self) -> None:
        migrate(self.path)

    def register(self, candidate: StudyOperation) -> StudyOperation:
        candidate = StudyOperation.from_dict(candidate.to_dict())
        with connect(self.path, write=True) as connection:
            try:
                row = connection.execute(
                    "INSERT INTO study_operations "
                    "(operation_id, submission_id, attempt_id, created_at, record) "
                    "VALUES (?, ?, ?, ?, ?) ON CONFLICT(submission_id) DO NOTHING "
                    "RETURNING record",
                    (
                        str(candidate.operation_id),
                        str(candidate.submission_id),
                        str(candidate.attempt_id),
                        candidate.created_at.isoformat(),
                        canonical_json(candidate.to_dict()).decode(),
                    ),
                ).fetchone()
            except IntegrityError as error:
                raise PublicationConflict("study operation identity conflict") from error
            if row is None:
                row = connection.execute(
                    "SELECT record FROM study_operations WHERE submission_id = ?",
                    (str(candidate.submission_id),),
                ).fetchone()
            assert row is not None
            stored = _receipt(row["record"], None).operation
            if stored.binding != candidate.binding:
                raise PublicationConflict("study submission has different content")
            return stored

    def find_submission(self, submission_id: UUID) -> StudyOperation | None:
        identifier(submission_id)
        with connect(self.path) as connection:
            row = connection.execute(
                "SELECT record FROM study_operations WHERE submission_id = ?",
                (str(submission_id),),
            ).fetchone()
        return None if row is None else _receipt(row["record"], None).operation

    def get(self, operation_id: UUID) -> OperationReceipt:
        identifier(operation_id)
        with connect(self.path) as connection:
            row = connection.execute(
                "SELECT o.record, s.record AS signal FROM study_operations o "
                "LEFT JOIN study_operation_signals s USING(operation_id) WHERE o.operation_id = ?",
                (str(operation_id),),
            ).fetchone()
        if row is None:
            raise KeyError("unknown study operation")
        return _receipt(row["record"], row["signal"])

    def list_page(self, offset: int, limit: int) -> tuple[OperationReceipt, ...]:
        _page(offset, limit)
        with connect(self.path) as connection:
            rows = connection.execute(
                "SELECT o.record, s.record AS signal FROM study_operations o "
                "LEFT JOIN study_operation_signals s USING(operation_id) "
                "ORDER BY o.created_at DESC, o.operation_id DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
        return tuple(_receipt(row["record"], row["signal"]) for row in rows)

    def signal(self, operation_id: UUID, action: str, at: datetime) -> OperationReceipt:
        signal = OperationSignal(operation_id, action, at)
        signal = OperationSignal.from_dict(signal.to_dict())
        with connect(self.path, write=True) as connection:
            row = connection.execute(
                "SELECT record FROM study_operations WHERE operation_id = ?",
                (str(operation_id),),
            ).fetchone()
            if row is None:
                raise KeyError("unknown study operation")
            operation = _receipt(row["record"], None).operation
            OperationReceipt(operation, signal)
            connection.execute(
                "INSERT INTO study_operation_signals (operation_id, action, at, record) "
                "VALUES (?, ?, ?, ?) ON CONFLICT(operation_id) DO NOTHING",
                (
                    str(operation_id),
                    action,
                    signal.at.isoformat(),
                    canonical_json(signal.to_dict()).decode(),
                ),
            )
            retained = connection.execute(
                "SELECT record FROM study_operation_signals WHERE operation_id = ?",
                (str(operation_id),),
            ).fetchone()
            assert retained is not None
            result = _receipt(row["record"], retained["record"])
            assert result.signal is not None
            if result.signal.action != action:
                raise PublicationConflict("study dispatch/cancel conflict")
            return result
