"""The controlled catch-up recipe pins each source and retains conditional results."""

import json
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from harns.analytics.catchup import CatchUpConfig
from harns.application.acquisition import acquire
from harns.application.catchup_analysis import inspect_catchup_analysis, start_catchup_analysis
from harns.application.catchup_requests import CatchUpRequest
from harns.application.lifecycle import (
    HarnessRun,
    LifecycleCommand,
    LifecycleEvent,
    LifecycleService,
)
from harns.application.research import CompletedRun, run_catchup
from harns.application.snapshots import publish_acquisition
from harns.data.bist_calendar import bist_calendar
from harns.data.providers import Capture
from harns.domain.prices import PriceRequest
from harns.storage.artifacts import ArtifactError, LocalArtifacts
from harns.storage.prices import decode_prices, encode_prices
from harns.storage.sqlite_lifecycle import SQLiteLifecycleStore
from harns.storage.sqlite_research import SQLiteResearchStore
from tests.test_acquisition import Simulator, setup
from tests.test_research import MemoryResearch
from tests.test_scenario_recipes import RecipeMemory


def inputs(
    tmp_path: Path,
) -> tuple[LocalArtifacts, MemoryResearch, CatchUpRequest, tuple[date, ...]]:
    artifacts, research = LocalArtifacts(tmp_path), MemoryResearch()
    calendar = bist_calendar()
    start, end = date(2026, 1, 2), date(2026, 4, 1)
    sessions = calendar.sessions(start, end)

    class Prices(Simulator):
        def __init__(self, payload: bytes) -> None:
            super().__init__()
            self.payload = payload

        def fetch(self, alias: str, request: PriceRequest, timeout: float) -> Capture:
            return replace(super().fetch(alias, request, timeout), payload=self.payload)

    identities = []
    for symbol, signal_close, horizon_close in (
        ("BIMAS", 130, 130),
        ("MGROS", 120, 120),
        ("MAVI", 100, 110),
    ):
        rows = []
        for index, day in enumerate(sessions):
            close = 100 if index < 20 else signal_close if index < 25 else horizon_close
            rows.append(
                dict(
                    label=f"{day}T00:00:00+03:00",
                    Open=close,
                    High=close,
                    Low=close,
                    Close=close,
                    Volume=100,
                )
            )
        registry, price_request = setup()
        source = acquire(
            registry,
            replace(price_request, start=start, end=end),
            (Prices(json.dumps(rows).encode()),),
            calendar=calendar,
        )
        assert source.capture is not None, source.attempts
        snapshot = publish_acquisition(
            uuid4(),
            replace(source, capture=replace(source.capture, symbol=symbol)),
            artifacts,
            research,
        )
        assert snapshot.prices is not None
        identities.append(snapshot.snapshot_id)
    request = CatchUpRequest(
        tuple(identities), CatchUpConfig(start, sessions[-1], reference="selected_group"), True
    )
    return artifacts, research, request, sessions


