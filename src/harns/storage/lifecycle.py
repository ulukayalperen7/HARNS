"""Atomic PostgreSQL lifecycle headers and append-only transition journals."""

import re
from uuid import UUID

import psycopg
from psycopg import sql
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from harns.application.lifecycle import HarnessRun, LifecycleEvent, check_event
from harns.storage.postgres import PublicationConflict


class PostgresLifecycleStore:
    def __init__(self, dsn: str, *, schema: str = "harns") -> None:
        if re.fullmatch(r"[a-z][a-z0-9_]{0,62}", schema) is None:
            raise ValueError("invalid lifecycle schema")
        self.dsn, self.schema = dsn, schema

    def _table(self, name: str) -> sql.Identifier:
        return sql.Identifier(self.schema, name)

    def create(self, run: HarnessRun) -> HarnessRun:
        if (
            run.state != "CREATED"
            or run.revision != 0
            or run.assessment is not None
            or run.last_event_at is not None
        ):
            raise ValueError("initial lifecycle creation required")
        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
            connection.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                (str(run.creation_attempt),),
            )
            collision = connection.execute(
                sql.SQL("SELECT 1 FROM {} WHERE attempt_id = %s").format(
                    self._table("lifecycle_events")
                ),
                (run.creation_attempt,),
            ).fetchone()
            if collision is not None:
                raise PublicationConflict("lifecycle creation attempt conflict")
            try:
                row = connection.execute(
                    sql.SQL(
                        "INSERT INTO {} (run_id, creation_attempt, record) VALUES (%s, %s, %s) "
                        "ON CONFLICT (creation_attempt) DO NOTHING RETURNING record"
                    ).format(self._table("harness_sessions")),
                    (run.run_id, run.creation_attempt, Jsonb(run.to_dict())),
                ).fetchone()
            except psycopg.errors.UniqueViolation as error:
                raise PublicationConflict("lifecycle run identity conflict") from error
            if row is None:
                row = connection.execute(
                    sql.SQL("SELECT record FROM {} WHERE creation_attempt = %s").format(
                        self._table("harness_sessions")
                    ),
                    (run.creation_attempt,),
                ).fetchone()
            assert row is not None
            stored = HarnessRun.from_dict(row["record"])
            if stored.identity_dict() != run.identity_dict():
                raise PublicationConflict("lifecycle creation attempt conflict")
            return stored

    def get(self, run_id: UUID) -> HarnessRun:
        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
            row = connection.execute(
                sql.SQL("SELECT record FROM {} WHERE run_id = %s").format(
                    self._table("harness_sessions")
                ),
                (run_id,),
            ).fetchone()
        if row is None:
            raise KeyError("unknown harness session")
        return HarnessRun.from_dict(row["record"])

    def find_event(self, attempt_id: UUID) -> LifecycleEvent | None:
        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
            row = connection.execute(
                sql.SQL("SELECT record FROM {} WHERE attempt_id = %s").format(
                    self._table("lifecycle_events")
                ),
                (attempt_id,),
            ).fetchone()
        return LifecycleEvent.from_dict(row["record"]) if row is not None else None

    def find_creation(self, attempt_id: UUID) -> HarnessRun | None:
        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
            row = connection.execute(
                sql.SQL("SELECT record FROM {} WHERE creation_attempt = %s").format(
                    self._table("harness_sessions")
                ),
                (attempt_id,),
            ).fetchone()
        return HarnessRun.from_dict(row["record"]) if row is not None else None

    def append(self, event: LifecycleEvent) -> LifecycleEvent:
        check_event(event)
        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
            connection.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                (str(event.command.attempt_id),),
            )
            collision = connection.execute(
                sql.SQL("SELECT 1 FROM {} WHERE creation_attempt = %s").format(
                    self._table("harness_sessions")
                ),
                (event.command.attempt_id,),
            ).fetchone()
            if collision is not None:
                raise PublicationConflict("lifecycle attempt conflict")
            retained = connection.execute(
                sql.SQL("SELECT record FROM {} WHERE attempt_id = %s").format(
                    self._table("lifecycle_events")
                ),
                (event.command.attempt_id,),
            ).fetchone()
            if retained is not None:
                stored = LifecycleEvent.from_dict(retained["record"])
                if stored != event:
                    raise PublicationConflict("lifecycle attempt conflict")
                return stored
            row = connection.execute(
                sql.SQL("SELECT record FROM {} WHERE run_id = %s FOR UPDATE").format(
                    self._table("harness_sessions")
                ),
                (event.before.run_id,),
            ).fetchone()
            if row is None:
                raise KeyError("unknown harness session")
            if HarnessRun.from_dict(row["record"]) != event.before:
                raise PublicationConflict("lifecycle revision conflict")
            connection.execute(
                sql.SQL(
                    "INSERT INTO {} (attempt_id, run_id, revision, record) VALUES (%s, %s, %s, %s)"
                ).format(self._table("lifecycle_events")),
                (
                    event.command.attempt_id,
                    event.before.run_id,
                    event.after.revision,
                    Jsonb(event.to_dict()),
                ),
            )
            connection.execute(
                sql.SQL("UPDATE {} SET record = %s WHERE run_id = %s").format(
                    self._table("harness_sessions")
                ),
                (Jsonb(event.after.to_dict()), event.before.run_id),
            )
        return event

    def history(self, run_id: UUID) -> tuple[HarnessRun, tuple[LifecycleEvent, ...]]:
        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
            connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            row = connection.execute(
                sql.SQL("SELECT record FROM {} WHERE run_id = %s").format(
                    self._table("harness_sessions")
                ),
                (run_id,),
            ).fetchone()
            if row is None:
                raise KeyError("unknown harness session")
            events = connection.execute(
                sql.SQL("SELECT record FROM {} WHERE run_id = %s ORDER BY revision").format(
                    self._table("lifecycle_events")
                ),
                (run_id,),
            ).fetchall()
            return HarnessRun.from_dict(row["record"]), tuple(
                LifecycleEvent.from_dict(event["record"]) for event in events
            )
