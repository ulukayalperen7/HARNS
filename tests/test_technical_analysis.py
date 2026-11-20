"""Controlled origination publishes one deterministic study after pinned quality checks."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from harns.application.lifecycle import LifecycleCommand, LifecycleService
from harns.application.technical_analysis import (
    inspect_technical_analysis,
    start_technical_analysis,
)
from harns.application.technical_requests import TechnicalRequest
from harns.data.bist_calendar import bist_calendar
from harns.storage.sqlite_lifecycle import SQLiteLifecycleStore
from harns.storage.sqlite_research import SQLiteResearchStore
from tests.test_scenario_recipes import RecipeMemory
from tests.test_technical_requests import config as technical_config
from tests.test_weekday_research import inputs


@pytest.mark.parametrize("descriptive", [False, True])
def test_new_analysis_quality_order_and_idempotent_result(
    tmp_path: Path, descriptive: bool
) -> None:
    store, research, snapshot, _ = inputs(tmp_path)
    config = technical_config()
    lifecycle = RecipeMemory()
    request = TechnicalRequest(snapshot.snapshot_id, replace(config, persistence=4), descriptive)
    attempt = uuid4()
    save = research.save_run

    def guarded(record: Any) -> Any:
        current = lifecycle.find_creation(attempt)
        assert current is not None and current.state == "DATA_QUALITY_CHECKED"
        return save(record)

    research.save_run = guarded
    result = start_technical_analysis(
        attempt, request, store, research, lifecycle, calendar=bist_calendar()
    )
    assert result.state == "HUMAN_REVIEW_PENDING"
    assert result.assessment == ("INCONCLUSIVE" if descriptive else "BLOCKED_BY_DATA_QUALITY")
    assert len(research.runs) == 1
    view = inspect_technical_analysis(
        result.run_id, store, research, lifecycle, calendar=bist_calendar()
    )
    assert view["result"]["parameters"]["persistence"] == 4
    assert len(lifecycle.history(result.run_id)[1]) == 11
    if descriptive:
        assert len(view["result"]["measurements"]["summaries"]) == 552
    assert (view["result"]["measurements"] is None) is not descriptive
    assert view["committed_evidence"] == [] and view["point_in_time_eligible"] is False
    before = lifecycle.history(result.run_id)
    assert (
        start_technical_analysis(
            attempt, request, store, research, lifecycle, calendar=bist_calendar()
        )
        == result
    )
    assert lifecycle.history(result.run_id) == before and len(research.runs) == 1
    with pytest.raises(ValueError, match="conflict"):
        start_technical_analysis(
            attempt,
            replace(request, descriptive=not descriptive),
            store,
            research,
            lifecycle,
            calendar=bist_calendar(),
        )


def test_resume_after_financial_commit_before_lifecycle_ack(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store, research, snapshot, _ = inputs(tmp_path)
    config = technical_config()
    lifecycle = RecipeMemory()
    request = TechnicalRequest(snapshot.snapshot_id, config, True)
    append = lifecycle.append
    interrupted = False

    def lose_ack(event: Any) -> Any:
        nonlocal interrupted
        if event.command.target == "ANALYSIS_EXECUTED" and not interrupted:
            interrupted = True
            raise OSError("metadata interrupted")
        return append(event)

    monkeypatch.setattr(lifecycle, "append", lose_ack)
    attempt = uuid4()
    with pytest.raises(OSError):
        start_technical_analysis(
            attempt, request, store, research, lifecycle, calendar=bist_calendar()
        )
    original = tuple(research.runs.values())
    assert len(original) == 1
    done = start_technical_analysis(
        attempt, request, store, research, lifecycle, calendar=bist_calendar()
    )
    assert done.state == "HUMAN_REVIEW_PENDING" and tuple(research.runs.values()) == original


def test_cancellation_before_computation_never_publishes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store, research, snapshot, _ = inputs(tmp_path)
    config = technical_config()
    lifecycle = RecipeMemory()
    append = lifecycle.append
    cancelled = False

    def cancel(event: Any) -> Any:
        nonlocal cancelled
        result = append(event)
        if event.command.target == "DATA_QUALITY_CHECKED" and not cancelled:
            cancelled = True
            current = lifecycle.get(event.after.run_id)
            LifecycleService(store, lifecycle).advance(
                current.run_id,
                LifecycleCommand(
                    uuid4(),
                    current.revision,
                    "CANCELLED",
                    "human",
                    "test-stop",
                    datetime.now(UTC),
                    None,
                ),
            )
        return result

    monkeypatch.setattr(lifecycle, "append", cancel)
    run = start_technical_analysis(
        uuid4(),
        TechnicalRequest(snapshot.snapshot_id, config, True),
        store,
        research,
        lifecycle,
        calendar=bist_calendar(),
    )
    assert run.state == "CANCELLED" and not research.runs
    view = inspect_technical_analysis(
        run.run_id, store, research, lifecycle, calendar=bist_calendar()
    )
    assert view["result"] is view["analytical_state"] is None


def test_inspection_is_read_only_and_rejects_changed_snapshot(tmp_path: Path) -> None:
    store, research, snapshot, _ = inputs(tmp_path)
    config = technical_config()
    lifecycle = RecipeMemory()
    run = start_technical_analysis(
        uuid4(),
        TechnicalRequest(snapshot.snapshot_id, config, True),
        store,
        research,
        lifecycle,
        calendar=bist_calendar(),
    )
    before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in tmp_path.rglob("*") if p.is_file()}
    inspect_technical_analysis(run.run_id, store, research, lifecycle, calendar=bist_calendar())
    assert before == {
        p: (p.read_bytes(), p.stat().st_mtime_ns) for p in tmp_path.rglob("*") if p.is_file()
    }
    research.records[snapshot.snapshot_id] = replace(snapshot, symbol="FORGED")
    with pytest.raises(ValueError, match="snapshot"):
        inspect_technical_analysis(run.run_id, store, research, lifecycle, calendar=bist_calendar())


def test_concurrent_sqlite_origination_and_reopened_retry_preserve_one_result(
    tmp_path: Path,
) -> None:
    artifacts, _, snapshot, _ = inputs(tmp_path / "artifacts")
    path = tmp_path / "harns.sqlite"
    research = SQLiteResearchStore(path)
    research.migrate()
    research.publish(snapshot)
    lifecycle = SQLiteLifecycleStore(path)
    request = TechnicalRequest(snapshot.snapshot_id, technical_config(), True)
    attempt = uuid4()
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(
            pool.map(
                lambda _: start_technical_analysis(
                    attempt, request, artifacts, research, lifecycle, calendar=bist_calendar()
                ),
                range(4),
            )
        )
    assert all(run == results[0] for run in results)
    before = lifecycle.history(results[0].run_id)
    assert len(before[1]) == 11
    reopened_research, reopened_lifecycle = SQLiteResearchStore(path), SQLiteLifecycleStore(path)
    assert (
        start_technical_analysis(
            attempt,
            request,
            artifacts,
            reopened_research,
            reopened_lifecycle,
            calendar=bist_calendar(),
        )
        == results[0]
    )
    assert reopened_lifecycle.history(results[0].run_id) == before
    view = inspect_technical_analysis(
        results[0].run_id,
        artifacts,
        reopened_research,
        reopened_lifecycle,
        calendar=bist_calendar(),
    )
    assert len(view["result"]["measurements"]["summaries"]) == 552
    assert view["source_run"]["snapshot_ids"] == [str(snapshot.snapshot_id)]


def test_volume_quality_block_skips_dependent_catalogue_computation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import json

    store, research, snapshot, _ = inputs(tmp_path)
    details = json.loads(snapshot.details_json)
    details["volume_unit"] = "unknown"
    research.records[snapshot.snapshot_id] = replace(snapshot, details_json=json.dumps(details))

    def forbidden(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("blocked request must not calculate technical events")

    monkeypatch.setattr(
        "harns.application.technical_event_research.analyze_technical_events", forbidden
    )
    lifecycle = RecipeMemory()
    run = start_technical_analysis(
        uuid4(),
        TechnicalRequest(snapshot.snapshot_id, technical_config(), True),
        store,
        research,
        lifecycle,
        calendar=bist_calendar(),
    )
    view = inspect_technical_analysis(
        run.run_id, store, research, lifecycle, calendar=bist_calendar()
    )
    assert run.assessment == "BLOCKED_BY_DATA_QUALITY"
    assert view["result"]["measurements"] is None
    assert "incompatible_volume_semantics" in view["result"]["blocked_reasons"]
    events = lifecycle.history(run.run_id)[1]
    skips = {
        event.command.target: event.command.skip_reason
        for event in events
        if event.command.skip_reason
    }
    assert skips["ANALYSIS_EXECUTED"] == skips["HISTORICAL_EVALUATION_EXECUTED"] == "quality_block"
