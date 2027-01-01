"""SQLite schema initialization is atomic and read connections cannot create storage."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from hashlib import sha256
from importlib.resources import files
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from harns.storage import sqlite_connection
from harns.storage.sqlite_connection import connect, migrate
from harns.storage.sqlite_conversations import SQLiteConversationStore


@pytest.mark.parametrize("code", [sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED, 261, 262])
def test_wal_initialization_retries_transient_lock(
    code: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    attempts = 0

    class BusyOnce(sqlite3.Connection):
        def execute(self, sql: str, parameters: Any = (), /) -> sqlite3.Cursor:
            nonlocal attempts
            if sql == "PRAGMA journal_mode=WAL":
                attempts += 1
                if attempts == 1:
                    error = sqlite3.OperationalError("database is locked")
                    error.sqlite_errorcode = code
                    raise error
            return super().execute(sql, parameters)

    original_connect = sqlite3.connect
    monkeypatch.setattr(
        sqlite3,
        "connect",
        lambda *args, **kwargs: original_connect(*args, factory=BusyOnce, **kwargs),
    )
    path = tmp_path / "harns.sqlite"
    migrate(path)
    with connect(path) as connection:
        assert connection.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        assert connection.execute("SELECT count(*) FROM schema_migrations").fetchone()[0] == 16


@pytest.mark.parametrize(
    ("statement", "code"),
    [
        ("PRAGMA journal_mode=WAL", sqlite3.SQLITE_IOERR),
        ("PRAGMA journal_mode=WAL", None),
        ("BEGIN IMMEDIATE", sqlite3.SQLITE_BUSY),
    ],
)
def test_initialization_does_not_retry_other_errors(
    statement: str, code: int | None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    error = sqlite3.OperationalError("initialization failed")
    if code is not None:
        error.sqlite_errorcode = code
    failed = False

    class FailsOnce(sqlite3.Connection):
        def execute(self, sql: str, parameters: Any = (), /) -> sqlite3.Cursor:
            nonlocal failed
            if sql == statement and not failed:
                failed = True
                raise error
            return super().execute(sql, parameters)

    original_connect = sqlite3.connect
    monkeypatch.setattr(
        sqlite3,
        "connect",
        lambda *args, **kwargs: original_connect(*args, factory=FailsOnce, **kwargs),
    )
    with pytest.raises(sqlite3.OperationalError) as caught:
        migrate(tmp_path / "harns.sqlite")
    assert caught.value is error


def test_wal_lock_wait_expires_without_starting_schema(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    error = sqlite3.OperationalError("database is locked")
    error.sqlite_errorcode = sqlite3.SQLITE_BUSY
    clock = iter([0.0, 0.0, 5.0])
    monkeypatch.setattr(sqlite_connection, "monotonic", lambda: next(clock))
    monkeypatch.setattr(sqlite_connection, "sleep", lambda _: None)

    class AlwaysBusy(sqlite3.Connection):
        def execute(self, sql: str, parameters: Any = (), /) -> sqlite3.Cursor:
            if sql == "PRAGMA journal_mode=WAL":
                raise error
            return super().execute(sql, parameters)

    original_connect = sqlite3.connect
    monkeypatch.setattr(
        sqlite3,
        "connect",
        lambda *args, **kwargs: original_connect(*args, factory=AlwaysBusy, **kwargs),
    )
    path = tmp_path / "harns.sqlite"
    with pytest.raises(sqlite3.OperationalError) as caught:
        migrate(path)
    assert caught.value is error
    with closing(original_connect(path)) as connection:
        assert connection.execute("SELECT name FROM sqlite_master").fetchall() == []


def test_schema_reopens_with_foreign_keys_and_wal(tmp_path: Path) -> None:
    path = tmp_path / "harns.sqlite"
    migrate(path)
    migrate(path)
    with connect(path) as connection:
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert connection.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        assert len(connection.execute("SELECT * FROM schema_migrations").fetchall()) == 16
        with pytest.raises(sqlite3.OperationalError):
            connection.execute("DELETE FROM schema_migrations")


def test_missing_database_read_does_not_create_file(tmp_path: Path) -> None:
    path = tmp_path / "absent.sqlite"
    with pytest.raises(sqlite3.OperationalError), connect(path):
        pass
    assert not path.exists()


def test_conversation_migration_appends_to_an_existing_workspace(tmp_path: Path) -> None:
    path = tmp_path / "harns.sqlite"
    prefix = []
    with closing(sqlite3.connect(path, autocommit=True)) as connection:
        connection.execute(
            "CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY, digest TEXT NOT NULL)"
        )
        for version, filename in enumerate(("sqlite.sql", "sqlite_operations.sql"), start=1):
            script = files("harns.storage").joinpath(filename).read_text()
            connection.executescript(script)
            prefix.append((version, sha256(script.encode()).hexdigest()))
        connection.executemany("INSERT INTO schema_migrations VALUES (?, ?)", prefix)

    migrate(path)
    with connect(path) as connection:
        versions = connection.execute("SELECT * FROM schema_migrations ORDER BY version")
        assert [tuple(row) for row in versions][:2] == prefix
        assert connection.execute("SELECT COUNT(*) FROM chat_conversations").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM study_operations").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM watchlist").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM market_filters").fetchone()[0] == 0
        assert (
            connection.execute("SELECT COUNT(*) FROM desktop_disclosure_inputs").fetchone()[0] == 0
        )
        assert (
            connection.execute("SELECT COUNT(*) FROM research_context_catalog").fetchone()[0] == 0
        )


def test_provider_migration_keeps_historical_routing_receipts(tmp_path: Path) -> None:
    path = tmp_path / "harns.sqlite"
    migrate(path)
    store = SQLiteConversationStore(path)
    conversation, turn, receipt = uuid4(), uuid4(), str(uuid4())
    store.create(conversation)
    store.begin(conversation, turn, "historical question", "remote_study", "historic", None)
    store.finish(turn, "completed", answer="Verified history", routing_receipt_id=receipt)
    before = store.open(conversation, None)

    with connect(path, write=True) as connection:
        connection.execute("DROP TABLE provider_settings")
        connection.execute("DROP TABLE market_listings")
        connection.execute("DROP TABLE market_registry_sync")
        connection.execute("DROP INDEX market_prices_symbol_time")
        connection.execute("DROP INDEX market_prices_instrument")
        connection.execute("DROP INDEX ecb_reference_capture_lookup")
        connection.execute("DELETE FROM schema_migrations WHERE version >= 14")
    migrate(path)
    assert store.open(conversation, None) == before
    with connect(path) as connection:
        assert (
            connection.execute("SELECT routing_receipt_id FROM chat_turns").fetchone()[0] == receipt
        )


def test_migration_checksum_changes_reject_without_replacing_history(tmp_path: Path) -> None:
    path = tmp_path / "harns.sqlite"
    migrate(path)
    with connect(path, write=True) as connection:
        connection.execute("UPDATE schema_migrations SET digest = 'invalid'")
    with pytest.raises(ValueError, match="checksum"):
        migrate(path)
    with connect(path) as connection:
        assert connection.execute("SELECT digest FROM schema_migrations").fetchone()[0] == "invalid"


def test_concurrent_initialization_keeps_one_schema(tmp_path: Path) -> None:
    path = tmp_path / "harns.sqlite"
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda _: migrate(path), range(8)))
    with connect(path) as connection:
        assert connection.execute("SELECT count(*) FROM schema_migrations").fetchone()[0] == 16


@pytest.mark.parametrize("version", [(3, 44, 5), (3, 50, 6), (3, 51, 2)])
def test_unpatched_wal_runtime_rejects_before_creation(
    version: tuple[int, int, int], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sqlite3, "sqlite_version_info", version)
    path = tmp_path / "unsupported.sqlite"
    with pytest.raises(ValueError, match="WAL-reset"):
        migrate(path)
    assert not path.exists()
