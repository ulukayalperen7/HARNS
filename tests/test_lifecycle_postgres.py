"""Atomic lifecycle journals survive restart and reject competing transitions."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql

from harns.application.lifecycle import (
    HarnessPolicy,
    HarnessRun,
    LifecycleCommand,
    LifecycleEvent,
    LifecycleService,
    next_run,
)
from harns.storage.artifacts import LocalArtifacts
from harns.storage.postgres import PostgresResearchStore
from tests.test_postgres import postgres_store

__all__ = ["postgres_store"]

NOW = datetime(2026, 11, 19, 20, tzinfo=UTC)


def setup(
    postgres_store: PostgresResearchStore, tmp_path: Path
) -> tuple[LifecycleService, HarnessRun]:
    from harns.storage.lifecycle import PostgresLifecycleStore

    store = LocalArtifacts(tmp_path)
    service = LifecycleService(
        store, PostgresLifecycleStore(postgres_store.dsn, schema=postgres_store.schema)
    )
    run = service.create(
        uuid4(),
        store.put(b'{"question":"authored"}'),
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


def test_lifecycle_restart_retries_and_progressed_creation(
    postgres_store: PostgresResearchStore,
    tmp_path: Path,
) -> None:
    from harns.storage.lifecycle import PostgresLifecycleStore

    service, run = setup(postgres_store, tmp_path)
    first = service.advance(run.run_id, command(service, run))
    second = service.advance(run.run_id, command(service, first.after, "PLAN_APPROVED"))
    reopened = LifecycleService(
        service.artifacts, PostgresLifecycleStore(postgres_store.dsn, schema=postgres_store.schema)
    )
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


def test_same_attempt_concurrently_returns_one_event(
    postgres_store: PostgresResearchStore,
    tmp_path: Path,
) -> None:
    service, run = setup(postgres_store, tmp_path)
    request = command(service, run)
    with ThreadPoolExecutor(max_workers=4) as pool:
        events = list(pool.map(lambda _: service.advance(run.run_id, request), range(8)))
    assert all(event == events[0] for event in events)
    assert service.history(run.run_id) == (events[0],)


def test_competing_attempts_commit_one_revision_only(
    postgres_store: PostgresResearchStore,
    tmp_path: Path,
) -> None:
    service, run = setup(postgres_store, tmp_path)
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


def test_cross_run_attempt_and_stale_revision_roll_back(
    postgres_store: PostgresResearchStore,
    tmp_path: Path,
) -> None:
    service, run = setup(postgres_store, tmp_path)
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


def test_events_and_terminal_headers_are_immutable(
    postgres_store: PostgresResearchStore,
    tmp_path: Path,
) -> None:
    service, run = setup(postgres_store, tmp_path)
    event = service.advance(run.run_id, command(service, run, "CANCELLED"))
    for statement, identity in (
        ("DELETE FROM {}.lifecycle_events WHERE attempt_id = %s", event.command.attempt_id),
        (
            "UPDATE {}.lifecycle_events SET record = record WHERE attempt_id = %s",
            event.command.attempt_id,
        ),
        ("DELETE FROM {}.harness_sessions WHERE run_id = %s", run.run_id),
        ("UPDATE {}.harness_sessions SET record = record WHERE run_id = %s", run.run_id),
    ):
        with (
            pytest.raises(psycopg.errors.RaiseException),
            psycopg.connect(postgres_store.dsn) as connection,
        ):
            connection.execute(
                sql.SQL(statement).format(sql.Identifier(postgres_store.schema)), (identity,)
            )
    assert service.history(run.run_id) == (event,)


def test_header_without_corresponding_event_is_rejected(
    postgres_store: PostgresResearchStore,
    tmp_path: Path,
) -> None:
    from psycopg.types.json import Jsonb

    service, run = setup(postgres_store, tmp_path)
    forged = next_run(run, command(service, run))
    with (
        pytest.raises(psycopg.errors.RaiseException),
        psycopg.connect(postgres_store.dsn) as connection,
    ):
        connection.execute(
            sql.SQL("UPDATE {}.harness_sessions SET record = %s WHERE run_id = %s").format(
                sql.Identifier(postgres_store.schema)
            ),
            (Jsonb(forged.to_dict()), run.run_id),
        )
    assert service.history(run.run_id) == ()


def test_creation_and_transition_attempt_namespaces_cannot_overlap(
    postgres_store: PostgresResearchStore,
    tmp_path: Path,
) -> None:
    service, run = setup(postgres_store, tmp_path)
    request = replace(command(service, run), attempt_id=run.creation_attempt)
    event = LifecycleEvent(request, run, next_run(run, request))
    with pytest.raises(ValueError, match="attempt"):
        service.repository.append(event)
    assert service.history(run.run_id) == ()
    committed = service.advance(run.run_id, command(service, run))
    with pytest.raises(ValueError, match="attempt"):
        service.create(committed.command.attempt_id, run.configuration, run.policy, at=NOW)


@pytest.mark.parametrize("change", ["state", "revision", "assessment", "timestamp"])
def test_adapter_rejects_non_genesis_creation(
    postgres_store: PostgresResearchStore,
    tmp_path: Path,
    change: str,
) -> None:
    service, run = setup(postgres_store, tmp_path)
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


def test_header_failure_rolls_back_inserted_event(
    postgres_store: PostgresResearchStore,
    tmp_path: Path,
) -> None:
    service, run = setup(postgres_store, tmp_path)
    request = command(service, run)
    with psycopg.connect(postgres_store.dsn) as connection:
        connection.execute(
            sql.SQL(
                "CREATE TRIGGER reject_test_update BEFORE UPDATE ON {}.harness_sessions "
                "FOR EACH ROW EXECUTE FUNCTION {}.immutable_record()"
            ).format(sql.Identifier(postgres_store.schema), sql.Identifier(postgres_store.schema))
        )
    with pytest.raises(psycopg.errors.RaiseException):
        service.advance(run.run_id, request)
    assert service.repository.find_event(request.attempt_id) is None
    assert service.repository.get(run.run_id) == run
    assert service.history(run.run_id) == ()


def test_database_rejects_pinned_configuration_mutation(
    postgres_store: PostgresResearchStore,
    tmp_path: Path,
) -> None:
    from psycopg.types.json import Jsonb

    service, run = setup(postgres_store, tmp_path)
    record = run.to_dict()
    record["policy"] = {**record["policy"], "require_ai": True}
    with (
        pytest.raises(psycopg.errors.RaiseException),
        psycopg.connect(postgres_store.dsn) as connection,
    ):
        connection.execute(
            sql.SQL("UPDATE {}.harness_sessions SET record = %s WHERE run_id = %s").format(
                sql.Identifier(postgres_store.schema)
            ),
            (Jsonb(record), run.run_id),
        )
    assert service.repository.get(run.run_id) == run


def test_history_works_with_database_read_only_transactions(
    postgres_store: PostgresResearchStore,
    tmp_path: Path,
) -> None:
    from psycopg.conninfo import make_conninfo

    from harns.storage.lifecycle import PostgresLifecycleStore

    service, run = setup(postgres_store, tmp_path)
    event = service.advance(run.run_id, command(service, run))
    dsn = make_conninfo(postgres_store.dsn, options="-c default_transaction_read_only=on")
    readonly = LifecycleService(
        service.artifacts, PostgresLifecycleStore(dsn, schema=postgres_store.schema)
    )
    assert readonly.inspect(run.run_id) == (event.after, (event,))


def test_original_migration_bytes_are_pinned() -> None:
    from hashlib import sha256
    from importlib.resources import files

    expected = {
        "schema.sql": "fc3ad1e08613fec19a3dbd4701543faac95504442f848d1f37399dd6f1515437",
        "research.sql": "a0a7daec8aee236ddb652e089ccb6fc179622a90eaa38bee5c80d6672367d903",
    }
    for name, digest in expected.items():
        assert sha256(files("harns.storage").joinpath(name).read_bytes()).hexdigest() == digest


def test_additive_migration_preserves_existing_snapshots_and_completed_runs(tmp_path: Path) -> None:
    import os
    from hashlib import sha256
    from importlib.resources import files

    from harns.application.research import CompletedRun
    from tests.test_postgres import published

    dsn = os.environ.get("HARNS_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("isolated PostgreSQL test database required")
    schema = "test_" + uuid4().hex
    store = PostgresResearchStore(dsn, schema=schema)
    try:
        with psycopg.connect(dsn) as connection:
            connection.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
            connection.execute(
                sql.SQL("SET LOCAL search_path TO {}, pg_catalog").format(sql.Identifier(schema))
            )
            connection.execute(
                "CREATE TABLE schema_migrations (version integer PRIMARY KEY, digest text NOT NULL)"
            )
            for version, name in enumerate(("schema.sql", "research.sql"), 1):
                payload = files("harns.storage").joinpath(name).read_text()
                connection.execute(payload)
                connection.execute(
                    "INSERT INTO schema_migrations VALUES (%s, %s)",
                    (version, sha256(payload.encode()).hexdigest()),
                )
        snapshot = published(store, tmp_path)
        record = CompletedRun(
            uuid4(),
            uuid4(),
            (snapshot.snapshot_id,),
            LocalArtifacts(tmp_path).put(b'{"fixture":"migration"}'),
        )
        store.save_run(record)
        store.migrate()
        store.migrate()
        assert store.get_snapshot(snapshot.snapshot_id) == snapshot
        assert store.get_run(record.run_id) == record
        with psycopg.connect(dsn) as connection:
            rows = connection.execute(
                sql.SQL("SELECT version FROM {}.schema_migrations ORDER BY version").format(
                    sql.Identifier(schema)
                )
            ).fetchall()
            assert rows == [(1,), (2,), (3,), (4,)]
    finally:
        with psycopg.connect(dsn) as connection:
            connection.execute(
                sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(schema))
            )
