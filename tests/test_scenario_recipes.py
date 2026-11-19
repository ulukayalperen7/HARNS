"""Registered recipes retain source gates and cannot fabricate financial authority."""

import importlib.util
from datetime import date
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from harns.data.bist_calendar import bist_calendar
from tests.test_lifecycle import MemoryLifecycle


class RecipeMemory(MemoryLifecycle):
    def find_creation(self, attempt_id: Any) -> Any:
        return next((r for r in self.runs.values() if r.creation_attempt == attempt_id), None)


@pytest.mark.parametrize(
    "kind", ["catch-up", "weekday", "technical-events", "disclosure-reaction", "fx-stock"]
)
@pytest.mark.parametrize("descriptive", [False, True])
def test_registered_recipes_preserve_quality_and_repeat_without_new_financial_records(
    tmp_path: Path,
    kind: str,
    descriptive: bool,
) -> None:
    assert importlib.util.find_spec("harns.application.scenario_recipes") is not None
    from harns.application.scenario_recipes import (
        ScenarioRequest,
        inspect_scenario_review,
        review_scenario,
    )
    from tests.test_scenario_sources import source as make_source

    store, research, source, cutoff = make_source(tmp_path, kind, descriptive)
    lifecycle = RecipeMemory()
    original = store.read(source.report)
    before = (dict(research.records), dict(research.runs))
    attempt = uuid4()
    request = ScenarioRequest(kind, source.run_id, cutoff, descriptive)
    run = review_scenario(attempt, request, store, research, lifecycle, calendar=bist_calendar())
    assert run.state == "HUMAN_REVIEW_PENDING"
    report = inspect_scenario_review(
        run.run_id, store, research, lifecycle, calendar=bist_calendar()
    )
    assert report["run"] == run.to_dict()
    assert report["source_run"] == source.to_dict()
    assert report["committed_evidence"] == [] and report["point_in_time_eligible"] is False
    if descriptive:
        assert run.assessment == "INCONCLUSIVE"
        assert report["analytical_state"] == "INVESTIGATE"
        assert report["transcript"]["status"] == "INCONCLUSIVE"
    else:
        assert run.assessment == "BLOCKED_BY_DATA_QUALITY"
        assert report["analytical_state"] == "ANALYSIS_UNSAFE"
        assert report["transcript"]["status"] == "BLOCKED"
        assert len(report["transcript"]["receipts"]) == 2
    headers, events = dict(lifecycle.runs), dict(lifecycle.events)
    assert (
        review_scenario(attempt, request, store, research, lifecycle, calendar=bist_calendar())
        == run
    )
    assert lifecycle.runs == headers and lifecycle.events == events
    assert store.read(source.report) == original
    assert (research.records, research.runs) == before


def test_request_rejects_unsupported_kind_and_naive_or_mismatched_cutoff_types() -> None:
    from datetime import datetime

    assert importlib.util.find_spec("harns.application.scenario_recipes") is not None
    from harns.application.scenario_recipes import ScenarioRequest

    for kind, cutoff in (
        ("shell", date(2026, 9, 10)),
        ("fx-stock", datetime(2026, 9, 10)),
        ("weekday", datetime(2026, 9, 10)),
    ):
        with pytest.raises(ValueError):
            ScenarioRequest(kind, uuid4(), cutoff, True)


def test_wrong_scope_rejected_before_lifecycle_creation(tmp_path: Path) -> None:
    assert importlib.util.find_spec("harns.application.scenario_recipes") is not None
    from harns.application.scenario_recipes import ScenarioRequest, review_scenario
    from tests.test_scenario_sources import source as make_source

    store, research, source, _ = make_source(tmp_path, "weekday", True)
    lifecycle = RecipeMemory()
    with pytest.raises(ValueError):
        review_scenario(
            uuid4(),
            ScenarioRequest("weekday", source.run_id, date(2026, 9, 10), True),
            store,
            research,
            lifecycle,
            calendar=bist_calendar(),
        )
    assert lifecycle.runs == {} and lifecycle.events == {}


