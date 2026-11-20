"""The existing financial recipes use file-local storage without calculation changes."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

import pytest

from harns.application.scenario_recipes import (
    ScenarioRequest,
    inspect_scenario_review,
    review_scenario,
)
from harns.application.weekday_analysis import inspect_weekday_analysis, start_weekday_analysis
from harns.application.weekday_requests import WeekdayRequest
from harns.data.bist_calendar import bist_calendar
from harns.storage.sqlite_lifecycle import SQLiteLifecycleStore
from harns.storage.sqlite_research import SQLiteResearchStore
from tests.test_scenario_sources import source as make_source
from tests.test_weekday_research import inputs


@pytest.mark.parametrize(
    "kind", ["catch-up", "weekday", "technical-events", "disclosure-reaction", "fx-stock"]
)
@pytest.mark.parametrize("descriptive", [False, True])
def test_retained_scenarios_keep_exact_results_on_sqlite(
    tmp_path: Path, kind: str, descriptive: bool
) -> None:
    artifacts, memory, source, cutoff = make_source(tmp_path / "artifacts", kind, descriptive)
    path = tmp_path / "harns.sqlite"
    research = SQLiteResearchStore(path)
    research.migrate()
    for snapshot in memory.records.values():
        research.publish(snapshot)
    for record in memory.runs.values():
        research.save_run(record)
    lifecycle = SQLiteLifecycleStore(path)
    request, attempt = ScenarioRequest(kind, source.run_id, cutoff, descriptive), uuid4()
    assert lifecycle.find_creation(attempt) is None
    run = review_scenario(
        attempt, request, artifacts, research, lifecycle, calendar=bist_calendar()
    )
    assert run.state == "HUMAN_REVIEW_PENDING"
    before = lifecycle.history(run.run_id)
    reopened = SQLiteLifecycleStore(path)
    assert reopened.find_creation(attempt) == run
    assert (
        review_scenario(attempt, request, artifacts, research, reopened, calendar=bist_calendar())
        == run
    )
    assert reopened.history(run.run_id) == before
    view = inspect_scenario_review(
        run.run_id, artifacts, research, reopened, calendar=bist_calendar()
    )
    assert view["source_run"] == source.to_dict()
    assert view["analytical_state"] == ("INVESTIGATE" if descriptive else "ANALYSIS_UNSAFE")
    assert research.get_run(source.run_id) == source


def test_concurrent_weekday_origination_reuses_one_financial_result(tmp_path: Path) -> None:
    artifacts, memory, snapshot, config = inputs(tmp_path / "artifacts")
    path = tmp_path / "harns.sqlite"
    research = SQLiteResearchStore(path)
    research.migrate()
    research.publish(snapshot)
    lifecycle = SQLiteLifecycleStore(path)
    attempt, request = uuid4(), WeekdayRequest(snapshot.snapshot_id, config, True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(
            pool.map(
                lambda _: start_weekday_analysis(
                    attempt, request, artifacts, research, lifecycle, calendar=bist_calendar()
                ),
                range(4),
            )
        )
    assert all(run == results[0] for run in results)
    assert len(lifecycle.history(results[0].run_id)[1]) == 11
    reopened = SQLiteLifecycleStore(path)
    view = inspect_weekday_analysis(
        results[0].run_id, artifacts, research, reopened, calendar=bist_calendar()
    )
    assert view["source_run"]["snapshot_ids"] == [str(snapshot.snapshot_id)]
    assert view["result"]["measurements"]["summaries"][0]["mean_return"] == "0.0625"
    assert (
        start_weekday_analysis(
            attempt, request, artifacts, research, reopened, calendar=bist_calendar()
        )
        == results[0]
    )


def test_equivalent_concurrent_reviews_reuse_one_lifecycle(tmp_path: Path) -> None:
    artifacts, memory, source, cutoff = make_source(tmp_path / "artifacts", "weekday", False)
    path = tmp_path / "harns.sqlite"
    research = SQLiteResearchStore(path)
    research.migrate()
    for snapshot in memory.records.values():
        research.publish(snapshot)
    for run in memory.runs.values():
        research.save_run(run)
    lifecycle = SQLiteLifecycleStore(path)
    attempt, request = uuid4(), ScenarioRequest("weekday", source.run_id, cutoff, False)
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(
            pool.map(
                lambda _: review_scenario(
                    attempt, request, artifacts, research, lifecycle, calendar=bist_calendar()
                ),
                range(4),
            )
        )
    assert all(run == results[0] for run in results)
    assert results[0].state == "HUMAN_REVIEW_PENDING"
    assert results[0].assessment == "BLOCKED_BY_DATA_QUALITY"
    assert len(lifecycle.history(results[0].run_id)[1]) == 11
