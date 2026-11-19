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
from harns.data.bist_calendar import bist_calendar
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


def test_completed_workflow_replays_from_postgresql_after_restart(
    postgres_store: PostgresResearchStore, tmp_path: Path
) -> None:
    from datetime import date

    from harns.analytics.catchup import CatchUpConfig
    from harns.application.research import replay_run, run_catchup

    first = published(postgres_store, tmp_path)
    second = published(postgres_store, tmp_path)
    second = postgres_store.publish(
        replace(second, snapshot_id=uuid4(), attempt_id=uuid4(), symbol="B")
    )
    artifacts = LocalArtifacts(tmp_path)
    config = CatchUpConfig(date(2026, 11, 1), date(2026, 11, 3), lookback=1)
    attempt = uuid4()
    run = run_catchup(
        attempt,
        (first.snapshot_id, second.snapshot_id),
        config,
        artifacts,
        postgres_store,
        descriptive=True,
        calendar=bist_calendar(),
    )
    reopened = PostgresResearchStore(postgres_store.dsn, schema=postgres_store.schema)
    assert reopened.get_run(run.run_id) == run
    assert replay_run(run.run_id, artifacts, reopened)["analytical_state"] == "INVESTIGATE"
    assert (
        run_catchup(
            attempt,
            (first.snapshot_id, second.snapshot_id),
            config,
            artifacts,
            reopened,
            descriptive=True,
            calendar=bist_calendar(),
        )
        == run
    )


def test_invalid_run_reference_rolls_back_entire_run(
    postgres_store: PostgresResearchStore, tmp_path: Path
) -> None:
    import psycopg

    from harns.application.research import CompletedRun

    ref = LocalArtifacts(tmp_path).put(b"{}")
    record = CompletedRun(uuid4(), uuid4(), (uuid4(),), ref)
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        postgres_store.save_run(record)
    with pytest.raises(KeyError):
        postgres_store.get_run(record.run_id)


def test_weekday_workflow_persists_retries_and_replays_across_connections(
    postgres_store: PostgresResearchStore, tmp_path: Path
) -> None:
    from harns.application.research import replay_run
    from harns.application.weekday_research import run_weekday
    from tests.test_weekday_research import inputs

    artifacts, _, snapshot, config = inputs(tmp_path)
    postgres_store.publish(snapshot)
    attempt = uuid4()
    run = run_weekday(
        attempt,
        snapshot.snapshot_id,
        config,
        artifacts,
        postgres_store,
        calendar=bist_calendar(),
        descriptive=True,
    )
    reopened = PostgresResearchStore(postgres_store.dsn, schema=postgres_store.schema)
    assert reopened.get_run(run.run_id) == run
    assert replay_run(run.run_id, artifacts, reopened)["analytical_state"] == "INVESTIGATE"
    assert (
        run_weekday(
            attempt,
            snapshot.snapshot_id,
            config,
            artifacts,
            reopened,
            calendar=bist_calendar(),
            descriptive=True,
        )
        == run
    )
    with pytest.raises(PublicationConflict):
        run_weekday(
            attempt,
            snapshot.snapshot_id,
            replace(config, as_of=config.as_of.replace(day=22)),
            artifacts,
            reopened,
            calendar=bist_calendar(),
            descriptive=True,
        )


def test_reversal_workflow_persists_and_replays_across_connections(
    postgres_store: PostgresResearchStore, tmp_path: Path
) -> None:
    from harns.application.research import replay_run
    from harns.application.reversal_research import run_reversal
    from tests.test_reversal_research import config
    from tests.test_weekday_research import inputs

    artifacts, _, snapshot, _ = inputs(tmp_path)
    postgres_store.publish(snapshot)
    attempt = uuid4()
    run = run_reversal(
        attempt,
        snapshot.snapshot_id,
        config(),
        artifacts,
        postgres_store,
        calendar=bist_calendar(),
        descriptive=True,
    )
    reopened = PostgresResearchStore(postgres_store.dsn, schema=postgres_store.schema)
    assert reopened.get_run(run.run_id) == run
    assert replay_run(run.run_id, artifacts, reopened)["analytical_state"] == "INVESTIGATE"
    assert (
        run_reversal(
            attempt,
            snapshot.snapshot_id,
            config(),
            artifacts,
            reopened,
            calendar=bist_calendar(),
            descriptive=True,
        )
        == run
    )


