"""Recipe retries share one durable journal across real concurrent connections."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

from harns.application.scenario_recipes import (
    ScenarioRequest,
    inspect_scenario_review,
    review_scenario,
)
from harns.data.bist_calendar import bist_calendar
from harns.storage.lifecycle import PostgresLifecycleStore
from harns.storage.postgres import PostgresResearchStore
from tests.test_postgres import postgres_store
from tests.test_scenario_sources import source as make_source

__all__ = ["postgres_store"]


def test_recipe_creation_lookup_and_restart(
    postgres_store: PostgresResearchStore, tmp_path: Path
) -> None:
    store, memory, source, cutoff = make_source(tmp_path, "weekday", True)
    for snapshot in memory.records.values():
        postgres_store.publish(snapshot)
    for run in memory.runs.values():
        postgres_store.save_run(run)
    lifecycle = PostgresLifecycleStore(postgres_store.dsn, schema=postgres_store.schema)
    attempt = uuid4()
    assert lifecycle.find_creation(attempt) is None
    request = ScenarioRequest("weekday", source.run_id, cutoff, True)
    result = review_scenario(
        attempt, request, store, postgres_store, lifecycle, calendar=bist_calendar()
    )
    restarted = PostgresLifecycleStore(postgres_store.dsn, schema=postgres_store.schema)
    assert restarted.find_creation(attempt) == result
    assert (
        review_scenario(
            attempt, request, store, postgres_store, restarted, calendar=bist_calendar()
        )
        == result
    )
    report = inspect_scenario_review(
        result.run_id, store, postgres_store, restarted, calendar=bist_calendar()
    )
    assert report["run"] == result.to_dict()
    assert len(restarted.history(result.run_id)[1]) == 11


def test_equivalent_concurrent_recipes_reuse_one_header_and_stage_sequence(
    postgres_store: PostgresResearchStore,
    tmp_path: Path,
) -> None:
    store, memory, source, cutoff = make_source(tmp_path, "weekday", False)
    for snapshot in memory.records.values():
        postgres_store.publish(snapshot)
    for run in memory.runs.values():
        postgres_store.save_run(run)
    lifecycle = PostgresLifecycleStore(postgres_store.dsn, schema=postgres_store.schema)
    attempt = uuid4()
    request = ScenarioRequest("weekday", source.run_id, cutoff, False)
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(
            pool.map(
                lambda _: review_scenario(
                    attempt, request, store, postgres_store, lifecycle, calendar=bist_calendar()
                ),
                range(4),
            )
        )
    assert all(result == results[0] for result in results)
    assert results[0].state == "HUMAN_REVIEW_PENDING"
    assert results[0].assessment == "BLOCKED_BY_DATA_QUALITY"
    assert len(lifecycle.history(results[0].run_id)[1]) == 11
