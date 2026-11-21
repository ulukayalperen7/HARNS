"""Transactional, attempt-idempotent lifecycle journals in a local SQLite database."""

import json
import sqlite3
from collections.abc import Collection
from datetime import datetime
from pathlib import Path
from uuid import UUID

from harns.application.lifecycle import (
    HarnessRun,
    LifecycleEvent,
    check_closure_review,
    check_event,
)
from harns.application.snapshots import canonical_json
from harns.application.study_review import ReviewHistoryConflict
from harns.storage.errors import PublicationConflict
from harns.storage.sqlite_connection import connect, database_path


class SQLiteLifecycleStore:
    """Append-only lifecycle store backed by a single local SQLite database file."""

    def __init__(self, path: Path) -> None:
        self.path = database_path(path)

    def create(self, run: HarnessRun) -> HarnessRun:
        if (
            run.state != "CREATED"
            or run.revision != 0
            or run.assessment is not None
            or run.last_event_at is not None
        ):
            raise ValueError("initial lifecycle creation required")
        with connect(self.path, write=True) as connection:
            collision = connection.execute(
                "SELECT 1 FROM lifecycle_events WHERE attempt_id = ?",
                (str(run.creation_attempt),),
            ).fetchone()
            if collision is not None:
                raise PublicationConflict("lifecycle creation attempt conflict")
            try:
                row = connection.execute(
                    "INSERT INTO harness_sessions (run_id, creation_attempt, record) "
                    "VALUES (?, ?, ?) "
                    "ON CONFLICT(creation_attempt) DO NOTHING RETURNING record",
                    (
                        str(run.run_id),
                        str(run.creation_attempt),
                        canonical_json(run.to_dict()).decode(),
                    ),
                ).fetchone()
            except sqlite3.IntegrityError as error:
                raise PublicationConflict("lifecycle run identity conflict") from error
            if row is None:
                row = connection.execute(
                    "SELECT record FROM harness_sessions WHERE creation_attempt = ?",
                    (str(run.creation_attempt),),
                ).fetchone()
            assert row is not None
            stored = HarnessRun.from_dict(json.loads(row["record"]))
            if stored.identity_dict() != run.identity_dict():
                raise PublicationConflict("lifecycle creation attempt conflict")
            return stored

    def get(self, run_id: UUID) -> HarnessRun:
        with connect(self.path) as connection:
            row = connection.execute(
                "SELECT record FROM harness_sessions WHERE run_id = ?",
                (str(run_id),),
            ).fetchone()
        if row is None:
            raise KeyError("unknown harness session")
        return HarnessRun.from_dict(json.loads(row["record"]))

    def closed_run_ids(
        self,
        policy_names: Collection[str],
        cutoff: datetime,
        limit: int,
        offset: int,
        *,
        since: datetime | None = None,
    ) -> tuple[UUID, ...]:
        names = tuple(policy_names)
        if not names:
            return ()
        # One ordered query keeps limit/offset exact across policies. Lifecycle
        # timestamps are serialized in UTC with ISO precision.
        placeholders = ", ".join("?" for _ in names)
        lower = "" if since is None else "AND closed_at >= ? "
        bounds = (cutoff.isoformat(),) if since is None else (cutoff.isoformat(), since.isoformat())
        with connect(self.path) as connection:
            rows = connection.execute(
                "SELECT run_id, json_extract(record, '$.last_event_at') AS closed_at "
                "FROM harness_sessions WHERE json_extract(record, '$.state') = 'CLOSED' "
                f"AND json_extract(record, '$.policy.name') IN ({placeholders}) "
                f"AND closed_at <= ? {lower}ORDER BY closed_at DESC, run_id DESC LIMIT ? OFFSET ?",
                (*names, *bounds, limit, offset),
            ).fetchall()
        return tuple(UUID(row["run_id"]) for row in rows)

    def find_event(self, attempt_id: UUID) -> LifecycleEvent | None:
        with connect(self.path) as connection:
            row = connection.execute(
                "SELECT record FROM lifecycle_events WHERE attempt_id = ?",
                (str(attempt_id),),
            ).fetchone()
        return LifecycleEvent.from_dict(json.loads(row["record"])) if row is not None else None

    def find_creation(self, attempt_id: UUID) -> HarnessRun | None:
        with connect(self.path) as connection:
            row = connection.execute(
                "SELECT record FROM harness_sessions WHERE creation_attempt = ?",
                (str(attempt_id),),
            ).fetchone()
        return HarnessRun.from_dict(json.loads(row["record"])) if row is not None else None

    def append(self, event: LifecycleEvent) -> LifecycleEvent:
        if event.command.target == "CLOSED":
            raise ValueError("human review closure adapter required")
        return self._append(event)

    def append_review_closure(self, event: LifecycleEvent) -> LifecycleEvent:
        if event.command.target != "CLOSED":
            raise ValueError("study closure requires a closing event")
        return self._append(event)

    def _append(self, event: LifecycleEvent) -> LifecycleEvent:
        check_event(event)
        with connect(self.path, write=True) as connection:
            collision = connection.execute(
                "SELECT 1 FROM harness_sessions WHERE creation_attempt = ?",
                (str(event.command.attempt_id),),
            ).fetchone()
            if collision is not None:
                raise PublicationConflict("lifecycle attempt conflict")
            retained = connection.execute(
                "SELECT record FROM lifecycle_events WHERE attempt_id = ?",
                (str(event.command.attempt_id),),
            ).fetchone()
            if retained is not None:
                stored = LifecycleEvent.from_dict(json.loads(retained["record"]))
                if stored != event:
                    raise PublicationConflict("lifecycle attempt conflict")
                return stored
            row = connection.execute(
                "SELECT record FROM harness_sessions WHERE run_id = ?",
                (str(event.before.run_id),),
            ).fetchone()
            if row is None:
                raise KeyError("unknown harness session")
            if HarnessRun.from_dict(json.loads(row["record"])) != event.before:
                raise PublicationConflict("lifecycle revision conflict")
            if event.command.target == "CLOSED":
                latest = connection.execute(
                    "SELECT * FROM study_reviews WHERE run_id = ? ORDER BY rowid DESC LIMIT 1",
                    (str(event.before.run_id),),
                ).fetchone()
                if latest is None or latest["review_id"] != str(event.command.attempt_id):
                    raise ReviewHistoryConflict(
                        "The closing review changed. Refresh the review history."
                    )
                check_closure_review(event, dict(latest))
            connection.execute(
                "INSERT INTO lifecycle_events (attempt_id, run_id, revision, record) "
                "VALUES (?, ?, ?, ?)",
                (
                    str(event.command.attempt_id),
                    str(event.before.run_id),
                    event.after.revision,
                    canonical_json(event.to_dict()).decode(),
                ),
            )
            connection.execute(
                "UPDATE harness_sessions SET record = ? WHERE run_id = ?",
                (
                    canonical_json(event.after.to_dict()).decode(),
                    str(event.before.run_id),
                ),
            )
        return event

    def history(self, run_id: UUID) -> tuple[HarnessRun, tuple[LifecycleEvent, ...]]:
        with connect(self.path) as connection:
            row = connection.execute(
                "SELECT record FROM harness_sessions WHERE run_id = ?",
                (str(run_id),),
            ).fetchone()
            if row is None:
                raise KeyError("unknown harness session")
            events = connection.execute(
                "SELECT record FROM lifecycle_events WHERE run_id = ? ORDER BY revision",
                (str(run_id),),
            ).fetchall()
            run = HarnessRun.from_dict(json.loads(row["record"]))
            decoded = tuple(
                LifecycleEvent.from_dict(json.loads(event["record"])) for event in events
            )
            if run.state == "CLOSED" and decoded:
                closing_review = connection.execute(
                    "SELECT * FROM study_reviews WHERE review_id = ?",
                    (str(decoded[-1].command.attempt_id),),
                ).fetchone()
                if closing_review is None:
                    raise ValueError("closing review is unavailable")
                check_closure_review(decoded[-1], dict(closing_review))
            return run, decoded
