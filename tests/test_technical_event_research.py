"""Stored catalogue measurements preserve strict data blocks and immutable attempts."""

import json
from dataclasses import replace
from datetime import date
from pathlib import Path
from uuid import uuid4

import pytest

from harns.analytics.technical_events import TechnicalEventConfig
from harns.application.research import replay_run
from harns.application.technical_event_research import run_technical_events
from harns.data.bist_calendar import bist_calendar
from tests.test_weekday_research import inputs


def config() -> TechnicalEventConfig:
    return TechnicalEventConfig(date(2026, 1, 5), date(2026, 1, 15), date(2026, 1, 23))


def test_stored_catalogue_strict_blocks_and_descriptive_retry_replays(tmp_path: Path) -> None:
    store, repository, snapshot, _ = inputs(tmp_path)
    strict = run_technical_events(
        uuid4(), snapshot.snapshot_id, config(), store, repository, calendar=bist_calendar()
    )
    assert replay_run(strict.run_id, store, repository)["measurements"] is None
    attempt = uuid4()
    run = run_technical_events(
        attempt,
        snapshot.snapshot_id,
        config(),
        store,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    report = json.loads(store.read(run.report))
    assert replay_run(run.run_id, store, repository) == report
    assert report["analytical_state"] == "INVESTIGATE"
    assert report["parameters"]["split"] == "2026-01-15"
    assert len(report["measurements"]["summaries"]) == 528
    assert report["point_in_time_eligible"] is False
    assert "HINDSIGHT" not in store.read(run.report).decode()
    assert (
        run_technical_events(
            attempt,
            snapshot.snapshot_id,
            config(),
            store,
            repository,
            calendar=bist_calendar(),
            descriptive=True,
        )
        == run
    )
    with pytest.raises(ValueError, match="conflict"):
        run_technical_events(
            attempt,
            snapshot.snapshot_id,
            replace(config(), persistence=4),
            store,
            repository,
            calendar=bist_calendar(),
            descriptive=True,
        )


def test_catalogue_does_not_measure_rejected_snapshot(tmp_path: Path) -> None:
    store, repository, snapshot, _ = inputs(tmp_path)
    repository.records[snapshot.snapshot_id] = replace(snapshot, prices=None, row_count=0)
    run = run_technical_events(
        uuid4(),
        snapshot.snapshot_id,
        config(),
        store,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    report = json.loads(store.read(run.report))
    assert replay_run(run.run_id, store, repository) == report
    assert report["measurements"] is None and report["analytical_state"] == "ANALYSIS_UNSAFE"
    assert "rejected_price_snapshot" in report["blocked_reasons"]
