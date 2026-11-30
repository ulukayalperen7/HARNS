"""Durable native chat turns and references to registered research operations."""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path
from sqlite3 import Connection, Row
from typing import Any
from uuid import UUID

from harns.storage.sqlite_connection import connect, database_path

_SUMMARY = "conversation_id, title, created_at, updated_at, context"
_EMPTY_CONTEXT = '{"snapshot_ids":[],"run_ids":[]}'
_TURN_PAGE = 20
_OPERATIONS_PER_ORIGIN = 20


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds")


def _json(value: object) -> str:
    return json.dumps(value, separators=(",", ":"), allow_nan=False)


def _summary(row: Row) -> dict[str, Any]:
    return {**dict(row), "context": json.loads(row["context"])}


def _conversation(connection: Connection, identity: str) -> Row:
    row: Row | None = connection.execute(
        f"SELECT {_SUMMARY} FROM chat_conversations WHERE conversation_id = ?", (identity,)
    ).fetchone()
    if row is None:
        raise KeyError("unknown conversation")
    return row


def _select(connection: Connection, identity: str) -> None:
    connection.execute(
        "INSERT INTO chat_selection (singleton, conversation_id) VALUES (1, ?) "
        "ON CONFLICT(singleton) DO UPDATE SET conversation_id = excluded.conversation_id",
        (identity,),
    )