def test_resume_after_metadata_interruption_reuses_existing_stages(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from harns.application.scenario_recipes import ScenarioRequest, review_scenario
    from tests.test_scenario_sources import source as make_source

    store, research, source, cutoff = make_source(tmp_path, "weekday", True)
    lifecycle = RecipeMemory()
    append = lifecycle.append
    interrupted = False

    def interrupt(event: Any) -> Any:
        nonlocal interrupted
        if event.command.target == "DATA_QUALITY_CHECKED" and not interrupted:
            interrupted = True
            raise OSError("simulated lost metadata connection")
        return append(event)

    monkeypatch.setattr(lifecycle, "append", interrupt)
    attempt = uuid4()
    request = ScenarioRequest("weekday", source.run_id, cutoff, True)
    with pytest.raises(OSError):
        review_scenario(attempt, request, store, research, lifecycle, calendar=bist_calendar())
    assert next(iter(lifecycle.runs.values())).state == "DATA_ACQUIRED"
    prefix = dict(lifecycle.events)
    completed = review_scenario(
        attempt, request, store, research, lifecycle, calendar=bist_calendar()
    )
    assert completed.state == "HUMAN_REVIEW_PENDING" and len(lifecycle.runs) == 1
    assert all(lifecycle.events[key] == value for key, value in prefix.items())
    assert len(lifecycle.events) == 11


def test_forged_source_becomes_failed_not_a_financial_quality_assessment(tmp_path: Path) -> None:
    import json
    from dataclasses import replace

    from harns.application.scenario_recipes import (
        ScenarioRequest,
        inspect_scenario_review,
        review_scenario,
    )
    from harns.application.snapshots import canonical_json
    from tests.test_scenario_sources import source as make_source

    store, research, source, cutoff = make_source(tmp_path, "weekday", True)
    document = json.loads(store.read(source.report))
    document["warnings"].append("FORGED_PRIVATE_TEXT")
    forged = replace(source, report=store.put(canonical_json(document)))
    research.runs[source.run_id] = forged
    lifecycle = RecipeMemory()
    request = ScenarioRequest("weekday", source.run_id, cutoff, True)
    attempt = uuid4()
    run = review_scenario(attempt, request, store, research, lifecycle, calendar=bist_calendar())
    assert run.state == "FAILED" and run.assessment is None
    report = inspect_scenario_review(
        run.run_id, store, research, lifecycle, calendar=bist_calendar()
    )
    assert report["transcript"]["status"] == "FAILED"
    assert len(report["transcript"]["receipts"]) == 1
    assert report["analytical_state"] is None
    assert "FORGED_PRIVATE_TEXT" not in str(report)
    assert (
        review_scenario(attempt, request, store, research, lifecycle, calendar=bist_calendar())
        == run
    )


def test_creation_race_and_changed_request_preserve_the_winning_run(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from dataclasses import replace
    from datetime import timedelta

    from harns.application.scenario_recipes import ScenarioRequest, review_scenario
    from tests.test_scenario_sources import source as make_source

    store, research, source, cutoff = make_source(tmp_path, "weekday", True)
    lifecycle = RecipeMemory()
    create = lifecycle.create
    racing = True

    def create_winner(run: Any) -> Any:
        nonlocal racing
        if racing:
            racing = False
            create(
                replace(run, run_id=uuid4(), created_at=run.created_at + timedelta(microseconds=1))
            )
        return create(run)

    monkeypatch.setattr(lifecycle, "create", create_winner)
    attempt = uuid4()
    run = review_scenario(
        attempt,
        ScenarioRequest("weekday", source.run_id, cutoff, True),
        store,
        research,
        lifecycle,
        calendar=bist_calendar(),
    )
    _, other, second, second_cutoff = make_source(tmp_path, "weekday", True)
    research.records.update(other.records)
    research.runs.update(other.runs)
    with pytest.raises(ValueError, match="attempt"):
        review_scenario(
            attempt,
            ScenarioRequest("weekday", second.run_id, second_cutoff, True),
            store,
            research,
            lifecycle,
            calendar=bist_calendar(),
        )
    assert len(lifecycle.runs) == 1 and lifecycle.get(run.run_id) == run


def test_equivalent_stage_race_keeps_winning_timestamp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from dataclasses import replace
    from datetime import timedelta

    from harns.application.scenario_recipes import ScenarioRequest, review_scenario
    from tests.test_scenario_sources import source as make_source

    store, research, source, cutoff = make_source(tmp_path, "weekday", True)
    lifecycle = RecipeMemory()
    append = lifecycle.append
    winning: list[Any] = []

    def competing(event: Any) -> Any:
        if event.command.target == "QUESTION_VALIDATED" and not winning:
            command = replace(event.command, at=event.command.at + timedelta(microseconds=1))
            from harns.application.lifecycle import LifecycleEvent, next_run

            winner = LifecycleEvent(command, event.before, next_run(event.before, command))
            winning.append(append(winner))
        return append(event)

    monkeypatch.setattr(lifecycle, "append", competing)
    run = review_scenario(
        uuid4(),
        ScenarioRequest("weekday", source.run_id, cutoff, True),
        store,
        research,
        lifecycle,
        calendar=bist_calendar(),
    )
    assert run.state == "HUMAN_REVIEW_PENDING" and len(lifecycle.events) == 11
    assert lifecycle.events[winning[0].command.attempt_id] == winning[0]


def test_generic_lifecycle_cannot_relabel_a_blocked_recipe_as_available(tmp_path: Path) -> None:
    from dataclasses import replace

    from harns.application.lifecycle import LifecycleEvent, next_run
    from harns.application.scenario_recipes import (
        ScenarioRequest,
        inspect_scenario_review,
        review_scenario,
    )
    from tests.test_scenario_sources import source as make_source

    store, research, source, cutoff = make_source(tmp_path, "weekday", False)
    lifecycle = RecipeMemory()
    run = review_scenario(
        uuid4(),
        ScenarioRequest("weekday", source.run_id, cutoff, False),
        store,
        research,
        lifecycle,
        calendar=bist_calendar(),
    )
    events = sorted(lifecycle.events.values(), key=lambda e: e.after.revision)
    previous = replace(events[0].before, assessment=None)
    for event in events:
        command = replace(event.command, assessment=None)
        if command.target == "DATA_QUALITY_CHECKED":
            command = replace(command, assessment=None)
        elif command.target == "RISK_REVIEWED":
            command = replace(command, assessment="INCONCLUSIVE")
        if command.target in {"ANALYSIS_EXECUTED", "HISTORICAL_EVALUATION_EXECUTED"}:
            command = replace(command, skip_reason=None)
        elif command.skip_reason == "quality_block":
            command = replace(command, skip_reason="policy_omits_stage")
        after = next_run(previous, command)
        lifecycle.events[command.attempt_id] = LifecycleEvent(command, previous, after)
        previous = after
    lifecycle.runs[run.run_id] = previous
    with pytest.raises(ValueError, match="recipe"):
        inspect_scenario_review(run.run_id, store, research, lifecycle, calendar=bist_calendar())


def test_losing_source_failure_cannot_downgrade_a_concurrently_completed_review(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import harns.application.scenario_recipes as recipes
    from harns.application.scenario_sources import reproduce_scenario_source
    from tests.test_scenario_sources import source as make_source

    store, research, source, cutoff = make_source(tmp_path, "weekday", True)
    lifecycle = RecipeMemory()
    attempt = uuid4()
    request = recipes.ScenarioRequest("weekday", source.run_id, cutoff, True)
    reproduce = reproduce_scenario_source
    losing = True

    def interleave(*args: Any, **kwargs: Any) -> Any:
        nonlocal losing
        if losing:
            losing = False
            winner = recipes.review_scenario(
                attempt, request, store, research, lifecycle, calendar=bist_calendar()
            )
            assert winner.state == "HUMAN_REVIEW_PENDING"
            raise OSError("transient read failed after winner completed")
        return reproduce(*args, **kwargs)

    monkeypatch.setattr(recipes, "reproduce_scenario_source", interleave)
    result = recipes.review_scenario(
        attempt, request, store, research, lifecycle, calendar=bist_calendar()
    )
    assert result.state == "HUMAN_REVIEW_PENDING" and len(lifecycle.events) == 11


def test_cancellation_stops_dependent_tools_and_preserves_committed_prefix(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from datetime import UTC, datetime

    import harns.application.scenario_recipes as recipes
    from harns.application.lifecycle import LifecycleCommand, LifecycleService
    from tests.test_scenario_sources import source as make_source

    store, research, source, cutoff = make_source(tmp_path, "weekday", True)
    lifecycle = RecipeMemory()
    append = lifecycle.append
    cancelled = False

    def cancel_on_admission(event: Any) -> Any:
        nonlocal cancelled
        if event.command.target == "DATA_ACQUIRED" and not cancelled:
            cancelled = True
            current = lifecycle.get(event.before.run_id)
            cancel = LifecycleCommand(
                uuid4(),
                current.revision,
                "CANCELLED",
                "human",
                "test-cancellation",
                datetime.now(UTC),
                store.put(b"requested cancellation"),
            )
            LifecycleService(store, lifecycle).advance(current.run_id, cancel)
        return append(event)

    monkeypatch.setattr(lifecycle, "append", cancel_on_admission)
    attempt = uuid4()
    request = recipes.ScenarioRequest("weekday", source.run_id, cutoff, True)
    run = recipes.review_scenario(
        attempt, request, store, research, lifecycle, calendar=bist_calendar()
    )
    assert run.state == "CANCELLED" and run.assessment is None
    assert len(lifecycle.events) == 3
    report = recipes.inspect_scenario_review(
        run.run_id, store, research, lifecycle, calendar=bist_calendar()
    )
    assert report["transcript"] is report["analytical_state"] is None
    assert (
        recipes.review_scenario(
            attempt, request, store, research, lifecycle, calendar=bist_calendar()
        )
        == run
    )


def test_inspection_reproduces_without_mutating_artifacts(tmp_path: Path) -> None:
    from harns.application.scenario_recipes import (
        ScenarioRequest,
        inspect_scenario_review,
        review_scenario,
    )
    from tests.test_scenario_sources import source as make_source

    store, research, source, cutoff = make_source(tmp_path, "weekday", True)
    lifecycle = RecipeMemory()
    run = review_scenario(
        uuid4(),
        ScenarioRequest("weekday", source.run_id, cutoff, True),
        store,
        research,
        lifecycle,
        calendar=bist_calendar(),
    )
    before = {
        p.relative_to(tmp_path): (p.read_bytes(), p.stat().st_mtime_ns)
        for p in tmp_path.rglob("*")
        if p.is_file()
    }
    inspect_scenario_review(run.run_id, store, research, lifecycle, calendar=bist_calendar())
    after = {
        p.relative_to(tmp_path): (p.read_bytes(), p.stat().st_mtime_ns)
        for p in tmp_path.rglob("*")
        if p.is_file()
    }
    assert before == after


def test_losing_reproduction_failure_preserves_a_verified_active_prefix(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import harns.application.scenario_recipes as recipes
    from harns.application.scenario_sources import reproduce_scenario_source
    from tests.test_scenario_sources import source as make_source

    store, research, source, cutoff = make_source(tmp_path, "weekday", True)
    lifecycle = RecipeMemory()
    request = recipes.ScenarioRequest("weekday", source.run_id, cutoff, True)
    attempt = uuid4()
    append = lifecycle.append
    interrupted = False

    def interrupt_quality(event: Any) -> Any:
        nonlocal interrupted
        if event.command.target == "DATA_QUALITY_CHECKED" and not interrupted:
            interrupted = True
            raise OSError("metadata connection interrupted")
        return append(event)

    competing = True

    def reproduce(*args: Any, **kwargs: Any) -> Any:
        nonlocal competing
        if competing:
            competing = False
            with pytest.raises(OSError):
                recipes.review_scenario(
                    attempt, request, store, research, lifecycle, calendar=bist_calendar()
                )
            raise OSError("loser cannot reread source")
        return reproduce_scenario_source(*args, **kwargs)

    monkeypatch.setattr(lifecycle, "append", interrupt_quality)
    monkeypatch.setattr(recipes, "reproduce_scenario_source", reproduce)
    run = recipes.review_scenario(
        attempt, request, store, research, lifecycle, calendar=bist_calendar()
    )
    assert run.state == "DATA_ACQUIRED" and len(lifecycle.events) == 3
    complete = recipes.review_scenario(
        attempt, request, store, research, lifecycle, calendar=bist_calendar()
    )
    assert complete.state == "HUMAN_REVIEW_PENDING"


def test_external_technical_termination_wins_without_recipe_transcript(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from datetime import UTC, datetime

    from harns.application.lifecycle import LifecycleCommand, LifecycleService
    from harns.application.scenario_recipes import (
        ScenarioRequest,
        inspect_scenario_review,
        review_scenario,
    )
    from tests.test_scenario_sources import source as make_source

    store, research, source, cutoff = make_source(tmp_path, "weekday", True)
    lifecycle = RecipeMemory()
    append = lifecycle.append
    terminated = False

    def terminate(event: Any) -> Any:
        nonlocal terminated
        if not terminated:
            terminated = True
            current = lifecycle.get(event.before.run_id)
            command = LifecycleCommand(
                uuid4(),
                current.revision,
                "FAILED",
                "human",
                "operator-stop",
                datetime.now(UTC),
                store.put(b"operator diagnostic"),
            )
            LifecycleService(store, lifecycle).advance(current.run_id, command)
        return append(event)

    monkeypatch.setattr(lifecycle, "append", terminate)
    run = review_scenario(
        uuid4(),
        ScenarioRequest("weekday", source.run_id, cutoff, True),
        store,
        research,
        lifecycle,
        calendar=bist_calendar(),
    )
    assert run.state == "FAILED"
    view = inspect_scenario_review(run.run_id, store, research, lifecycle, calendar=bist_calendar())
    assert view["transcript"] is None and view["analytical_state"] is None


def test_failure_receipts_cannot_be_borrowed_from_another_recipe(tmp_path: Path) -> None:
    import json
    from dataclasses import replace

    from harns.application.lifecycle import LifecycleEvent
    from harns.application.scenario_recipes import (
        ScenarioRequest,
        inspect_scenario_review,
        review_scenario,
    )
    from harns.application.snapshots import canonical_json
    from tests.test_scenario_sources import source as make_source

    lifecycle = RecipeMemory()
    failed = []
    for _ in range(2):
        store, research, source, cutoff = make_source(tmp_path, "weekday", True)
        report = json.loads(store.read(source.report))
        report["warnings"].append("forged")
        research.runs[source.run_id] = replace(source, report=store.put(canonical_json(report)))
        run = review_scenario(
            uuid4(),
            ScenarioRequest("weekday", source.run_id, cutoff, True),
            store,
            research,
            lifecycle,
            calendar=bist_calendar(),
        )
        failed.append(
            (
                run,
                max(
                    (e for e in lifecycle.events.values() if e.before.run_id == run.run_id),
                    key=lambda e: e.after.revision,
                ),
            )
        )
    first, event = failed[0]
    foreign = failed[1][1].command.artifact
    assert foreign is not None
    command = replace(event.command, artifact=foreign)
    lifecycle.events[command.attempt_id] = LifecycleEvent(command, event.before, event.after)
    with pytest.raises(ValueError, match="recipe"):
        inspect_scenario_review(first.run_id, store, research, lifecycle, calendar=bist_calendar())