def test_technical_catalogue_cli_persists_and_replays_across_connections(
    postgres_store: PostgresResearchStore,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    import json

    import harns.interfaces.research as composition
    from harns.application.research import replay_run
    from harns.interfaces.cli import main
    from tests.test_weekday_research import inputs

    artifacts, _, snapshot, _ = inputs(tmp_path)
    postgres_store.publish(snapshot)
    monkeypatch.setenv("HARNS_DATABASE_URL", postgres_store.dsn)
    monkeypatch.setattr(composition, "PostgresResearchStore", lambda dsn: postgres_store)
    attempt = uuid4()
    args = [
        "technical-events",
        "--snapshot",
        str(snapshot.snapshot_id),
        "--start",
        "2026-01-05",
        "--split",
        "2026-01-15",
        "--as-of",
        "2026-01-23",
        "--attempt-id",
        str(attempt),
        "--descriptive",
        "--artifacts",
        str(tmp_path),
    ]
    assert main(args) == 0
    first = json.loads(capsys.readouterr().out)
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out) == first
    reopened = PostgresResearchStore(postgres_store.dsn, schema=postgres_store.schema)
    from uuid import UUID

    report = replay_run(UUID(first["run_id"]), artifacts, reopened)
    assert report == first["report"]
    assert report["workflow"] == "technical_event_catalog_study"


def test_strategy_metrics_cli_persists_without_an_implicit_risk_free_rate(
    postgres_store: PostgresResearchStore,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    import json

    import harns.interfaces.research as composition
    from harns.application.backtest_research import run_sma_backtest
    from harns.interfaces.cli import main
    from tests.test_backtest_research import fixture

    store, _, snapshot, config = fixture(tmp_path)
    postgres_store.publish(snapshot)
    source = run_sma_backtest(
        uuid4(),
        snapshot.snapshot_id,
        config,
        store,
        postgres_store,
        calendar=bist_calendar(),
        descriptive=True,
    )
    monkeypatch.setenv("HARNS_DATABASE_URL", postgres_store.dsn)
    monkeypatch.setattr(composition, "PostgresResearchStore", lambda dsn: postgres_store)
    args = [
        "strategy-metrics",
        "--source-run",
        str(source.run_id),
        "--sessions-per-year",
        "252",
        "--attempt-id",
        str(uuid4()),
        "--descriptive",
        "--artifacts",
        str(tmp_path),
    ]
    assert main(args) == 0
    first = json.loads(capsys.readouterr().out)
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out) == first
    metrics = first["report"]["periods"]["full"]["strategy"]
    assert (
        metrics["sharpe_reason"] == "risk_free_not_supplied" and metrics["session_sharpe"] is None
    )
    assert first["report"]["periods"]["full"]["buy_and_hold"] is not None