class SQLiteConversationStore:
    def __init__(self, path: Path) -> None:
        self.path = database_path(path)

    @contextmanager
    def generation(self) -> Iterator[bool]:
        """Hold one nonblocking same-host generation lock until the terminal write."""
        lock_path = database_path(self.path.with_suffix(".chat.lock"))
        # Hold an empty write transaction in a separate file during model inference.
        # The stream worker closes this connection once the workspace write has settled.
        with closing(
            sqlite3.connect(lock_path, timeout=0, autocommit=True, check_same_thread=False)
        ) as lock:
            try:
                lock.execute("BEGIN IMMEDIATE")
            except sqlite3.OperationalError as error:
                if error.sqlite_errorcode & 0xFF != sqlite3.SQLITE_BUSY:
                    raise
                yield False
                return
            yield True

    def recover(self) -> None:
        with self.generation() as acquired:
            if acquired:
                self.interrupt_active()

    def interrupt_active(self) -> None:
        with connect(self.path, write=True) as connection:
            connection.execute(
                "UPDATE chat_turns SET status = 'interrupted', finished_at = max(created_at, ?) "
                "WHERE status = 'active'",
                (_now(),),
            )

    def list_page(self, offset: int, limit: int) -> dict[str, Any]:
        with connect(self.path) as connection:
            selected = connection.execute("SELECT conversation_id FROM chat_selection").fetchone()
            rows = connection.execute(
                f"SELECT {_SUMMARY} FROM chat_conversations "
                "ORDER BY updated_at DESC, conversation_id DESC LIMIT ? OFFSET ?",
                (limit + 1, offset),
            ).fetchall()
            return {
                "conversations": [_summary(row) for row in rows[:limit]],
                "active_conversation_id": selected["conversation_id"] if selected else None,
                "next_offset": offset + limit if len(rows) > limit else None,
            }

    def model_preference(self) -> dict[str, Any] | None:
        with connect(self.path) as connection:
            row = connection.execute("SELECT runtime, model FROM chat_model_preference").fetchone()
            return dict(row) if row is not None else None

    def set_model_preference(self, runtime: str, model: str | None) -> None:
        with connect(self.path, write=True) as connection:
            connection.execute(
                "INSERT INTO chat_model_preference (singleton, runtime, model) VALUES (1, ?, ?) "
                "ON CONFLICT(singleton) DO UPDATE SET runtime = excluded.runtime, "
                "model = excluded.model",
                (runtime, model),
            )

    def create(self, conversation_id: UUID) -> None:
        identity = str(conversation_id)
        created = _now()
        with connect(self.path, write=True) as connection:
            connection.execute(
                "INSERT INTO chat_conversations VALUES (?, ?, ?, ?, ?)",
                (identity, "New conversation", created, created, _EMPTY_CONTEXT),
            )
            _select(connection, identity)

    def open(self, conversation_id: UUID, before: int | None) -> dict[str, Any]:
        identity = str(conversation_id)
        with connect(self.path, write=before is None) as connection:
            summary = _summary(_conversation(connection, identity))
            if before is None:
                _select(connection, identity)
            turns = connection.execute(
                "SELECT turn_id, position, status, prompt, answer, model, runtime, context, "
                "cited_run_ids, routing_receipt_id, created_at, finished_at FROM chat_turns "
                "WHERE conversation_id = ? AND position < ? ORDER BY position DESC LIMIT ?",
                (identity, before if before is not None else 2**63 - 1, _TURN_PAGE + 1),
            ).fetchall()
            page = [
                {
                    **dict(turn),
                    "context": json.loads(turn["context"]),
                    "cited_run_ids": json.loads(turn["cited_run_ids"]),
                    "operation_ids": self._operation_ids(connection, identity, turn["turn_id"]),
                }
                for turn in reversed(turns[:_TURN_PAGE])
            ]
            return {
                **summary,
                "turns": page,
                "before_turn": turns[_TURN_PAGE - 1]["position"]
                if len(turns) > _TURN_PAGE
                else None,
                "operation_ids": self._operation_ids(connection, identity, None),
            }

    @staticmethod
    def _operation_ids(
        connection: Connection, conversation_id: str, turn_id: str | None
    ) -> list[str]:
        if turn_id is not None:
            condition = "json_extract(record, '$.origin.turn_id') = ?"
            parameters: tuple[object, ...] = (conversation_id, turn_id, _OPERATIONS_PER_ORIGIN)
        else:
            condition = (
                "NOT EXISTS (SELECT 1 FROM chat_turns t "
                "WHERE t.turn_id = json_extract(o.record, '$.origin.turn_id') "
                "AND t.conversation_id = ?)"
            )
            parameters = (conversation_id, conversation_id, _OPERATIONS_PER_ORIGIN)
        rows = connection.execute(
            "SELECT operation_id FROM study_operations o "
            "WHERE json_extract(record, '$.origin.conversation_id') = ? "
            f"AND {condition} ORDER BY created_at DESC, operation_id DESC LIMIT ?",
            parameters,
        )
        return [row["operation_id"] for row in rows]

    def rename(self, conversation_id: UUID, title: str) -> dict[str, Any]:
        identity = str(conversation_id)
        with connect(self.path, write=True) as connection:
            connection.execute(
                "UPDATE chat_conversations SET title = ?, updated_at = max(updated_at, ?) "
                "WHERE conversation_id = ? AND title != ?",
                (title, _now(), identity, title),
            )
            return _summary(_conversation(connection, identity))

    def set_context(self, conversation_id: UUID, context: dict[str, list[str]]) -> dict[str, Any]:
        identity = str(conversation_id)
        with connect(self.path, write=True) as connection:
            self._set_context(connection, identity, _json(context), _now())
            return _summary(_conversation(connection, identity))

    @staticmethod
    def _set_context(connection: Connection, identity: str, context: str, at: str) -> None:
        connection.execute(
            "UPDATE chat_conversations SET context = ?, updated_at = max(updated_at, ?) "
            "WHERE conversation_id = ? AND context != ?",
            (context, at, identity, context),
        )

    def begin(
        self,
        conversation_id: UUID,
        turn_id: UUID,
        prompt: str,
        runtime: str,
        model: str,
        context: dict[str, list[str]] | None,
    ) -> tuple[dict[str, list[str]], list[tuple[str, str]]]:
        identity, created = str(conversation_id), _now()
        with connect(self.path, write=True) as connection:
            conversation = _conversation(connection, identity)
            context_json = _json(context) if context is not None else conversation["context"]
            turn_context = _EMPTY_CONTEXT if runtime == "remote_study" else context_json
            history = connection.execute(
                "SELECT prompt, answer FROM chat_turns WHERE conversation_id = ? "
                "AND status = 'completed' ORDER BY position DESC LIMIT 11",
                (identity,),
            ).fetchall()
            connection.execute(
                "INSERT INTO chat_turns (turn_id, conversation_id, position, status, prompt, "
                "runtime, model, context, cited_run_ids, created_at) "
                "SELECT ?, ?, COALESCE(MAX(position), 0) + 1, 'active', ?, ?, ?, ?, '[]', ? "
                "FROM chat_turns WHERE conversation_id = ?",
                (str(turn_id), identity, prompt, runtime, model, turn_context, created, identity),
            )
            connection.execute(
                "UPDATE chat_conversations SET context = ?, updated_at = max(updated_at, ?) "
                "WHERE conversation_id = ?",
                (context_json, created, identity),
            )
            _select(connection, identity)
            return json.loads(context_json), [(row["prompt"], row["answer"]) for row in history]

    def finish(
        self,
        turn_id: UUID,
        status: str,
        *,
        answer: str | None = None,
        cited_run_ids: tuple[str, ...] = (),
        routing_receipt_id: str | None = None,
    ) -> None:
        now = _now()
        with connect(self.path, write=True) as connection:
            row = connection.execute(
                "UPDATE chat_turns SET status = ?, answer = ?, cited_run_ids = ?, "
                "routing_receipt_id = ?, finished_at = max(created_at, ?) "
                "WHERE turn_id = ? AND status = 'active' "
                "RETURNING conversation_id",
                (status, answer, _json(cited_run_ids), routing_receipt_id, now, str(turn_id)),
            ).fetchone()
            if row is None:
                raise ValueError("The saved generation is no longer active.")
            connection.execute(
                "UPDATE chat_conversations SET updated_at = max(updated_at, ?) "
                "WHERE conversation_id = ?",
                (now, row["conversation_id"]),
            )
