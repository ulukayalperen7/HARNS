"""Real SQLite/PostgreSQL durable operation identity and signal arbitration."""

import os
import sqlite3
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from importlib.resources import files
from pathlib import Path
from uuid import UUID, uuid4

import psycopg
import pytest
from psycopg import sql

from harns.application.operation_records import StudyOperation
from harns.application.research import CompletedRun
from harns.application.snapshots import ArtifactRef, canonical_json
from harns.storage.errors import PublicationConflict
from harns.storage.postgres import PostgresResearchStore
from harns.storage.postgres_operations import PostgresOperationStore
from harns.storage.sqlite_connection import _statements, connect, migrate
from harns.storage.sqlite_operations import SQLiteOperationStore
from harns.storage.sqlite_research import SQLiteResearchStore
from tests.test_weekday_research import inputs

OperationStore = SQLiteOperationStore | PostgresOperationStore
ResearchStore = SQLiteResearchStore | PostgresResearchStore


def candidate() -> StudyOperation:
    request = {
        "snapshot_id": str(uuid4()),
        "parameters": {
            "start": "2026-01-02",
            "split": "2026-01-12",
            "as_of": "2026-01-23",
            "per_side_cost_bps": "0",
        },
        "descriptive": True,
    }
    return StudyOperation(
        uuid4(),
        uuid4(),
        uuid4(),
        "weekday",
        canonical_json(request).decode(),
        None,
        ArtifactRef("a" * 64, "a" * 64, 1),
        datetime.now(UTC),
    )


