"""Atomic SQLite lifecycle journals survive restart and reject competing transitions."""

import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest

from harns.application.lifecycle import (
    HarnessPolicy,
    HarnessRun,
    LifecycleCommand,
    LifecycleEvent,
    LifecycleService,
    next_run,
)
from harns.application.snapshots import canonical_json
from harns.storage.artifacts import LocalArtifacts
from harns.storage.sqlite_connection import connect, migrate
from harns.storage.sqlite_lifecycle import SQLiteLifecycleStore

NOW = datetime(2026, 11, 20, 12, tzinfo=UTC)


def setup(tmp_path: Path) -> tuple[LifecycleService, HarnessRun]:
    db = tmp_path / "harns.sqlite"
    migrate(db)
    artifacts = LocalArtifacts(tmp_path / "artifacts")
    service = LifecycleService(artifacts, SQLiteLifecycleStore(db))
    run = service.create(
        uuid4(),
        artifacts.put(b'{"question":"authored"}'),
        HarnessPolicy("diagnostic", "1", False, False),
        at=NOW,
    )
    return service, run


def command(
    service: LifecycleService, run: HarnessRun, target: str = "QUESTION_VALIDATED"
) -> LifecycleCommand:
    return LifecycleCommand(
        uuid4(),
        run.revision,
        target,
        "human" if target == "PLAN_APPROVED" else "harness",
        "test-actor",
        NOW,
        service.artifacts.put(b"verified diagnostic"),
    )


def test_lifecycle_restart_retries_and_progressed_creation(tmp_path: Path) -> None:
    service, run = setup(tmp_path)
    first = service.advance(run.run_id, command(service, run))
    second = service.advance(run.run_id, command(service, first.after, "PLAN_APPROVED"))
    reopened = LifecycleService(service.artifacts, SQLiteLifecycleStore(_repository(service).path))
    assert reopened.history(run.run_id) == (first, second)
    assert reopened.advance(run.run_id, first.command) == first
    assert reopened.repository.get(run.run_id) == second.after
    assert (
        reopened.create(run.creation_attempt, run.configuration, run.policy, at=run.created_at)
        == second.after
    )
    with pytest.raises(ValueError, match="creation"):
        reopened.create(
            run.creation_attempt,
            run.configuration,
            replace(run.policy, require_ai=True),
            at=run.created_at,
        )


def test_same_attempt_concurrently_returns_one_event(tmp_path: Path) -> None:
    service, run = setup(tmp_path)
    request = command(service, run)
    with ThreadPoolExecutor(max_workers=4) as pool:
        events = list(pool.map(lambda _: service.advance(run.run_id, request), range(8)))
    assert all(event == events[0] for event in events)
    assert service.history(run.run_id) == (events[0],)


def test_competing_attempts_commit_one_revision_only(tmp_path: Path) -> None:
    service, run = setup(tmp_path)
    requests = (command(service, run), command(service, run))

    def advance(request: LifecycleCommand) -> LifecycleEvent | None:
        try:
            return service.advance(run.run_id, request)
        except ValueError:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        events = tuple(pool.map(advance, requests))
    assert sum(event is not None for event in events) == 1
    assert service.repository.get(run.run_id).revision == 1
    assert len(service.history(run.run_id)) == 1


def test_cross_run_attempt_and_stale_revision_roll_back(tmp_path: Path) -> None:
    service, run = setup(tmp_path)
    request = command(service, run)
    first = service.advance(run.run_id, request)
    other = service.create(uuid4(), run.configuration, run.policy, at=NOW)
    collision = LifecycleEvent(request, other, next_run(other, request))
    with pytest.raises(ValueError, match="attempt"):
        service.repository.append(collision)
    stale_command = replace(request, attempt_id=uuid4())
    stale = LifecycleEvent(stale_command, run, next_run(run, stale_command))
    with pytest.raises(ValueError, match="revision"):
        service.repository.append(stale)
    assert service.repository.get(other.run_id) == other
    assert service.history(other.run_id) == ()
    assert service.history(run.run_id) == (first,)


