"""Pinned single-series workflow, quality gates and provider-free stored replay."""

import json
from dataclasses import replace
from datetime import date
from pathlib import Path
from uuid import uuid4

import pytest

from harns.application.acquisition import acquire
from harns.application.research import replay_run
from harns.application.snapshots import ArtifactRef, publish_acquisition
from harns.application.weekday_research import run_weekday
from harns.data.bist_calendar import bist_calendar
from harns.data.providers import Capture
from harns.domain.prices import PriceRequest
from harns.storage.artifacts import ArtifactError, LocalArtifacts
from tests.test_acquisition import Simulator, setup
from tests.test_research import MemoryResearch
from tests.test_weekday import fixture


def inputs(tmp_path: Path):  # type: ignore[no-untyped-def]
    artifacts, repository = LocalArtifacts(tmp_path), MemoryResearch()
    sessions, prices, config = fixture()

    class Prices(Simulator):
        def fetch(self, symbol: str, request: PriceRequest, timeout: float) -> Capture:
            source = super().fetch(symbol, request, timeout)
            rows = [
                dict(
                    label=f"{day}T00:00:00+03:00",
                    Open=int(prices[day]),
                    High=int(prices[day]),
                    Low=int(prices[day]),
                    Close=int(prices[day]),
                    Volume=100,
                )
                for day in sessions
            ]
            return replace(
                source,
                payload=json.dumps(rows).encode(),
                metadata_json='{"future_news":"HINDSIGHT","regularMarketPrice":987654}',
            )

    registry, request = setup()
    request = replace(request, start=sessions[0], end=date(2026, 1, 24))
    source = acquire(registry, request, (Prices(),), calendar=bist_calendar())
    assert source.capture is not None
    manifest = publish_acquisition(uuid4(), source, artifacts, repository)
    return artifacts, repository, manifest, config