def test_catchup_cli_persists_selected_group_reference_and_retries(
    postgres_store: PostgresResearchStore,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    import json

    import harns.interfaces.research as composition
    from harns.interfaces.cli import main

    first = published(postgres_store, tmp_path)
    second = published(postgres_store, tmp_path)
    second = postgres_store.publish(
        replace(second, snapshot_id=uuid4(), attempt_id=uuid4(), symbol="B")
    )
    monkeypatch.setenv("HARNS_DATABASE_URL", postgres_store.dsn)
    monkeypatch.setattr(composition, "PostgresResearchStore", lambda dsn: postgres_store)
    args = [
        "catch-up",
        "--snapshot",
        str(first.snapshot_id),
        "--snapshot",
        str(second.snapshot_id),
        "--start",
        "2026-11-01",
        "--as-of",
        "2026-11-03",
        "--lookback",
        "1",
        "--reference",
        "selected_group",
        "--descriptive",
        "--attempt-id",
        str(uuid4()),
        "--artifacts",
        str(tmp_path),
    ]
    assert main(args) == 0
    output = json.loads(capsys.readouterr().out)
    assert main(args) == 0 and json.loads(capsys.readouterr().out) == output
    assert output["report"]["parameters"]["reference"] == "selected_group"
    assert output["report"]["reference_definition"] == "explicit_group_including_target"
    assert output["report"]["workflow_version"] == "5"


def test_stability_cli_reproduces_published_performance_and_retries(
    postgres_store: PostgresResearchStore,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    import json

    import harns.interfaces.research as composition
    from harns.interfaces.cli import main
    from tests.test_stability_research import performance

    _, memory, source = performance(tmp_path)
    for snapshot in memory.records.values():
        postgres_store.publish(snapshot)
    for record in memory.runs.values():
        postgres_store.save_run(record)
    monkeypatch.setenv("HARNS_DATABASE_URL", postgres_store.dsn)
    monkeypatch.setattr(composition, "PostgresResearchStore", lambda dsn: postgres_store)
    args = [
        "strategy-stability",
        "--source-run",
        str(source.run_id),
        "--max-lag",
        "1",
        "--lookback",
        "2",
        "--attempt-id",
        str(uuid4()),
        "--descriptive",
        "--artifacts",
        str(tmp_path),
    ]
    assert main(args) == 0
    first = json.loads(capsys.readouterr().out)
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out) == first
    assert first["report"]["uncertainty"]["finite_sample_correction"] is False
    assert first["report"]["periods"]["full"]["stability"]["strategy"] is not None


def test_report_package_cli_reuses_published_sources_and_exports_views(
    postgres_store: PostgresResearchStore,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    import json

    import harns.interfaces.research as composition
    from harns.interfaces.cli import main
    from tests.test_report_package import package_inputs

    store, memory, index, _ = package_inputs(tmp_path / "objects", all_scenarios=True)
    for snapshot in memory.records.values():
        postgres_store.publish(snapshot)
    for source in memory.runs.values():
        postgres_store.save_run(source)
    monkeypatch.setenv("HARNS_DATABASE_URL", postgres_store.dsn)
    monkeypatch.setattr(composition, "PostgresResearchStore", lambda dsn: postgres_store)
    index_file = tmp_path / "index.json"
    index_file.write_bytes(index)
    args = [
        "report-package",
        "--index",
        str(index_file),
        "--artifacts",
        str(store.root),
        "--attempt-id",
        str(uuid4()),
        "--output-dir",
        str(tmp_path / "export"),
    ]
    assert main(args) == 0
    first = json.loads(capsys.readouterr().out)
    assert main(args) == 0 and json.loads(capsys.readouterr().out) == first
    assert first["all_required_scenarios_present"] and not first["course_complete"]
    assert (tmp_path / "export" / "scenario_3.md").is_file()


def test_disclosure_reaction_persists_and_replays_across_connections(
    postgres_store: PostgresResearchStore, tmp_path: Path
) -> None:
    from harns.application.disclosure_research import run_disclosure_reaction
    from harns.application.research import replay_run
    from tests.test_disclosure_research import inputs

    artifacts, memory, identities, refs, config, assumptions = inputs(tmp_path)
    for identity in identities:
        postgres_store.publish(memory.get_snapshot(identity))
    attempt = uuid4()
    run = run_disclosure_reaction(
        attempt,
        identities,
        refs,
        config,
        artifacts,
        postgres_store,
        calendar=bist_calendar(),
        descriptive=True,
        assumptions=assumptions,
    )
    reopened = PostgresResearchStore(postgres_store.dsn, schema=postgres_store.schema)
    assert reopened.get_run(run.run_id) == run
    assert replay_run(run.run_id, artifacts, reopened)["analytical_state"] == "INVESTIGATE"
    assert (
        run_disclosure_reaction(
            attempt,
            identities,
            refs,
            config,
            artifacts,
            reopened,
            calendar=bist_calendar(),
            descriptive=True,
            assumptions=assumptions,
        )
        == run
    )
    with pytest.raises(PublicationConflict):
        run_disclosure_reaction(
            attempt,
            identities,
            refs,
            replace(config, horizons=(1, 5)),
            artifacts,
            reopened,
            calendar=bist_calendar(),
            descriptive=True,
            assumptions=assumptions,
        )
