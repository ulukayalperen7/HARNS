"""New controlled requests converge across independent PostgreSQL connections."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

from harns.application.weekday_analysis import inspect_weekday_analysis, start_weekday_analysis
from harns.application.weekday_requests import WeekdayRequest
from harns.data.bist_calendar import bist_calendar
from harns.storage.lifecycle import PostgresLifecycleStore
from harns.storage.postgres import PostgresResearchStore
from tests.test_postgres import postgres_store
from tests.test_weekday_research import inputs

__all__ = ["postgres_store"]


def test_parallel_new_analysis_retries_publish_one_financial_result(
    postgres_store: PostgresResearchStore, tmp_path: Path
) -> None:
    store, memory, snapshot, config = inputs(tmp_path)
    postgres_store.publish(snapshot)
    lifecycle = PostgresLifecycleStore(postgres_store.dsn, schema=postgres_store.schema)
    request, attempt = WeekdayRequest(snapshot.snapshot_id, config, True), uuid4()
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(
            pool.map(
                lambda _: start_weekday_analysis(
                    attempt, request, store, postgres_store, lifecycle, calendar=bist_calendar()
                ),
                range(4),
            )
        )
    assert all(run == results[0] for run in results)
    run = results[0]
    assert run.state == "HUMAN_REVIEW_PENDING"
    assert len(lifecycle.history(run.run_id)[1]) == 11
    restarted = PostgresLifecycleStore(postgres_store.dsn, schema=postgres_store.schema)
    view = inspect_weekday_analysis(
        run.run_id, store, postgres_store, restarted, calendar=bist_calendar()
    )
    assert view["source_run"]["snapshot_ids"] == [str(snapshot.snapshot_id)]
    assert (
        start_weekday_analysis(
            attempt, request, store, postgres_store, restarted, calendar=bist_calendar()
        )
        == run
    )