@pytest.mark.parametrize("split", [False, True])
@pytest.mark.parametrize("reference", ["other_peers", "selected_group"])
def test_origination_reproduces_report_and_pins_ordered_group(
    tmp_path: Path, split: bool, reference: str
) -> None:
    artifacts, research, request, sessions = inputs(tmp_path)
    request = replace(
        request,
        config=replace(request.config, reference=reference),
        split=sessions[28] if split else None,
    )
    calendar, lifecycle, attempt = bist_calendar(), RecipeMemory(), uuid4()
    run = start_catchup_analysis(
        attempt, request, artifacts, research, lifecycle, calendar=calendar
    )
    assert run.state == "HUMAN_REVIEW_PENDING" and run.assessment == "INCONCLUSIVE"
    before = (dict(research.runs), dict(lifecycle.events), set(tmp_path.iterdir()))

    result = inspect_catchup_analysis(
        run.run_id, artifacts, research, lifecycle, calendar=replace(calendar, calendar_id="other")
    )
    assert result["request"] == request.to_dict()
    assert result["source_run"]["snapshot_ids"] == list(map(str, request.snapshot_ids))
    assert result["verification_scope"] == "reproduced_catchup_and_lifecycle"
    assert result["adjudication"] == {
        "status": "INCONCLUSIVE",
        "classification": None,
        "candidate": None,
        "missing_evidence": ["comparable_fundamental_evidence", "comparable_macro_evidence"],
    }
    assert result["point_in_time_eligible"] is False and result["committed_evidence"] == []
    assert (
        start_catchup_analysis(attempt, request, artifacts, research, lifecycle, calendar=calendar)
        == run
    )
    assert (research.runs, lifecycle.events, set(tmp_path.iterdir())) == before
    source = CompletedRun.from_dict(result["source_run"])
    original = run_catchup(
        uuid4(),
        request.snapshot_ids,
        request.config,
        artifacts,
        research,
        calendar=calendar,
        descriptive=True,
        split=request.split,
    )
    assert source.report == original.report

    report = result["result"]
    assert report["parameters"] == request.report_parameters()
    assert report["calendar"]["digest"] == calendar.digest
    measurement = report["measurements"]
    if split:
        assert report["workflow_version"] == "6"
        assert [period["period"] for period in measurement["periods"]] == [
            "in_sample",
            "out_of_sample",
        ]
        measurement = measurement["periods"][0]["result"]
    else:
        assert report["workflow_version"] == "5"
    event = next(event for event in measurement["events"] if event["symbol"] == "MAVI")
    assert event["initial_gap"] == ("-0.2" if reference == "selected_group" else "-0.25")
    assert [outcome["horizon"] for outcome in event["outcomes"]] == [5, 10, 20]
    assert event["outcomes"][0]["relative_return"] == "0.1"
    assert event["outcomes"][0]["gap_closed"] is False
    sample = next(row for row in measurement["summaries"] if row["symbol"] == "MAVI")
    assert sample["positive"] >= 1 and sample["closed_gaps"] == 0
    if split:
        assert event["outcomes"][1]["reason"] == "incomplete_horizon"


def test_strict_and_capture_only_inputs_retain_quality_block(tmp_path: Path) -> None:
    artifacts, research, request, _ = inputs(tmp_path)
    lifecycle, calendar = RecipeMemory(), bist_calendar()
    strict = start_catchup_analysis(
        uuid4(),
        replace(request, descriptive=False),
        artifacts,
        research,
        lifecycle,
        calendar=calendar,
    )
    assert strict.assessment == "BLOCKED_BY_DATA_QUALITY"
    inspected = inspect_catchup_analysis(
        strict.run_id, artifacts, research, lifecycle, calendar=calendar
    )
    assert inspected["adjudication"]["status"] == "BLOCKED_BY_DATA_QUALITY"
    assert inspected["result"]["blocked_reasons"] == ["point_in_time_eligibility_unverified"]
    assert inspected["result"]["measurements"] is None
    assert inspected["analytical_state"] == "ANALYSIS_UNSAFE"

    snapshot = research.get_snapshot(request.snapshot_ids[-1])
    research.records[snapshot.snapshot_id] = replace(snapshot, prices=None, row_count=0)
    blocked = start_catchup_analysis(
        uuid4(), request, artifacts, research, lifecycle, calendar=calendar
    )
    inspected = inspect_catchup_analysis(
        blocked.run_id, artifacts, research, lifecycle, calendar=calendar
    )
    assert inspected["result"]["blocked_reasons"] == ["rejected_price_snapshot"]
    assert inspected["result"]["measurements"] is None


def test_request_rejects_unbounded_or_noncanonical_payload_fields(tmp_path: Path) -> None:
    _, _, request, _ = inputs(tmp_path)
    document = request.to_dict()
    assert CatchUpRequest.from_dict(document) == request
    params = document["parameters"]
    invalid: tuple[dict[str, Any], ...] = (
        {"snapshot_ids": [str(item) for item in (uuid4() for _ in range(9))]},
        {"snapshot_ids": [document["snapshot_ids"][0]] * 2},
        {"descriptive": 1},
        {"parameters": {**params, "start": "20260102"}},
        {"parameters": {**params, "reference": "implied"}},
        {"parameters": {**params, "split": params["start"]}},
        {"parameters": {**params, "lookback": 20}},
        {"parameters": {key: value for key, value in params.items() if key != "split"}},
        *(
            {"parameters": {**params, "lag_threshold": value}}
            for value in ("0", "1.01", "NaN", 0.1, "5e-2")
        ),
    )
    for changed in invalid:
        with pytest.raises(ValueError):
            CatchUpRequest.from_dict({**document, **changed})


