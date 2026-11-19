"""Stored indicator evidence keeps archived warm-up, causal rows and source gates."""

import json
from dataclasses import replace
from datetime import date, datetime
from decimal import ROUND_UP, Decimal, Inexact, localcontext
from pathlib import Path
from uuid import uuid4

import pytest

from harns.analytics.indicators import IndicatorConfig
from harns.analytics.trend import TrendConfig
from harns.application.indicator_research import IndicatorResearchConfig, run_indicator_study
from harns.application.research import replay_run
from harns.application.snapshots import ArtifactRef
from harns.data.bist_calendar import bist_calendar
from harns.storage.artifacts import ArtifactError, LocalArtifacts
from harns.storage.prices import decode_prices, encode_prices
from tests.test_weekday_research import inputs


def config() -> IndicatorResearchConfig:
    return IndicatorResearchConfig(
        date(2026, 1, 20),
        date(2026, 1, 23),
        indicators=IndicatorConfig(bb_period=10, rsi_period=2, atr_period=2),
        trend=TrendConfig(sma_periods=(10,), ema_periods=(2,), pivot_left=1, pivot_right=1),
    )


def test_strict_gate_and_pinned_descriptive_retry_replay(tmp_path: Path) -> None:
    artifacts, repository, snapshot, _ = inputs(tmp_path)
    strict = run_indicator_study(
        uuid4(), snapshot.snapshot_id, config(), artifacts, repository, calendar=bist_calendar()
    )
    report = replay_run(strict.run_id, artifacts, repository)
    assert report["measurements"] is None
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    assert isinstance(report["stages"], list)
    assert "ANALYSIS_EXECUTED" not in report["stages"]
    attempt = uuid4()
    run = run_indicator_study(
        attempt,
        snapshot.snapshot_id,
        config(),
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    assert (
        run_indicator_study(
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
    assert report["parameters"]["indicators"]["bb_period"] == 10
    assert report["calendar"]["digest"] == bist_calendar().digest
    assert (
        json.loads(artifacts.read(ArtifactRef(**report["config_artifact"]))) == report["parameters"]
    )
    assert report["snapshot"]["fingerprint"] == snapshot.fingerprint
    assert b"HINDSIGHT" not in artifacts.read(run.report)
    assert (
        report["availability_policy"]
        == "session_dates_through_as_of_no_intraday_availability_certification"
    )
    with pytest.raises(ValueError, match="conflict"):
        run_indicator_study(
            attempt,
            snapshot.snapshot_id,
            replace(config(), as_of=date(2026, 1, 22)),
            artifacts,
            repository,
            calendar=bist_calendar(),
            descriptive=True,
        )


def test_full_archived_warmup_precedes_window_filtering(tmp_path: Path) -> None:
    artifacts, repository, snapshot, _ = inputs(tmp_path)
    run = run_indicator_study(
        uuid4(),
        snapshot.snapshot_id,
        config(),
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    measurements = json.loads(artifacts.read(run.report))["measurements"]
    assert measurements["point_count"] == 4
    assert [point["session_date"] for point in measurements["indicator_points"]] == [
        "2026-01-20",
        "2026-01-21",
        "2026-01-22",
        "2026-01-23",
    ]
    # Jan 7 through Jan 20: 72,80,90,81,72,64,60,56,60,64.
    assert measurements["indicator_points"][0]["bb_middle"] == "69.9"
    assert measurements["trend_points"][0]["sma"] == [{"period": 10, "value": "69.9"}]


def test_missing_bar_resets_readiness_and_pivots_confirm_without_backdating(tmp_path: Path) -> None:
    artifacts, repository, snapshot, _ = inputs(tmp_path)
    assert snapshot.prices is not None
    bars = tuple(
        bar
        for bar in decode_prices(artifacts.read(snapshot.prices))
        if bar.session_date != date(2026, 1, 8)
    )
    repository.records[snapshot.snapshot_id] = replace(
        snapshot,
        prices=artifacts.put(encode_prices(bars)),
        row_count=len(bars),
    )
    bounded = replace(config(), start=date(2026, 1, 7), as_of=date(2026, 1, 20))
    run = run_indicator_study(
        uuid4(),
        snapshot.snapshot_id,
        bounded,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    report = json.loads(artifacts.read(run.report))
    points = report["measurements"]["indicator_points"]
    trends = report["measurements"]["trend_points"]
    assert points[1]["missing_bar"] and trends[1]["missing_bar"]
    assert points[2]["atr"] is None
    assert all(point["bb_middle"] is None for point in points)
    assert all(point["sma"][0]["value"] is None for point in trends)
    assert trends[-2]["support"] == {
        "level": "56",
        "pivot_on": "2026-01-16",
        "confirmed_on": "2026-01-19",
    }
    assert trends[-3]["support"] is None
    assert "2026-01-08" in report["calendar_coverage"]["missing_sessions"]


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
def test_incompatible_semantics_block_measurements(tmp_path: Path, field: str, value: str) -> None:
    artifacts, repository, snapshot, _ = inputs(tmp_path)
    details = json.loads(snapshot.details_json)
    details[field] = value
    repository.records[snapshot.snapshot_id] = replace(snapshot, details_json=json.dumps(details))
    run = run_indicator_study(
        uuid4(),
        snapshot.snapshot_id,
        config(),
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    assert replay_run(run.run_id, artifacts, repository)["measurements"] is None


def test_rejected_snapshot_stays_blocked(tmp_path: Path) -> None:
    artifacts, repository, snapshot, _ = inputs(tmp_path)
    repository.records[snapshot.snapshot_id] = replace(snapshot, prices=None, row_count=0)
    run = run_indicator_study(
        uuid4(),
        snapshot.snapshot_id,
        config(),
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    report = json.loads(artifacts.read(run.report))
    assert report["measurements"] is None
    assert "rejected_price_snapshot" in report["blocked_reasons"]


def test_future_bars_cannot_change_measurements(tmp_path: Path) -> None:
    artifacts, repository, snapshot, _ = inputs(tmp_path)
    bounded = replace(config(), start=date(2026, 1, 5), as_of=date(2026, 1, 14))
    before = run_indicator_study(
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
        replace(bar, close=Decimal(-1), volume_unit="invalid")
        if bar.session_date > bounded.as_of
        else bar
        for bar in decode_prices(artifacts.read(snapshot.prices))
    )
    repository.records[snapshot.snapshot_id] = replace(
        snapshot, prices=artifacts.put(encode_prices(bars))
    )
    after = run_indicator_study(
        uuid4(),
        snapshot.snapshot_id,
        bounded,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    assert (
        replay_run(before.run_id, artifacts, repository)["measurements"]
        == replay_run(
            after.run_id,
            artifacts,
            repository,
        )["measurements"]
    )


def test_stored_replay_and_source_report_corruption(tmp_path: Path) -> None:
    artifacts, repository, snapshot, _ = inputs(tmp_path)
    run = run_indicator_study(
        uuid4(),
        snapshot.snapshot_id,
        config(),
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    assert snapshot.prices is not None
    (tmp_path / snapshot.prices.key).write_bytes(b"corrupt")
    assert replay_run(run.run_id, artifacts, repository)["measurements"] is not None
    with pytest.raises(ArtifactError):
        run_indicator_study(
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


def test_ambient_arithmetic_cannot_change_stored_refs(tmp_path: Path) -> None:
    artifacts, repository, snapshot, _ = inputs(tmp_path)
    attempt = uuid4()
    run = run_indicator_study(
        attempt,
        snapshot.snapshot_id,
        config(),
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    with localcontext() as context:
        context.prec, context.rounding, context.capitals = 3, ROUND_UP, 0
        context.Emin, context.Emax = -2, 2
        context.traps[Inexact] = True
        assert (
            run_indicator_study(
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


def test_config_requires_calendar_dates_and_order() -> None:
    with pytest.raises(ValueError):
        replace(config(), start=date(2026, 1, 24))
    with pytest.raises(ValueError):
        replace(config(), start=datetime(2026, 1, 20))


@pytest.mark.parametrize("change", ["identity", "count", "duplicate", "negative", "unexpected"])
def test_invalid_observed_bars_cannot_enter_measurement(tmp_path: Path, change: str) -> None:
    artifacts, repository, snapshot, _ = inputs(tmp_path)
    assert snapshot.prices is not None
    bars = list(decode_prices(artifacts.read(snapshot.prices)))
    if change == "identity":
        bars[0] = replace(bars[0], instrument_id=uuid4())
    elif change == "duplicate":
        bars.append(bars[0])
    elif change == "negative":
        bars[0] = replace(bars[0], close=Decimal(-1))
    elif change == "unexpected":
        bars[0] = replace(bars[0], session_date=date(2026, 1, 4))
    repository.records[snapshot.snapshot_id] = replace(
        snapshot,
        prices=artifacts.put(encode_prices(tuple(bars))),
        row_count=len(bars) + (1 if change == "count" else 0),
    )
    if change in {"identity", "count", "duplicate"}:
        with pytest.raises(ValueError):
            run_indicator_study(
                uuid4(),
                snapshot.snapshot_id,
                config(),
                artifacts,
                repository,
                calendar=bist_calendar(),
                descriptive=True,
            )
        assert not repository.runs
    else:
        run = run_indicator_study(
            uuid4(),
            snapshot.snapshot_id,
            config(),
            artifacts,
            repository,
            calendar=bist_calendar(),
            descriptive=True,
        )
        assert replay_run(run.run_id, artifacts, repository)["measurements"] is None


def test_same_attempt_rejects_different_pinned_source(tmp_path: Path) -> None:
    artifacts, repository, snapshot, _ = inputs(tmp_path)
    attempt = uuid4()
    run_indicator_study(
        attempt,
        snapshot.snapshot_id,
        config(),
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    details = json.loads(snapshot.details_json)
    details["normalization_version"] = "different-contract"
    repository.records[snapshot.snapshot_id] = replace(snapshot, details_json=json.dumps(details))
    with pytest.raises(ValueError, match="conflict"):
        run_indicator_study(
            attempt,
            snapshot.snapshot_id,
            config(),
            artifacts,
            repository,
            calendar=bist_calendar(),
            descriptive=True,
        )


def test_report_reference_is_verified_before_run_publication(tmp_path: Path) -> None:
    artifacts, repository, snapshot, _ = inputs(tmp_path)

    class MisreportingArtifacts(LocalArtifacts):
        def put(self, payload: bytes) -> ArtifactRef:
            ref = super().put(payload)
            return replace(ref, size=ref.size + 1) if b'"workflow"' in payload else ref

    with pytest.raises(ValueError, match="integrity"):
        run_indicator_study(
            uuid4(),
            snapshot.snapshot_id,
            config(),
            MisreportingArtifacts(tmp_path),
            repository,
            calendar=bist_calendar(),
            descriptive=True,
        )
    assert not repository.runs