def test_events_and_terminal_headers_are_immutable(tmp_path: Path) -> None:
    service, run = setup(tmp_path)
    event = service.advance(run.run_id, command(service, run, "CANCELLED"))
    for statement, identity in (
        ("DELETE FROM lifecycle_events WHERE attempt_id = ?", str(event.command.attempt_id)),
        (
            "UPDATE lifecycle_events SET record = record WHERE attempt_id = ?",
            str(event.command.attempt_id),
        ),
        ("DELETE FROM harness_sessions WHERE run_id = ?", str(run.run_id)),
        ("UPDATE harness_sessions SET record = record WHERE run_id = ?", str(run.run_id)),
    ):
        with (
            pytest.raises(sqlite3.IntegrityError),
            connect(_repository(service).path, write=True) as connection,
        ):
            connection.execute(statement, (identity,))
    assert service.history(run.run_id) == (event,)


def test_header_without_corresponding_event_is_rejected(tmp_path: Path) -> None:
    service, run = setup(tmp_path)
    forged = next_run(run, command(service, run))
    with (
        pytest.raises(sqlite3.IntegrityError),
        connect(_repository(service).path, write=True) as connection,
    ):
        connection.execute(
            "UPDATE harness_sessions SET record = ? WHERE run_id = ?",
            (json.dumps(forged.to_dict()), str(run.run_id)),
        )
    assert service.history(run.run_id) == ()


def test_database_rejects_pinned_policy_mutation_during_transition(tmp_path: Path) -> None:
    service, run = setup(tmp_path)
    forged = replace(
        next_run(run, command(service, run)), policy=replace(run.policy, require_ai=True)
    )
    with (
        pytest.raises(sqlite3.IntegrityError, match="identity or revision"),
        connect(_repository(service).path, write=True) as connection,
    ):
        connection.execute(
            "UPDATE harness_sessions SET record = ? WHERE run_id = ?",
            (canonical_json(forged.to_dict()).decode(), str(run.run_id)),
        )
    assert service.repository.get(run.run_id) == run


def test_creation_and_transition_attempt_namespaces_cannot_overlap(tmp_path: Path) -> None:
    service, run = setup(tmp_path)
    request = replace(command(service, run), attempt_id=run.creation_attempt)
    event = LifecycleEvent(request, run, next_run(run, request))
    with pytest.raises(ValueError, match="attempt"):
        service.repository.append(event)
    assert service.history(run.run_id) == ()
    committed = service.advance(run.run_id, command(service, run))
    with pytest.raises(ValueError, match="attempt"):
        service.create(committed.command.attempt_id, run.configuration, run.policy, at=NOW)


@pytest.mark.parametrize("change", ["state", "revision", "assessment", "timestamp"])
def test_adapter_rejects_non_genesis_creation(tmp_path: Path, change: str) -> None:
    service, run = setup(tmp_path)
    initial = replace(run, run_id=uuid4(), creation_attempt=uuid4())
    if change == "state":
        invalid = replace(initial, state="QUESTION_VALIDATED")
    elif change == "revision":
        invalid = replace(initial, revision=1)
    elif change == "assessment":
        invalid = replace(initial, assessment="SUPPORTED")
    else:
        invalid = replace(initial, last_event_at=NOW)
    with pytest.raises(ValueError, match="creation"):
        service.repository.create(invalid)
    with pytest.raises(KeyError):
        service.repository.get(initial.run_id)


def test_header_failure_rolls_back_inserted_event(tmp_path: Path) -> None:
    service, run = setup(tmp_path)
    request = command(service, run)
    with connect(_repository(service).path, write=True) as connection:
        connection.execute(
            "CREATE TRIGGER reject_test_update BEFORE UPDATE ON harness_sessions "
            "BEGIN SELECT RAISE(ABORT, 'test header update rejected'); END"
        )
    with pytest.raises(sqlite3.IntegrityError):
        service.advance(run.run_id, request)
    assert service.repository.find_event(request.attempt_id) is None
    assert service.repository.get(run.run_id) == run
    assert service.history(run.run_id) == ()


def test_find_event_and_find_creation(tmp_path: Path) -> None:
    service, run = setup(tmp_path)
    assert _repository(service).find_creation(run.creation_attempt) == run
    assert _repository(service).find_creation(uuid4()) is None
    assert service.repository.find_event(uuid4()) is None
    event = service.advance(run.run_id, command(service, run))
    assert service.repository.find_event(event.command.attempt_id) == event
    assert _repository(service).find_creation(run.creation_attempt) == event.after


def test_history_raises_keyerror_for_unknown_run(tmp_path: Path) -> None:
    service, _run = setup(tmp_path)
    with pytest.raises(KeyError):
        service.repository.history(uuid4())


def _repository(service: LifecycleService) -> SQLiteLifecycleStore:
    assert isinstance(service.repository, SQLiteLifecycleStore)
    return service.repository
