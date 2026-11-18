"""Real PostgreSQL publication/concurrency checks in an isolated temporary schema."""

import os
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import pytest

from harns.application.acquisition import acquire
from harns.application.snapshots import SnapshotManifest, publish_acquisition
from harns.storage.artifacts import LocalArtifacts
from harns.storage.postgres import PostgresResearchStore, PublicationConflict
from tests.test_acquisition import Simulator, setup


@pytest.fixture
def postgres_store() -> Iterator[PostgresResearchStore]:
    import psycopg
    from psycopg import sql

    dsn = os.environ.get("HARNS_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("set HARNS_TEST_DATABASE_URL to an isolated PostgreSQL test database")
    schema = "test_" + uuid4().hex
    store = PostgresResearchStore(dsn, schema=schema)
    store.migrate()
    store.migrate()
    yield store
    with psycopg.connect(dsn) as connection:
        connection.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


def published(store: PostgresResearchStore, tmp_path: Path) -> SnapshotManifest:
    registry, request = setup()
    return publish_acquisition(
        uuid4(), acquire(registry, request, (Simulator(),)), LocalArtifacts(tmp_path), store
    )


def test_manifest_survives_connection_restart_and_rejects_conflict(
    postgres_store: PostgresResearchStore, tmp_path: Path
) -> None:
    manifest = published(postgres_store, tmp_path)
    reopened = PostgresResearchStore(postgres_store.dsn, schema=postgres_store.schema)
    assert reopened.get_snapshot(manifest.snapshot_id) == manifest
    assert reopened.publish(replace(manifest, snapshot_id=uuid4())) == manifest
    with pytest.raises(PublicationConflict):
        reopened.publish(replace(manifest, row_count=999))


def test_concurrent_same_attempt_publishes_one_identity(
    postgres_store: PostgresResearchStore, tmp_path: Path
) -> None:
    manifest = published(postgres_store, tmp_path)
    manifest = replace(manifest, attempt_id=uuid4(), snapshot_id=uuid4())
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(
            pool.map(
                lambda _: postgres_store.publish(replace(manifest, snapshot_id=uuid4())), range(8)
            )
        )
    assert len({item.snapshot_id for item in results}) == 1


def test_database_rejects_mutation_of_published_snapshot(
    postgres_store: PostgresResearchStore, tmp_path: Path
) -> None:
    import psycopg
    from psycopg import sql

    manifest = published(postgres_store, tmp_path)
    with (
        pytest.raises(psycopg.errors.RaiseException),
        psycopg.connect(postgres_store.dsn) as connection,
    ):
        connection.execute(
            sql.SQL("DELETE FROM {}.snapshots WHERE snapshot_id = %s").format(
                sql.Identifier(postgres_store.schema)
            ),
            (manifest.snapshot_id,),
        )
    assert postgres_store.get_snapshot(manifest.snapshot_id) == manifest