@pytest.mark.parametrize("field", ["instrument_id", "symbol", "bounds", "capture"])
def test_invalid_source_fails_before_creation(tmp_path: Path, field: str) -> None:
    artifacts, research, request, sessions = inputs(tmp_path)
    earlier, snapshot = (research.get_snapshot(i) for i in request.snapshot_ids[1:])
    if field == "capture":
        (tmp_path / snapshot.capture.key).unlink()
    elif field == "bounds":
        details = json.loads(snapshot.details_json)
        details["end_exclusive"] = sessions[-1].isoformat()
        research.records[snapshot.snapshot_id] = replace(snapshot, details_json=json.dumps(details))
    else:
        research.records[snapshot.snapshot_id] = replace(
            snapshot, **{field: getattr(earlier, field)}
        )
    lifecycle = RecipeMemory()
    with pytest.raises((ArtifactError, ValueError)):
        start_catchup_analysis(
            uuid4(), request, artifacts, research, lifecycle, calendar=bist_calendar()
        )
    assert lifecycle.runs == lifecycle.events == research.runs == {}


@pytest.mark.parametrize(
    "field,value",
    [
        ("dataset_type", "index_history"),
        ("interval", "1h"),
        ("basis", "total-return"),
        ("price_unit", "index-points"),
        ("quote_asset", "USD"),
    ],
)
def test_admission_rejects_noncanonical_semantics_even_when_all_peers_agree(
    tmp_path: Path, field: str, value: str
) -> None:
    artifacts, research, request, _ = inputs(tmp_path)
    for identity in request.snapshot_ids:
        snapshot = research.get_snapshot(identity)
        details = {**json.loads(snapshot.details_json), field: value}
        research.records[identity] = replace(snapshot, details_json=json.dumps(details))
    lifecycle = RecipeMemory()
    for descriptive in (True, False):
        with pytest.raises(ValueError, match="canonical daily equity price semantics"):
            start_catchup_analysis(
                uuid4(),
                replace(request, descriptive=descriptive),
                artifacts,
                research,
                lifecycle,
                calendar=bist_calendar(),
            )
    assert lifecycle.runs == lifecycle.events == research.runs == {}


@pytest.mark.parametrize(
    "field,value",
    [
        ("currency", "USD"),
        ("basis", "total-return"),
        ("timezone", "UTC"),
        ("price_unit", "index-points"),
    ],
)
def test_admission_rejects_bars_that_disagree_with_the_pinned_manifest(
    tmp_path: Path, field: str, value: str
) -> None:
    artifacts, research, request, _ = inputs(tmp_path)
    identity = request.snapshot_ids[-1]
    snapshot = research.get_snapshot(identity)
    assert snapshot.prices is not None
    bars = decode_prices(artifacts.read(snapshot.prices))
    changes: dict[str, Any] = {field: value}
    changed = encode_prices((replace(bars[0], **changes), *bars[1:]))
    research.records[identity] = replace(snapshot, prices=artifacts.put(changed))
    lifecycle = RecipeMemory()
    with pytest.raises(ValueError, match="differ from their snapshot semantics"):
        start_catchup_analysis(
            uuid4(), request, artifacts, research, lifecycle, calendar=bist_calendar()
        )
    assert lifecycle.runs == lifecycle.events == research.runs == {}


@pytest.mark.parametrize("damaged", ["calendar", "report", "manifest"])
def test_inspection_rejects_corrupt_pinned_inputs_and_result(tmp_path: Path, damaged: str) -> None:
    artifacts, research, request, _ = inputs(tmp_path)
    lifecycle, calendar = RecipeMemory(), bist_calendar()
    run = start_catchup_analysis(
        uuid4(), request, artifacts, research, lifecycle, calendar=calendar
    )
    if damaged == "manifest":
        snapshot = research.get_snapshot(request.snapshot_ids[0])
        research.records[snapshot.snapshot_id] = replace(snapshot, symbol="OTHER")
    else:
        key = (
            json.loads(artifacts.read(run.configuration))["calendar"]["artifact"]["key"]
            if damaged == "calendar"
            else next(iter(research.runs.values())).report.key
        )
        (tmp_path / key).write_bytes(b"{}")
    with pytest.raises((ArtifactError, ValueError)):
        inspect_catchup_analysis(run.run_id, artifacts, research, lifecycle, calendar=calendar)


