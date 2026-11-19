"""Controlled origination publishes one deterministic study after pinned quality checks."""

from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from harns.application.lifecycle import LifecycleCommand, LifecycleService
from harns.application.weekday_analysis import inspect_weekday_analysis, start_weekday_analysis
from harns.application.weekday_requests import WeekdayRequest
from harns.data.bist_calendar import bist_calendar
from tests.test_scenario_recipes import RecipeMemory
from tests.test_weekday_research import inputs


@pytest.mark.parametrize("descriptive", [False, True])
def test_new_analysis_quality_order_and_idempotent_result(
    tmp_path: Path, descriptive: bool
) -> None:
    store, research, snapshot, config = inputs(tmp_path)
    lifecycle = RecipeMemory()
    request = WeekdayRequest(
        snapshot.snapshot_id, replace(config, per_side_cost_bps=Decimal("12.5")), descriptive
    )
    attempt = uuid4()
    save = research.save_run

    def guarded(record: Any) -> Any:
        current = lifecycle.find_creation(attempt)
        assert current is not None and current.state == "DATA_QUALITY_CHECKED"
        return save(record)

    research.save_run = guarded
    result = start_weekday_analysis(
        attempt, request, store, research, lifecycle, calendar=bist_calendar()
    )
    assert result.state == "HUMAN_REVIEW_PENDING"
    assert result.assessment == ("INCONCLUSIVE" if descriptive else "BLOCKED_BY_DATA_QUALITY")
    assert len(research.runs) == 1
    view = inspect_weekday_analysis(
        result.run_id, store, research, lifecycle, calendar=bist_calendar()
    )
    assert view["result"]["parameters"]["per_side_cost_bps"] == "12.5"
    assert (view["result"]["measurements"] is None) is not descriptive
    assert view["committed_evidence"] == [] and view["point_in_time_eligible"] is False
    before = lifecycle.history(result.run_id)
    assert (
        start_weekday_analysis(
            attempt, request, store, research, lifecycle, calendar=bist_calendar()
        )
        == result
    )
    assert lifecycle.history(result.run_id) == before and len(research.runs) == 1
    with pytest.raises(ValueError, match="conflict"):
        start_weekday_analysis(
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
    store, research, snapshot, config = inputs(tmp_path)
    lifecycle = RecipeMemory()
    request = WeekdayRequest(snapshot.snapshot_id, config, True)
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
        start_weekday_analysis(
            attempt, request, store, research, lifecycle, calendar=bist_calendar()
        )
    original = tuple(research.runs.values())
    assert len(original) == 1
    done = start_weekday_analysis(
        attempt, request, store, research, lifecycle, calendar=bist_calendar()
    )
    assert done.state == "HUMAN_REVIEW_PENDING" and tuple(research.runs.values()) == original


def test_cancellation_before_computation_never_publishes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store, research, snapshot, config = inputs(tmp_path)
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
    run = start_weekday_analysis(
        uuid4(),
        WeekdayRequest(snapshot.snapshot_id, config, True),
        store,
        research,
        lifecycle,
        calendar=bist_calendar(),
    )
    assert run.state == "CANCELLED" and not research.runs
    view = inspect_weekday_analysis(
        run.run_id, store, research, lifecycle, calendar=bist_calendar()
    )
    assert view["result"] is view["analytical_state"] is None


def test_inspection_is_read_only_and_rejects_changed_snapshot(tmp_path: Path) -> None:
    store, research, snapshot, config = inputs(tmp_path)
    lifecycle = RecipeMemory()
    run = start_weekday_analysis(
        uuid4(),
        WeekdayRequest(snapshot.snapshot_id, config, True),
        store,
        research,
        lifecycle,
        calendar=bist_calendar(),
    )
    before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in tmp_path.rglob("*") if p.is_file()}
    inspect_weekday_analysis(run.run_id, store, research, lifecycle, calendar=bist_calendar())
    assert before == {
        p: (p.read_bytes(), p.stat().st_mtime_ns) for p in tmp_path.rglob("*") if p.is_file()
    }
    research.records[snapshot.snapshot_id] = replace(snapshot, symbol="FORGED")
    with pytest.raises(ValueError, match="snapshot"):
        inspect_weekday_analysis(run.run_id, store, research, lifecycle, calendar=bist_calendar())
