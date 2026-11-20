"""Local SQLite publication, replay and immutability checks."""

import sqlite3
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from harns.application.research import CompletedRun
from harns.application.snapshots import SnapshotManifest
from harns.storage.artifacts import LocalArtifacts
from harns.storage.sqlite_research import PublicationConflict, SQLiteResearchStore
from tests.test_weekday_research import inputs


@pytest.fixture
def store(tmp_path: Path) -> Iterator[SQLiteResearchStore]:
    path = tmp_path / "harns.sqlite"
    instance = SQLiteResearchStore(path)
    instance.migrate()
    yield instance


def published(store: SQLiteResearchStore, tmp_path: Path) -> SnapshotManifest:
    _, _, manifest, _ = inputs(tmp_path)
    return store.publish(manifest)


def run_record(snapshot: SnapshotManifest, tmp_path: Path) -> CompletedRun:
    ref = LocalArtifacts(tmp_path).put(b'{"analytical_state":"INVESTIGATE"}')
    return CompletedRun(uuid4(), uuid4(), (snapshot.snapshot_id,), ref)


def test_migrate_twice_and_reopen_is_idempotent(tmp_path: Path) -> None:
    path = tmp_path / "harns.sqlite"
    SQLiteResearchStore(path).migrate()
    SQLiteResearchStore(path).migrate()
    assert path.is_file()
    reopened = SQLiteResearchStore(path)
    reopened.migrate()
    manifest = published(reopened, tmp_path)
    assert reopened.get_snapshot(manifest.snapshot_id) == manifest


def test_publish_round_trip_and_same_attempt_reuse(
    store: SQLiteResearchStore, tmp_path: Path
) -> None:
    manifest = published(store, tmp_path)
    assert store.get_snapshot(manifest.snapshot_id) == manifest
    reused = store.publish(replace(manifest, snapshot_id=uuid4()))
    assert reused == manifest
    assert store.get_snapshot(reused.snapshot_id) == manifest


def test_publish_conflicting_fingerprint_raises(store: SQLiteResearchStore, tmp_path: Path) -> None:
    manifest = published(store, tmp_path)
    with pytest.raises(PublicationConflict):
        store.publish(replace(manifest, row_count=manifest.row_count + 1))


def test_completed_run_round_trip_and_same_attempt_reuse(
    store: SQLiteResearchStore, tmp_path: Path
) -> None:
    snapshot = published(store, tmp_path)
    record = run_record(snapshot, tmp_path)
    stored = store.save_run(record)
    assert stored == record
    assert store.get_run(record.run_id) == record
    reused = store.save_run(replace(record, run_id=uuid4()))
    assert reused == record


def test_completed_run_conflict_raises(store: SQLiteResearchStore, tmp_path: Path) -> None:
    snapshot = published(store, tmp_path)
    record = run_record(snapshot, tmp_path)
    store.save_run(record)
    conflicting = replace(record, run_id=uuid4(), report=LocalArtifacts(tmp_path).put(b"{}"))
    with pytest.raises(PublicationConflict):
        store.save_run(conflicting)


def test_concurrent_same_attempt_publishes_one_identity(
    store: SQLiteResearchStore, tmp_path: Path
) -> None:
    manifest = published(store, tmp_path)
    base = replace(manifest, attempt_id=uuid4())
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(
            pool.map(lambda _: store.publish(replace(base, snapshot_id=uuid4())), range(8))
        )
    assert len({item.snapshot_id for item in results}) == 1
    assert store.get_snapshot(results[0].snapshot_id) == results[0]


def test_snapshot_identity_collision_raises_conflict(
    store: SQLiteResearchStore, tmp_path: Path
) -> None:
    manifest = published(store, tmp_path)
    collision = replace(manifest, attempt_id=uuid4())
    with pytest.raises(PublicationConflict):
        store.publish(collision)


def test_run_identity_collision_raises_conflict(store: SQLiteResearchStore, tmp_path: Path) -> None:
    snapshot = published(store, tmp_path)
    record = run_record(snapshot, tmp_path)
    store.save_run(record)
    collision = replace(record, attempt_id=uuid4())
    with pytest.raises(PublicationConflict):
        store.save_run(collision)


def test_invalid_run_reference_rolls_back_entire_run(
    store: SQLiteResearchStore, tmp_path: Path
) -> None:
    ref = LocalArtifacts(tmp_path).put(b"{}")
    record = CompletedRun(uuid4(), uuid4(), (uuid4(),), ref)
    with pytest.raises(sqlite3.IntegrityError):
        store.save_run(record)
    with pytest.raises(KeyError):
        store.get_run(record.run_id)


def test_missing_database_read_does_not_create_a_file(tmp_path: Path) -> None:
    path = tmp_path / "absent.sqlite"
    instance = SQLiteResearchStore(path)
    with pytest.raises(sqlite3.Error):
        instance.get_snapshot(uuid4())
    assert not path.exists()
    with pytest.raises(sqlite3.Error):
        instance.get_run(uuid4())
    assert not path.exists()


def test_direct_sql_mutation_of_published_rows_is_rejected(
    store: SQLiteResearchStore, tmp_path: Path
) -> None:
    from harns.storage.sqlite_connection import connect

    manifest = published(store, tmp_path)
    with pytest.raises(sqlite3.IntegrityError), connect(store.path, write=True) as connection:
        connection.execute(
            "UPDATE snapshots SET fingerprint = ? WHERE snapshot_id = ?",
            ("tampered", str(manifest.snapshot_id)),
        )
    with pytest.raises(sqlite3.IntegrityError), connect(store.path, write=True) as connection:
        connection.execute(
            "DELETE FROM snapshots WHERE snapshot_id = ?",
            (str(manifest.snapshot_id),),
        )
    assert store.get_snapshot(manifest.snapshot_id) == manifest


def test_invalid_identifier_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "harns.sqlite"
    instance = SQLiteResearchStore(path)
    instance.migrate()
    with pytest.raises(ValueError):
        instance.get_snapshot(UUID(int=0))