@pytest.mark.parametrize("cancel", [False, True])
def test_retry_after_financial_commit_reuses_result(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cancel: bool
) -> None:
    artifacts, research, request, _ = inputs(tmp_path)
    lifecycle, calendar, attempt = RecipeMemory(), bist_calendar(), uuid4()
    append: Callable[[LifecycleEvent], LifecycleEvent] = lifecycle.append

    def lose_ack(event: LifecycleEvent) -> LifecycleEvent:
        if event.command.target == "ANALYSIS_EXECUTED":
            raise OSError("lost acknowledgement")
        return append(event)

    monkeypatch.setattr(lifecycle, "append", lose_ack)
    with pytest.raises(OSError, match="acknowledgement"):
        start_catchup_analysis(attempt, request, artifacts, research, lifecycle, calendar=calendar)
    run = lifecycle.find_creation(attempt)
    assert run.state == "DATA_QUALITY_CHECKED" and len(research.runs) == 1
    retained = dict(research.runs)
    monkeypatch.setattr(lifecycle, "append", append)
    if cancel:
        LifecycleService(artifacts, lifecycle).advance(
            run.run_id,
            LifecycleCommand(
                uuid4(),
                run.revision,
                "CANCELLED",
                "human",
                "stop",
                datetime.now(UTC),
                None,
            ),
        )
    resumed = start_catchup_analysis(
        attempt, request, artifacts, research, lifecycle, calendar=calendar
    )
    assert resumed.run_id == run.run_id
    assert resumed.state == ("CANCELLED" if cancel else "HUMAN_REVIEW_PENDING")
    assert research.runs == retained


def test_cancellation_before_publication_has_no_result(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    artifacts, research, request, _ = inputs(tmp_path)
    lifecycle, calendar = RecipeMemory(), bist_calendar()
    append: Callable[[LifecycleEvent], LifecycleEvent] = lifecycle.append

    def stop_after_quality(event: LifecycleEvent) -> LifecycleEvent:
        recorded = append(event)
        if event.command.target == "DATA_QUALITY_CHECKED":
            LifecycleService(artifacts, lifecycle).advance(
                event.after.run_id,
                LifecycleCommand(
                    uuid4(),
                    event.after.revision,
                    "CANCELLED",
                    "human",
                    "stop",
                    datetime.now(UTC),
                    None,
                ),
            )
        return recorded

    monkeypatch.setattr(lifecycle, "append", stop_after_quality)
    run = start_catchup_analysis(
        uuid4(), request, artifacts, research, lifecycle, calendar=calendar
    )
    assert run.state == "CANCELLED" and research.runs == {}
    result = inspect_catchup_analysis(run.run_id, artifacts, research, lifecycle, calendar=calendar)
    assert result["source_run"] is result["result"] is result["adjudication"] is None


def test_concurrent_sqlite_run_publishes_one_result(tmp_path: Path) -> None:
    artifacts, fixture, request, _ = inputs(tmp_path / "artifacts")
    database = tmp_path / "harns.sqlite"
    research = SQLiteResearchStore(database)
    research.migrate()
    for snapshot in fixture.records.values():
        research.publish(snapshot)
    lifecycle, calendar, attempt = SQLiteLifecycleStore(database), bist_calendar(), uuid4()

    def start(_: int) -> HarnessRun:
        return start_catchup_analysis(
            attempt, request, artifacts, research, lifecycle, calendar=calendar
        )

    with ThreadPoolExecutor(max_workers=3) as pool:
        runs = list(pool.map(start, range(3)))
    assert runs[0].state == "HUMAN_REVIEW_PENDING" and all(run == runs[0] for run in runs)
    assert len(lifecycle.history(runs[0].run_id)[1]) == 11
    inspected = inspect_catchup_analysis(
        runs[0].run_id, artifacts, research, lifecycle, calendar=calendar
    )
    assert inspected["source_run"]["snapshot_ids"] == list(map(str, request.snapshot_ids))
