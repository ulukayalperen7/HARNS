"""SQLite schema initialization is atomic and read connections cannot create storage."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from harns.storage.sqlite_connection import connect, migrate


def test_schema_reopens_with_foreign_keys_and_wal(tmp_path: Path) -> None:
    path = tmp_path / "harns.sqlite"
    migrate(path)
    migrate(path)
    with connect(path) as connection:
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert connection.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        assert len(connection.execute("SELECT * FROM schema_migrations").fetchall()) == 1
        with pytest.raises(sqlite3.OperationalError):
            connection.execute("DELETE FROM schema_migrations")


def test_missing_database_read_does_not_create_file(tmp_path: Path) -> None:
    path = tmp_path / "absent.sqlite"
    with pytest.raises(sqlite3.OperationalError), connect(path):
        pass
    assert not path.exists()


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
        assert connection.execute("SELECT count(*) FROM schema_migrations").fetchone()[0] == 1


@pytest.mark.parametrize("version", [(3, 44, 5), (3, 50, 6), (3, 51, 2)])
def test_unpatched_wal_runtime_rejects_before_creation(
    version: tuple[int, int, int], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sqlite3, "sqlite_version_info", version)
    path = tmp_path / "unsupported.sqlite"
    with pytest.raises(ValueError, match="WAL-reset"):
        migrate(path)
    assert not path.exists()