def test_strict_block_and_descriptive_pinned_result(tmp_path: Path) -> None:
    artifacts, repository, snapshot, config = inputs(tmp_path)
    strict = run_weekday(
        uuid4(), snapshot.snapshot_id, config, artifacts, repository, calendar=bist_calendar()
    )
    report = replay_run(strict.run_id, artifacts, repository)
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    assert report["measurements"] is None
    stages = report["stages"]
    assert isinstance(stages, list) and "ANALYSIS_EXECUTED" not in stages
    attempt = uuid4()
    run = run_weekday(
        attempt,
        snapshot.snapshot_id,
        config,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    assert (
        run_weekday(
            attempt,
            snapshot.snapshot_id,
            config,
            artifacts,
            repository,
            calendar=bist_calendar(),
            descriptive=True,
        )
        == run
    )
    report = replay_run(run.run_id, artifacts, repository)
    assert report["analytical_state"] == "INVESTIGATE"
    measurements = report["measurements"]
    assert isinstance(measurements, dict)
    assert measurements["summaries"][0]["mean_return"] == "0.0625"
    assert report["snapshot_ids"] == [str(snapshot.snapshot_id)]
    calendar = report["calendar"]
    assert isinstance(calendar, dict)
    assert (
        json.loads(artifacts.read(ArtifactRef(**calendar["artifact"]))) == bist_calendar().to_dict()
    )
    assert b"HINDSIGHT" not in artifacts.read(run.report) and b"987654" not in artifacts.read(
        run.report
    )
    with pytest.raises(ValueError, match="conflict"):
        run_weekday(
            attempt,
            snapshot.snapshot_id,
            replace(config, as_of=date(2026, 1, 22)),
            artifacts,
            repository,
            calendar=bist_calendar(),
            descriptive=True,
        )


@pytest.mark.parametrize(
    "field,value",
    [
        ("venue", "XOTHER"),
        ("timezone", "UTC"),
        ("interval", "1h"),
        ("basis", "unverified"),
        ("currency", "USD"),
        ("price_unit", "unrecognized"),
    ],
)
def test_incompatible_metadata_blocks_descriptive_measurement(
    tmp_path: Path, field: str, value: str
) -> None:
    artifacts, repository, snapshot, config = inputs(tmp_path)
    details = json.loads(snapshot.details_json)
    details[field] = value
    repository.records[snapshot.snapshot_id] = replace(snapshot, details_json=json.dumps(details))
    run = run_weekday(
        uuid4(),
        snapshot.snapshot_id,
        config,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    report = replay_run(run.run_id, artifacts, repository)
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    assert report["measurements"] is None


def test_rejected_snapshot_is_not_implicitly_quarantined(tmp_path: Path) -> None:
    artifacts, repository, snapshot, config = inputs(tmp_path)
    repository.records[snapshot.snapshot_id] = replace(snapshot, prices=None, row_count=0)
    run = run_weekday(
        uuid4(),
        snapshot.snapshot_id,
        config,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    report = replay_run(run.run_id, artifacts, repository)
    reasons = report["blocked_reasons"]
    assert isinstance(reasons, list) and "rejected_price_snapshot" in reasons
    assert report["measurements"] is None


def test_missing_prices_leave_calendar_gaps_and_lineage_visible(tmp_path: Path) -> None:
    from harns.storage.prices import decode_prices, encode_prices

    artifacts, repository, snapshot, config = inputs(tmp_path)
    assert snapshot.prices is not None
    bars = tuple(
        bar
        for bar in decode_prices(artifacts.read(snapshot.prices))
        if bar.session_date != date(2026, 1, 8)
    )
    details = json.loads(snapshot.details_json)
    details["derivation"] = {
        "policy": "quarantine_missing_ohlc",
        "parent_snapshot_id": str(uuid4()),
    }
    repository.records[snapshot.snapshot_id] = replace(
        snapshot,
        prices=artifacts.put(encode_prices(bars)),
        row_count=len(bars),
        details_json=json.dumps(details),
    )
    run = run_weekday(
        uuid4(),
        snapshot.snapshot_id,
        config,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    report = replay_run(run.run_id, artifacts, repository)
    coverage, measurements = report["calendar_coverage"], report["measurements"]
    assert isinstance(coverage, dict) and "2026-01-08" in coverage["missing_sessions"]
    assert isinstance(measurements, dict)
    assert measurements["events"][0]["reason"] == "missing_outcome_price"
    warnings, quality = report["warnings"], report["source_quality"]
    assert isinstance(warnings, list) and "explicit_missing_ohlc_quarantine" in warnings
    assert isinstance(quality, dict) and quality["derivation"] == details["derivation"]


def test_report_replay_survives_missing_inputs_but_detects_corruption(tmp_path: Path) -> None:
    artifacts, repository, snapshot, config = inputs(tmp_path)
    run = run_weekday(
        uuid4(),
        snapshot.snapshot_id,
        config,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    assert snapshot.prices is not None
    (tmp_path / snapshot.prices.key).unlink()
    assert replay_run(run.run_id, artifacts, repository)["measurements"] is not None
    with pytest.raises(ArtifactError):
        run_weekday(
            uuid4(),
            snapshot.snapshot_id,
            config,
            artifacts,
            repository,
            calendar=bist_calendar(),
            descriptive=True,
        )
    (tmp_path / run.report.key).write_bytes(b"{}")
    with pytest.raises(ArtifactError):
        replay_run(run.run_id, artifacts, repository)


def test_study_outside_calendar_coverage_cannot_be_silently_clipped(tmp_path: Path) -> None:
    artifacts, repository, snapshot, config = inputs(tmp_path)
    with pytest.raises(ValueError, match="calendar coverage"):
        run_weekday(
            uuid4(),
            snapshot.snapshot_id,
            replace(config, start=date(2022, 12, 31)),
            artifacts,
            repository,
            calendar=bist_calendar(),
            descriptive=True,
        )
    assert not repository.runs


def test_future_prices_do_not_enter_workflow_validation_or_measurement(tmp_path: Path) -> None:
    from decimal import Decimal

    from harns.storage.prices import decode_prices, encode_prices

    artifacts, repository, snapshot, config = inputs(tmp_path)
    config = replace(config, as_of=date(2026, 1, 14))
    before = run_weekday(
        uuid4(),
        snapshot.snapshot_id,
        config,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    assert snapshot.prices is not None
    bars = tuple(
        replace(bar, close=Decimal(-1)) if bar.session_date > config.as_of else bar
        for bar in decode_prices(artifacts.read(snapshot.prices))
    )
    repository.records[snapshot.snapshot_id] = replace(
        snapshot, prices=artifacts.put(encode_prices(bars))
    )
    after = run_weekday(
        uuid4(),
        snapshot.snapshot_id,
        config,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    assert replay_run(before.run_id, artifacts, repository) == replay_run(
        after.run_id, artifacts, repository
    )


@pytest.mark.parametrize("change", ["identity", "count", "duplicate", "unexpected", "negative"])
def test_invalid_stored_prices_cannot_enter_measurement(tmp_path: Path, change: str) -> None:
    from decimal import Decimal

    from harns.storage.prices import decode_prices, encode_prices

    artifacts, repository, snapshot, config = inputs(tmp_path)
    assert snapshot.prices is not None
    bars = list(decode_prices(artifacts.read(snapshot.prices)))
    if change == "identity":
        bars[0] = replace(bars[0], instrument_id=uuid4())
    elif change == "duplicate":
        bars.append(bars[0])
    elif change == "unexpected":
        bars[1] = replace(bars[1], session_date=date(2026, 1, 4))
    elif change == "negative":
        bars[0] = replace(bars[0], close=Decimal(-1))
    repository.records[snapshot.snapshot_id] = replace(
        snapshot,
        prices=artifacts.put(encode_prices(tuple(bars))),
        row_count=len(bars) + (1 if change == "count" else 0),
    )
    if change in {"identity", "count", "duplicate"}:
        with pytest.raises(ValueError):
            run_weekday(
                uuid4(),
                snapshot.snapshot_id,
                config,
                artifacts,
                repository,
                calendar=bist_calendar(),
                descriptive=True,
            )
        assert not repository.runs
    else:
        run = run_weekday(
            uuid4(),
            snapshot.snapshot_id,
            config,
            artifacts,
            repository,
            calendar=bist_calendar(),
            descriptive=True,
        )
        assert replay_run(run.run_id, artifacts, repository)["measurements"] is None