@pytest.fixture(params=["sqlite", "postgres"])
def stores(
    request: pytest.FixtureRequest, tmp_path: Path
) -> Iterator[tuple[OperationStore, ResearchStore]]:
    if request.param == "sqlite":
        path = tmp_path / "operations.sqlite"
        research = SQLiteResearchStore(path)
        research.migrate()
        operation = SQLiteOperationStore(path)
        operation.migrate()
        yield operation, research
        return
    dsn = os.environ.get("HARNS_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("set HARNS_TEST_DATABASE_URL for PostgreSQL operation checks")
    schema = "test_" + uuid4().hex
    postgres = PostgresResearchStore(dsn, schema=schema)
    postgres.migrate()
    operation_pg = PostgresOperationStore(dsn, schema=schema)
    operation_pg.migrate()
    try:
        yield operation_pg, postgres
    finally:
        with psycopg.connect(dsn) as connection:
            connection.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


def test_register_reopen_and_exact_binding_conflict(
    stores: tuple[OperationStore, ResearchStore],
) -> None:
    store, _ = stores
    first = candidate()
    assert store.find_submission(first.submission_id) is None
    assert store.register(first) == first
    duplicate = replace(
        first,
        operation_id=uuid4(),
        attempt_id=uuid4(),
        created_at=first.created_at + timedelta(seconds=1),
    )
    assert store.register(duplicate) == first
    assert store.get(first.operation_id).operation == first
    assert store.find_submission(first.submission_id) == first
    for changed in (
        replace(
            first,
            origin_json=canonical_json(
                {k: str(uuid4()) for k in ("conversation_id", "turn_id", "handoff_id")}
            ).decode(),
        ),
        replace(first, request_json=first.request_json.replace('"0"', '"1"')),
    ):
        with pytest.raises(PublicationConflict):
            store.register(changed)
    if isinstance(store, SQLiteOperationStore):
        reopened: OperationStore = SQLiteOperationStore(store.path)
    else:
        reopened = PostgresOperationStore(store.dsn, schema=store.schema)
    assert reopened.get(first.operation_id).operation == first
    assert reopened.get(first.operation_id).signal is None


def test_concurrent_registration_keeps_one_server_identity(
    stores: tuple[OperationStore, ResearchStore],
) -> None:
    store, _ = stores
    first = candidate()
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(
            pool.map(
                lambda _: store.register(replace(first, operation_id=uuid4(), attempt_id=uuid4())),
                range(8),
            )
        )
    assert len({result.operation_id for result in results}) == 1
    assert len({result.attempt_id for result in results}) == 1
    assert len(store.list_page(0, 51)) == 1


def test_signal_race_has_one_durable_winner(stores: tuple[OperationStore, ResearchStore]) -> None:
    store, _ = stores
    operation = store.register(candidate())
    at = operation.created_at + timedelta(seconds=1)

    def signal(action: str) -> str:
        try:
            receipt = store.signal(operation.operation_id, action, at)
            assert receipt.signal is not None
            return receipt.signal.action
        except PublicationConflict:
            return "conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(signal, ["dispatch", "cancel"]))
    assert results.count("conflict") == 1
    winner = store.get(operation.operation_id)
    assert winner.signal is not None
    assert winner.signal.action in {"dispatch", "cancel"}
    assert (
        store.signal(operation.operation_id, winner.signal.action, at + timedelta(seconds=1))
        == winner
    )
    with pytest.raises(PublicationConflict):
        store.signal(
            operation.operation_id,
            "cancel" if winner.signal.action == "dispatch" else "dispatch",
            at,
        )


def test_unknown_ids_invalid_signals_and_page_bounds(
    stores: tuple[OperationStore, ResearchStore],
) -> None:
    store, _ = stores
    with pytest.raises(KeyError):
        store.get(uuid4())
    with pytest.raises(KeyError):
        store.signal(uuid4(), "dispatch", datetime.now(UTC))
    with pytest.raises(ValueError):
        store.get(UUID(int=0))
    operation = store.register(candidate())
    for action, at in (
        ("approve", datetime.now(UTC)),
        ("dispatch", datetime.now()),
        ("dispatch", operation.created_at - timedelta(seconds=1)),
    ):
        with pytest.raises(ValueError):
            store.signal(operation.operation_id, action, at)
    for offset, limit in ((-1, 2), (0, 0), (0, 52), (True, 1)):
        with pytest.raises(ValueError):
            store.list_page(offset, limit)
    assert store.get(operation.operation_id).signal is None


def test_pages_are_stable_and_bounded(stores: tuple[OperationStore, ResearchStore]) -> None:
    store, _ = stores
    base = candidate()
    operations = [
        store.register(replace(candidate(), created_at=base.created_at + timedelta(seconds=i)))
        for i in range(5)
    ]
    expected = list(reversed(operations))
    assert [r.operation for r in store.list_page(0, 2)] == expected[:2]
    assert [r.operation for r in store.list_page(2, 2)] == expected[2:4]
    assert [r.operation for r in store.list_page(4, 2)] == expected[4:]


def test_operation_and_signal_sql_mutations_are_rejected(
    stores: tuple[OperationStore, ResearchStore],
) -> None:
    store, _ = stores
    operation = store.register(candidate())
    store.signal(operation.operation_id, "dispatch", datetime.now(UTC))
    for table in ("study_operations", "study_operation_signals"):
        for command in ("UPDATE {table} SET operation_id = operation_id", "DELETE FROM {table}"):
            if isinstance(store, SQLiteOperationStore):
                with (
                    pytest.raises(sqlite3.IntegrityError),
                    connect(store.path, write=True) as connection,
                ):
                    connection.execute(command.format(table=table))
            else:
                with (
                    pytest.raises(psycopg.errors.RaiseException),
                    psycopg.connect(store.dsn) as connection_pg,
                ):
                    connection_pg.execute(
                        sql.SQL(command.format(table="{}.{}")).format(
                            sql.Identifier(store.schema), sql.Identifier(table)
                        )
                    )
    assert store.get(operation.operation_id).operation == operation


def test_financial_receipt_lookup_by_attempt(
    stores: tuple[OperationStore, ResearchStore], tmp_path: Path
) -> None:
    _, research = stores
    artifacts, _, snapshot, _ = inputs(tmp_path / "artifacts")
    research.publish(snapshot)
    record = CompletedRun(uuid4(), uuid4(), (snapshot.snapshot_id,), artifacts.put(b"{}"))
    assert research.find_run_attempt(record.attempt_id) is None
    research.save_run(record)
    assert research.find_run_attempt(record.attempt_id) == record
    with pytest.raises(ValueError):
        research.find_run_attempt(UUID(int=0))


def test_populated_sqlite_migration_one_upgrades_without_rewriting_records(tmp_path: Path) -> None:
    path = tmp_path / "upgrade.sqlite"
    script = files("harns.storage").joinpath("sqlite.sql").read_text()
    digest = sha256(script.encode()).hexdigest()
    assert digest == "c9001fc7ac6800040416c0b2960a73e649f58e8c37cfe2cf7e546095d4fa4b67"
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute(
            "CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY, digest TEXT NOT NULL)"
        )
        for statement in _statements(script):
            connection.execute(statement)
        connection.execute("INSERT INTO schema_migrations VALUES (1, ?)", (digest,))
    research = SQLiteResearchStore(path)
    _, _, snapshot, _ = inputs(tmp_path / "artifacts")
    research.publish(snapshot)
    migrate(path)
    assert research.get_snapshot(snapshot.snapshot_id) == snapshot
    with connect(path) as connection:
        rows = connection.execute(
            "SELECT version,digest FROM schema_migrations ORDER BY version"
        ).fetchall()
    assert [(row["version"], row["digest"]) for row in rows][0] == (1, digest)
    assert [row["version"] for row in rows] == [1, 2]
    operation = candidate()
    assert SQLiteOperationStore(path).register(operation) == operation


@pytest.mark.parametrize("versions", [(2,), (1, 3), (1, 2, 3)])
def test_nonprefix_sqlite_versions_reject_before_schema_changes(
    tmp_path: Path, versions: tuple[int, ...]
) -> None:
    path = tmp_path / "invalid.sqlite"
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute(
            "CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY, digest TEXT NOT NULL)"
        )
        for version in versions:
            filename = "sqlite.sql" if version == 1 else "sqlite_operations.sql"
            digest = sha256(
                files("harns.storage").joinpath(filename).read_text().encode()
            ).hexdigest()
            connection.execute("INSERT INTO schema_migrations VALUES (?, ?)", (version, digest))
    with pytest.raises(ValueError, match="version|checksum"):
        migrate(path)


@pytest.mark.parametrize("change", ["gap", "future", "checksum"])
def test_invalid_migration_history_preserves_registered_operation(
    stores: tuple[OperationStore, ResearchStore], change: str
) -> None:
    store, _ = stores
    operation = store.register(candidate())
    if isinstance(store, SQLiteOperationStore):
        with connect(store.path, write=True) as connection:
            if change == "gap":
                connection.execute("DELETE FROM schema_migrations WHERE version = 1")
            elif change == "future":
                connection.execute("INSERT INTO schema_migrations VALUES (9, 'future')")
            else:
                connection.execute(
                    "UPDATE schema_migrations SET digest = 'invalid' WHERE version = 2"
                )
    else:
        with psycopg.connect(store.dsn) as connection_pg:
            table = sql.SQL("{}.schema_migrations").format(sql.Identifier(store.schema))
            if change == "gap":
                connection_pg.execute(sql.SQL("DELETE FROM {} WHERE version = 1").format(table))
            elif change == "future":
                connection_pg.execute(sql.SQL("INSERT INTO {} VALUES (9, 'future')").format(table))
            else:
                connection_pg.execute(
                    sql.SQL("UPDATE {} SET digest = 'invalid' WHERE version = 2").format(table)
                )
    with pytest.raises(ValueError, match="version|checksum"):
        store.migrate()
    assert store.get(operation.operation_id).operation == operation


def test_missing_sqlite_operation_reads_never_create_database(tmp_path: Path) -> None:
    path = tmp_path / "absent.sqlite"
    store = SQLiteOperationStore(path)
    for read in (
        lambda: store.get(uuid4()),
        lambda: store.find_submission(uuid4()),
        lambda: store.list_page(0, 10),
    ):
        with pytest.raises(sqlite3.Error):
            read()
        assert not path.exists()
