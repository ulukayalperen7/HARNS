"""Immutable shared study bindings and atomic dispatch/cancel arbitration."""

from datetime import datetime
from uuid import UUID

import psycopg
from psycopg import sql
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from harns.application.operation_records import OperationReceipt, OperationSignal, StudyOperation
from harns.domain.reference import identifier
from harns.storage.errors import PublicationConflict
from harns.storage.postgres import PostgresResearchStore


def _receipt(operation: object, signal: object) -> OperationReceipt:
    return OperationReceipt(
        StudyOperation.from_dict(operation),
        None if signal is None else OperationSignal.from_dict(signal),
    )


class PostgresOperationStore:
    def __init__(self, dsn: str, *, schema: str = "harns") -> None:
        self._research = PostgresResearchStore(dsn, schema=schema)
        self.dsn, self.schema = self._research.dsn, self._research.schema

    def migrate(self) -> None:
        self._research.migrate()

    def register(self, candidate: StudyOperation) -> StudyOperation:
        candidate = StudyOperation.from_dict(candidate.to_dict())
        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
            try:
                row = connection.execute(
                    sql.SQL(
                        "INSERT INTO {}.study_operations "
                        "(operation_id, submission_id, attempt_id, created_at, record) "
                        "VALUES (%s, %s, %s, %s, %s) "
                        "ON CONFLICT(submission_id) DO NOTHING RETURNING record"
                    ).format(sql.Identifier(self.schema)),
                    (
                        candidate.operation_id,
                        candidate.submission_id,
                        candidate.attempt_id,
                        candidate.created_at,
                        Jsonb(candidate.to_dict()),
                    ),
                ).fetchone()
            except psycopg.errors.UniqueViolation as error:
                raise PublicationConflict("study operation identity conflict") from error
            if row is None:
                row = connection.execute(
                    sql.SQL(
                        "SELECT record FROM {}.study_operations WHERE submission_id = %s"
                    ).format(sql.Identifier(self.schema)),
                    (candidate.submission_id,),
                ).fetchone()
            assert row is not None
            stored = _receipt(row["record"], None).operation
            if stored.binding != candidate.binding:
                raise PublicationConflict("study submission has different content")
            return stored

    def find_submission(self, submission_id: UUID) -> StudyOperation | None:
        identifier(submission_id)
        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
            row = connection.execute(
                sql.SQL("SELECT record FROM {}.study_operations WHERE submission_id = %s").format(
                    sql.Identifier(self.schema)
                ),
                (submission_id,),
            ).fetchone()
        return None if row is None else _receipt(row["record"], None).operation

    def get(self, operation_id: UUID) -> OperationReceipt:
        identifier(operation_id)
        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
            row = connection.execute(
                sql.SQL(
                    "SELECT o.record, s.record AS signal FROM {}.study_operations o "
                    "LEFT JOIN {}.study_operation_signals s USING(operation_id) "
                    "WHERE o.operation_id = %s"
                ).format(sql.Identifier(self.schema), sql.Identifier(self.schema)),
                (operation_id,),
            ).fetchone()
        if row is None:
            raise KeyError("unknown study operation")
        return _receipt(row["record"], row["signal"])

    def list_page(self, offset: int, limit: int) -> tuple[OperationReceipt, ...]:
        if type(offset) is not int or not 0 <= offset <= 2147483647:
            raise ValueError("invalid operation page offset")
        if type(limit) is not int or not 1 <= limit <= 51:
            raise ValueError("invalid operation page limit")
        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
            rows = connection.execute(
                sql.SQL(
                    "SELECT o.record, s.record AS signal FROM {}.study_operations o "
                    "LEFT JOIN {}.study_operation_signals s USING(operation_id) "
                    "ORDER BY o.created_at DESC, o.operation_id DESC LIMIT %s OFFSET %s"
                ).format(sql.Identifier(self.schema), sql.Identifier(self.schema)),
                (limit, offset),
            ).fetchall()
        return tuple(_receipt(row["record"], row["signal"]) for row in rows)

    def signal(self, operation_id: UUID, action: str, at: datetime) -> OperationReceipt:
        signal = OperationSignal.from_dict(OperationSignal(operation_id, action, at).to_dict())
        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
            row = connection.execute(
                sql.SQL("SELECT record FROM {}.study_operations WHERE operation_id = %s").format(
                    sql.Identifier(self.schema)
                ),
                (operation_id,),
            ).fetchone()
            if row is None:
                raise KeyError("unknown study operation")
            operation = _receipt(row["record"], None).operation
            OperationReceipt(operation, signal)
            connection.execute(
                sql.SQL(
                    "INSERT INTO {}.study_operation_signals (operation_id, action, at, record) "
                    "VALUES (%s, %s, %s, %s) ON CONFLICT(operation_id) DO NOTHING"
                ).format(sql.Identifier(self.schema)),
                (operation_id, action, signal.at, Jsonb(signal.to_dict())),
            )
            retained = connection.execute(
                sql.SQL(
                    "SELECT record FROM {}.study_operation_signals WHERE operation_id = %s"
                ).format(sql.Identifier(self.schema)),
                (operation_id,),
            ).fetchone()
            assert retained is not None
            result = _receipt(row["record"], retained["record"])
            assert result.signal is not None
            if result.signal.action != action:
                raise PublicationConflict("study dispatch/cancel conflict")
            return result
