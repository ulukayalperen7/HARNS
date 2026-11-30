"""Real SQLite durable operation identity and signal arbitration."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from importlib.resources import files
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from harns.application.operation_records import StudyOperation
from harns.application.research import CompletedRun
from harns.application.snapshots import ArtifactRef, canonical_json
from harns.storage.errors import PublicationConflict
from harns.storage.sqlite_connection import _statements, connect, migrate
from harns.storage.sqlite_context_catalog import SQLiteContextCatalog
from harns.storage.sqlite_conversations import SQLiteConversationStore
from harns.storage.sqlite_operations import SQLiteOperationStore
from harns.storage.sqlite_research import SQLiteResearchStore
from harns.storage.sqlite_study_evidence import SQLiteStudyEvidence
from tests.test_weekday_research import inputs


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


@pytest.fixture
def stores(tmp_path: Path) -> tuple[SQLiteOperationStore, SQLiteResearchStore]:
    path = tmp_path / "operations.sqlite"
    research = SQLiteResearchStore(path)
    research.migrate()
    return SQLiteOperationStore(path), research


def test_register_reopen_and_exact_binding_conflict(
    stores: tuple[SQLiteOperationStore, SQLiteResearchStore],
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
    reopened = SQLiteOperationStore(store.path)
    assert reopened.get(first.operation_id).operation == first
    assert reopened.get(first.operation_id).signal is None


def test_concurrent_registration_keeps_one_server_identity(
    stores: tuple[SQLiteOperationStore, SQLiteResearchStore],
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


def test_signal_race_has_one_durable_winner(
    stores: tuple[SQLiteOperationStore, SQLiteResearchStore],
) -> None:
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
    stores: tuple[SQLiteOperationStore, SQLiteResearchStore],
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


def test_pages_are_stable_and_bounded(
    stores: tuple[SQLiteOperationStore, SQLiteResearchStore],
) -> None:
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
    stores: tuple[SQLiteOperationStore, SQLiteResearchStore],
) -> None:
    store, _ = stores
    operation = store.register(candidate())
    store.signal(operation.operation_id, "dispatch", datetime.now(UTC))
    for table in ("study_operations", "study_operation_signals"):
        for command in ("UPDATE {table} SET operation_id = operation_id", "DELETE FROM {table}"):
            with (
                pytest.raises(sqlite3.IntegrityError),
                connect(store.path, write=True) as connection,
            ):
                connection.execute(command.format(table=table))
    assert store.get(operation.operation_id).operation == operation


def test_financial_receipt_lookup_by_attempt(
    stores: tuple[SQLiteOperationStore, SQLiteResearchStore], tmp_path: Path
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
    artifacts, _, snapshot, _ = inputs(tmp_path / "artifacts")
    research.publish(snapshot)
    completed = CompletedRun(uuid4(), uuid4(), (snapshot.snapshot_id,), artifacts.put(b"{}"))
    research.save_run(completed)
    migrate(path)
    assert research.get_snapshot(snapshot.snapshot_id) == snapshot
    assert research.get_run(completed.run_id) == completed
    with connect(path) as connection:
        rows = connection.execute(
            "SELECT version,digest FROM schema_migrations ORDER BY version"
        ).fetchall()
        inputs_for_run = connection.execute(
            "SELECT snapshot_id FROM run_inputs WHERE run_id = ?", (str(completed.run_id),)
        ).fetchall()
    assert [(row["version"], row["digest"]) for row in rows[:2]] == [
        (1, digest),
        (2, "9df92ef264926f9dfde119f00d6873d4024a6e782b857119c3a38fc4c0d92c5c"),
    ]
    assert [row["version"] for row in rows] == list(range(1, 14))
    assert [row["snapshot_id"] for row in inputs_for_run] == [str(snapshot.snapshot_id)]
    operation = candidate()
    assert SQLiteOperationStore(path).register(operation) == operation


@pytest.mark.parametrize("workspace_version", [3, 4, 5, 6])
def test_migration_preserves_operation_signals_and_conversation_links(
    tmp_path: Path, workspace_version: int
) -> None:
    path = tmp_path / "upgrade.sqlite"
    prefix = (
        ("sqlite.sql", "c9001fc7ac6800040416c0b2960a73e649f58e8c37cfe2cf7e546095d4fa4b67"),
        (
            "sqlite_operations.sql",
            "9df92ef264926f9dfde119f00d6873d4024a6e782b857119c3a38fc4c0d92c5c",
        ),
        (
            "sqlite_conversations.sql",
            "5f77f19608a0e254e72dd05d3fedf737b901e3af189ec8f4a1c31880f19042d9",
        ),
        (
            "sqlite_catchup_operations.sql",
            "d844abd057bb42aaf7c378c0d289d01cd5e8effc32e89172254f8a77f276fa68",
        ),
        (
            "sqlite_disclosure_operations.sql",
            "1f51912b5552e5e07da9072768bffe42eb34e7006a1c1a3061a20e50b4a9af45",
        ),
        (
            "sqlite_fx_context_operations.sql",
            "bd09d090639e21ec6ef117cb2cd1378a8f9f5e3cb3dd176eeaceaa7ad3f7e587",
        ),
    )
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute(
            "CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY, digest TEXT NOT NULL)"
        )
        for version, (filename, digest) in enumerate(prefix[:workspace_version], start=1):
            script = files("harns.storage").joinpath(filename).read_text()
            assert sha256(script.encode()).hexdigest() == digest
            for statement in _statements(script):
                connection.execute(statement)
            connection.execute("INSERT INTO schema_migrations VALUES (?, ?)", (version, digest))
    operations = SQLiteOperationStore(path)
    chat = SQLiteConversationStore(path)
    conversation_id, turn_id = uuid4(), uuid4()
    chat.create(conversation_id)
    chat.begin(conversation_id, turn_id, "Study the selected instrument", "ollama", "fixture", None)
    with connect(path, write=True) as connection:
        connection.execute(
            "UPDATE chat_turns SET status = 'completed', answer = ?, finished_at = created_at "
            "WHERE turn_id = ?",
            ("Study registered.", str(turn_id)),
        )
    origin = canonical_json(
        {
            "conversation_id": str(conversation_id),
            "turn_id": str(turn_id),
            "handoff_id": str(uuid4()),
        }
    ).decode()
    prior = operations.register(replace(candidate(), origin_json=origin))
    receipts = [operations.signal(prior.operation_id, "dispatch", prior.created_at)]
    if workspace_version >= 4:
        catchup = operations.register(
            replace(
                candidate(),
                kind="catch-up",
                request_json=canonical_json(
                    {
                        "snapshot_ids": [str(uuid4()), str(uuid4())],
                        "parameters": {
                            "start": "2026-01-02",
                            "split": None,
                            "as_of": "2026-01-23",
                            "lag_threshold": "0.05",
                            "reference": "selected_group",
                        },
                        "descriptive": True,
                    }
                ).decode(),
                origin_json=origin,
                created_at=prior.created_at + timedelta(seconds=1),
            )
        )
        receipts.insert(0, operations.signal(catchup.operation_id, "cancel", catchup.created_at))
    disclosure_ref = canonical_json(prior.to_dict()["configuration"]).decode()
    if workspace_version >= 5:
        with connect(path, write=True) as connection:
            connection.execute(
                "INSERT INTO desktop_disclosure_inputs VALUES (?, ?)",
                (prior.configuration.digest, disclosure_ref),
            )

    catalog = SQLiteContextCatalog(path)
    if workspace_version == 6:
        catalog.add("source_manifest", prior.configuration, None)
        assert SQLiteStudyEvidence(path).get(uuid4(), "fx-stock", "1") is None
        with connect(path) as connection:
            assert (
                connection.execute("SELECT max(version) FROM schema_migrations").fetchone()[0] == 6
            )

    migrate(path)

    if workspace_version == 6:
        assert catalog.list("source_manifest") == (prior.configuration,)
    assert [operations.get(r.operation.operation_id) for r in receipts] == receipts
    turn = chat.open(conversation_id, 2)["turns"][0]
    assert turn["turn_id"] == str(turn_id) and turn["answer"] == "Study registered."
    assert turn["routing_receipt_id"] is None
    assert turn["operation_ids"] == [str(r.operation.operation_id) for r in receipts]
    with connect(path) as connection:
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
        if workspace_version >= 5:
            assert connection.execute("SELECT ref FROM desktop_disclosure_inputs").fetchone()[
                0
            ] == (disclosure_ref)
        indexes = {row["name"] for row in connection.execute("PRAGMA index_list(study_operations)")}
        assert {"study_operation_order", "study_operation_chat_origin"} <= indexes
    with pytest.raises(sqlite3.IntegrityError), connect(path, write=True) as connection:
        unknown, at = str(uuid4()), prior.created_at.isoformat()
        connection.execute(
            "INSERT INTO study_operation_signals VALUES (?, ?, ?, ?)",
            (
                unknown,
                "dispatch",
                at,
                canonical_json(
                    {
                        "operation_id": unknown,
                        "action": "dispatch",
                        "at": at,
                    }
                ).decode(),
            ),
        )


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
    stores: tuple[SQLiteOperationStore, SQLiteResearchStore], change: str
) -> None:
    store, _ = stores
    operation = store.register(candidate())
    with connect(store.path, write=True) as connection:
        if change == "gap":
            connection.execute("DELETE FROM schema_migrations WHERE version = 1")
        elif change == "future":
            connection.execute("INSERT INTO schema_migrations VALUES (14, 'future')")
        else:
            connection.execute("UPDATE schema_migrations SET digest = 'invalid' WHERE version = 2")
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
