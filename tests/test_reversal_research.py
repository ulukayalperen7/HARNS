"""Technical workflow quality gates and immutable report integration."""

import json
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest

from harns.analytics.indicators import IndicatorConfig
from harns.analytics.reversal import ReversalConfig
from harns.application.research import replay_run
from harns.application.reversal_research import run_reversal
from harns.data.bist_calendar import bist_calendar
from harns.storage.artifacts import ArtifactError
from harns.storage.prices import decode_prices, encode_prices
from tests.test_weekday_research import inputs


def config() -> ReversalConfig:
    return ReversalConfig(
        date(2026, 1, 5),
        date(2026, 1, 23),
        indicators=IndicatorConfig(
            bb_period=2, bb_multiplier=Decimal(1), rsi_period=2, atr_period=2
        ),
        horizons=(1, 3),
    )


def test_strict_gate_and_pinned_descriptive_retry_replay(tmp_path: Path) -> None:
    artifacts, repository, snapshot, _ = inputs(tmp_path)
    strict = run_reversal(
        uuid4(), snapshot.snapshot_id, config(), artifacts, repository, calendar=bist_calendar()
    )
    assert replay_run(strict.run_id, artifacts, repository)["measurements"] is None
    attempt = uuid4()
    run = run_reversal(
        attempt,
        snapshot.snapshot_id,
        config(),
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    assert (
        run_reversal(
            attempt,
            snapshot.snapshot_id,
            config(),
            artifacts,
            repository,
            calendar=bist_calendar(),
            descriptive=True,
        )
        == run
    )
    report = json.loads(artifacts.read(run.report))
    assert replay_run(run.run_id, artifacts, repository) == report
    assert report["analytical_state"] == "INVESTIGATE"
    assert report["measurements"]["events"]
    assert report["parameters"]["indicators"]["bb_period"] == 2
    assert report["calendar"]["digest"] == bist_calendar().digest
    assert "987654" not in artifacts.read(run.report).decode()
    assert "HINDSIGHT" not in artifacts.read(run.report).decode()
    with pytest.raises(ValueError, match="conflict"):
        run_reversal(
            attempt,
            snapshot.snapshot_id,
            replace(config(), high_volume_ratio=Decimal(2)),
            artifacts,
            repository,
            calendar=bist_calendar(),
            descriptive=True,
        )


@pytest.mark.parametrize(
    "field,value",
    [
        ("volume_unit", "provider-index-activity"),
        ("currency", "USD"),
        ("interval", "1h"),
        ("venue", "XOTHER"),
        ("basis", "unverified"),
    ],
)
def test_incompatible_source_semantics_block_technical_measurement(
    tmp_path: Path, field: str, value: str
) -> None:
    artifacts, repository, snapshot, _ = inputs(tmp_path)
    details = json.loads(snapshot.details_json)
    details[field] = value
    repository.records[snapshot.snapshot_id] = replace(snapshot, details_json=json.dumps(details))
    run = run_reversal(
        uuid4(),
        snapshot.snapshot_id,
        config(),
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    assert replay_run(run.run_id, artifacts, repository)["measurements"] is None


def test_rejected_snapshot_cannot_be_silently_repaired(tmp_path: Path) -> None:
    artifacts, repository, snapshot, _ = inputs(tmp_path)
    repository.records[snapshot.snapshot_id] = replace(snapshot, prices=None, row_count=0)
    run = run_reversal(
        uuid4(),
        snapshot.snapshot_id,
        config(),
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    report = json.loads(artifacts.read(run.report))
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    assert "rejected_price_snapshot" in report["blocked_reasons"]


def test_gap_remains_in_outcome_window_and_derivation_is_visible(tmp_path: Path) -> None:
    artifacts, repository, snapshot, _ = inputs(tmp_path)
    assert snapshot.prices is not None
    bars = tuple(
        bar
        for bar in decode_prices(artifacts.read(snapshot.prices))
        if bar.session_date != date(2026, 1, 8)
    )
    details = json.loads(snapshot.details_json)
    details["derivation"] = {
        "parent_snapshot_id": str(uuid4()),
        "policy": "quarantine_missing_ohlc",
    }
    repository.records[snapshot.snapshot_id] = replace(
        snapshot,
        prices=artifacts.put(encode_prices(bars)),
        row_count=len(bars),
        details_json=json.dumps(details),
    )
    run = run_reversal(
        uuid4(),
        snapshot.snapshot_id,
        config(),
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    report = json.loads(artifacts.read(run.report))
    assert "2026-01-08" in report["calendar_coverage"]["missing_sessions"]
    assert any(
        outcome["reason"] == "missing_price"
        for event in report["measurements"]["events"]
        for outcome in event["outcomes"]
    )
    assert "explicit_missing_ohlc_quarantine" in report["warnings"]
    assert report["source_quality"]["derivation"] == details["derivation"]


def test_stored_replay_survives_missing_inputs_and_report_integrity_is_checked(
    tmp_path: Path,
) -> None:
    artifacts, repository, snapshot, _ = inputs(tmp_path)
    run = run_reversal(
        uuid4(),
        snapshot.snapshot_id,
        config(),
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    assert snapshot.prices is not None
    (tmp_path / snapshot.prices.key).unlink()
    assert replay_run(run.run_id, artifacts, repository)["measurements"] is not None
    with pytest.raises(ArtifactError):
        run_reversal(
            uuid4(),
            snapshot.snapshot_id,
            config(),
            artifacts,
            repository,
            calendar=bist_calendar(),
            descriptive=True,
        )
    (tmp_path / run.report.key).write_bytes(b"{}")
    with pytest.raises(ArtifactError):
        replay_run(run.run_id, artifacts, repository)


def test_future_price_mutation_cannot_change_report_measurements(tmp_path: Path) -> None:
    artifacts, repository, snapshot, _ = inputs(tmp_path)
    bounded = replace(config(), as_of=date(2026, 1, 14))
    before = run_reversal(
        uuid4(),
        snapshot.snapshot_id,
        bounded,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    assert snapshot.prices is not None
    bars = tuple(
        replace(bar, close=Decimal(-1)) if bar.session_date > bounded.as_of else bar
        for bar in decode_prices(artifacts.read(snapshot.prices))
    )
    repository.records[snapshot.snapshot_id] = replace(
        snapshot, prices=artifacts.put(encode_prices(bars))
    )
    after = run_reversal(
        uuid4(),
        snapshot.snapshot_id,
        bounded,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    assert replay_run(before.run_id, artifacts, repository) == replay_run(
        after.run_id, artifacts, repository
    )
