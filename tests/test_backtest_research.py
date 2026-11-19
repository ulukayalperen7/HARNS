"""Authored crossover fills, independent partitions and immutable stored evaluations."""

import json
from dataclasses import replace
from datetime import date
from decimal import ROUND_UP, Decimal, DefaultContext, Inexact, localcontext
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from harns.application.backtest_research import SmaBacktestConfig, run_sma_backtest
from harns.application.research import replay_run
from harns.application.snapshots import ArtifactRef, SnapshotManifest
from harns.data.bist_calendar import bist_calendar
from harns.domain.calendar import CalendarCoverageError
from harns.domain.strategies import DailyBacktestConfig
from harns.storage.artifacts import ArtifactError, LocalArtifacts
from harns.storage.prices import decode_prices, encode_prices
from tests.test_research import MemoryResearch
from tests.test_weekday_research import inputs


def fixture(
    tmp_path: Path,
) -> tuple[LocalArtifacts, MemoryResearch, SnapshotManifest, SmaBacktestConfig]:
    artifacts, repository, snapshot, _ = inputs(tmp_path)
    assert snapshot.prices is not None
    values = (10, 10, 10, 12, 14, 16, 8, 6, 4, 8, 12, 16, 20, 18, 14, 10)
    bars = tuple(
        replace(
            bar, open=Decimal(value), high=Decimal(value), low=Decimal(value), close=Decimal(value)
        )
        for bar, value in zip(decode_prices(artifacts.read(snapshot.prices)), values, strict=True)
    )
    snapshot = replace(snapshot, prices=artifacts.put(encode_prices(bars)))
    repository.records[snapshot.snapshot_id] = snapshot
    config = SmaBacktestConfig(
        DailyBacktestConfig(
            date(2026, 1, 7), date(2026, 1, 23), Decimal(1000), Decimal(0), Decimal(0), None
        ),
        date(2026, 1, 12),
        2,
        3,
    )
    return artifacts, repository, snapshot, config


def evaluate(tmp_path: Path, *, descriptive: bool = True) -> dict[str, Any]:
    artifacts, repository, snapshot, config = fixture(tmp_path)
    run = run_sma_backtest(
        uuid4(),
        snapshot.snapshot_id,
        config,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=descriptive,
    )
    report: dict[str, Any] = json.loads(artifacts.read(run.report))
    return report


def test_authored_crossovers_execute_next_open_and_partitions_start_flat(tmp_path: Path) -> None:
    report = evaluate(tmp_path)
    full, research, out = (
        report["periods"][name] for name in ("full", "research", "out_of_sample")
    )
    assert report["analytical_state"] == "INVESTIGATE"
    assert [
        (fill["session_date"], fill["side"], fill["price"], fill["quantity"])
        for fill in full["strategy"]["fills"]
    ] == [
        ("2026-01-08", "buy", "14", 71),
        ("2026-01-13", "sell", "6", 71),
        ("2026-01-19", "buy", "16", 27),
        ("2026-01-23", "sell", "10", 27),
    ]
    assert Decimal(full["strategy"]["final_equity"]) == 270
    assert research["as_of"] == "2026-01-11" and research["strategy"]["closed_trade_count"] == 0
    assert Decimal(research["strategy"]["final_equity"]) == 1142
    assert research["strategy"]["final_quantity"] == 71
    assert out["start"] == "2026-01-12"
    assert Decimal(out["strategy"]["final_equity"]) == 628
    assert out["strategy"]["fills"][0]["session_date"] == "2026-01-19"
    assert out["strategy"]["fills"][0]["quantity"] == 62
    assert out["strategy"]["skipped_orders"][0]["reason"] == "flat_exit"
    assert full["benchmark"]["fills"][0]["session_date"] == "2026-01-07"


def test_strict_gates_suppress_every_period_measurement(tmp_path: Path) -> None:
    report = evaluate(tmp_path, descriptive=False)
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    assert report["measurements"] is None
    for period in report["periods"].values():
        assert period["strategy"] is period["benchmark"] is None
        assert "point_in_time_eligibility_unverified" in period["blocked_reasons"]


def test_strategy_reports_same_currency_benchmark_return_difference(tmp_path: Path) -> None:
    report = evaluate(tmp_path)
    assert report["capital_currency"] == "TRY"
    assert report["periods"]["full"]["benchmark_return_difference"] == "-0.564"
    strict = evaluate(tmp_path / "strict", descriptive=False)
    assert strict["periods"]["full"]["benchmark_return_difference"] is None


def test_out_of_coverage_maximum_date_fails_before_endpoint_arithmetic(tmp_path: Path) -> None:
    artifacts, repository, snapshot, config = fixture(tmp_path)
    config = replace(config, execution=replace(config.execution, as_of=date.max))
    before = set(artifacts.root.iterdir())
    with pytest.raises(CalendarCoverageError):
        run_sma_backtest(
            uuid4(),
            snapshot.snapshot_id,
            config,
            artifacts,
            repository,
            calendar=bist_calendar(),
            descriptive=True,
        )
    assert set(artifacts.root.iterdir()) == before


def test_index_points_cannot_be_purchased_as_share_units(tmp_path: Path) -> None:
    artifacts, repository, snapshot, config = fixture(tmp_path)
    assert snapshot.prices is not None
    bars = tuple(
        replace(bar, price_unit="index-points")
        for bar in decode_prices(artifacts.read(snapshot.prices))
    )
    details = json.loads(snapshot.details_json)
    details["price_unit"] = "index-points"
    snapshot = replace(
        snapshot, prices=artifacts.put(encode_prices(bars)), details_json=json.dumps(details)
    )
    repository.records[snapshot.snapshot_id] = snapshot
    run = run_sma_backtest(
        uuid4(),
        snapshot.snapshot_id,
        config,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    report = json.loads(artifacts.read(run.report))
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    for period in report["periods"].values():
        assert period["strategy"] is None
        assert "requires_quote_per_share_prices" in period["blocked_reasons"]


def test_future_valid_price_changes_leave_research_measurement_identical(tmp_path: Path) -> None:
    artifacts, repository, snapshot, config = fixture(tmp_path)
    first = run_sma_backtest(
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
        replace(bar, open=Decimal(80), high=Decimal(80), low=Decimal(80), close=Decimal(80))
        if bar.session_date >= config.split_on
        else bar
        for bar in decode_prices(artifacts.read(snapshot.prices))
    )
    repository.records[snapshot.snapshot_id] = replace(
        snapshot, prices=artifacts.put(encode_prices(bars))
    )
    second = run_sma_backtest(
        uuid4(),
        snapshot.snapshot_id,
        config,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    before, after = (
        json.loads(artifacts.read(first.report)),
        json.loads(artifacts.read(second.report)),
    )
    assert before["periods"]["research"] == after["periods"]["research"]
    assert before["periods"]["full"]["strategy"] != after["periods"]["full"]["strategy"]


def test_missing_execution_session_reports_incomplete_without_zero_metrics(tmp_path: Path) -> None:
    artifacts, repository, snapshot, config = fixture(tmp_path)
    assert snapshot.prices is not None
    bars = tuple(
        bar
        for bar in decode_prices(artifacts.read(snapshot.prices))
        if bar.session_date != date(2026, 1, 8)
    )
    repository.records[snapshot.snapshot_id] = replace(
        snapshot, prices=artifacts.put(encode_prices(bars)), row_count=len(bars)
    )
    run = run_sma_backtest(
        uuid4(),
        snapshot.snapshot_id,
        config,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    report = json.loads(artifacts.read(run.report))
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    for name in ("full", "research"):
        period = report["periods"][name]
        assert period["strategy"]["status"] == "incomplete"
        assert period["strategy"]["missing_sessions"] == ["2026-01-08"]
        assert period["strategy"]["total_return"] is period["strategy"]["fills"] is None
    assert report["periods"]["out_of_sample"]["strategy"]["status"] == "complete"


def test_unready_warmup_and_pre_window_cross_do_not_create_entries(tmp_path: Path) -> None:
    artifacts, repository, snapshot, config = fixture(tmp_path)
    bounded = replace(
        config,
        execution=replace(config.execution, start=date(2026, 1, 8), as_of=date(2026, 1, 9)),
        split_on=date(2026, 1, 9),
    )
    run = run_sma_backtest(
        uuid4(),
        snapshot.snapshot_id,
        bounded,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    report = json.loads(artifacts.read(run.report))
    assert report["periods"]["full"]["strategy"]["fills"] == []
    assert report["periods"]["full"]["strategy"]["win_rate"] is None
    unready = replace(config, fast_period=20, slow_period=50)
    run = run_sma_backtest(
        uuid4(),
        snapshot.snapshot_id,
        unready,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    report = json.loads(artifacts.read(run.report))
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    for period in report["periods"].values():
        assert period["strategy"] is None and period["benchmark"] is None
        assert "no_ready_sma_comparison_in_window" in period["blocked_reasons"]


def test_pinned_retry_replay_conflict_and_verified_report(tmp_path: Path) -> None:
    artifacts, repository, snapshot, config = fixture(tmp_path)
    attempt = uuid4()
    run = run_sma_backtest(
        attempt,
        snapshot.snapshot_id,
        config,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    assert (
        run_sma_backtest(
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
    report = json.loads(artifacts.read(run.report))
    assert replay_run(run.run_id, artifacts, repository) == report
    assert report["snapshot"]["fingerprint"] == snapshot.fingerprint
    assert (
        report["snapshot"]["prices"]
        == {
            "key": snapshot.prices.key,
            "digest": snapshot.prices.digest,
            "size": snapshot.prices.size,
        }
        if snapshot.prices is not None
        else False
    )
    assert (
        json.loads(artifacts.read(ArtifactRef(**report["config_artifact"]))) == report["parameters"]
    )
    assert report["calendar"]["digest"] == bist_calendar().digest
    assert len(report["strategy_responsibilities"]) == 8
    assert b"HINDSIGHT" not in artifacts.read(run.report)
    with pytest.raises(ValueError, match="conflict"):
        run_sma_backtest(
            attempt,
            snapshot.snapshot_id,
            replace(config, fast_period=1),
            artifacts,
            repository,
            calendar=bist_calendar(),
            descriptive=True,
        )
    assert snapshot.prices is not None
    (tmp_path / snapshot.prices.key).unlink()
    assert replay_run(run.run_id, artifacts, repository) == report
    with pytest.raises(ArtifactError):
        run_sma_backtest(
            uuid4(),
            snapshot.snapshot_id,
            config,
            artifacts,
            repository,
            calendar=bist_calendar(),
            descriptive=True,
        )


@pytest.mark.parametrize(
    "field,value", [("currency", "USD"), ("basis", "invalid"), ("venue", "XOTHER")]
)
def test_source_quality_failure_blocks_descriptive_measurements(
    tmp_path: Path, field: str, value: str
) -> None:
    artifacts, repository, snapshot, config = fixture(tmp_path)
    details = json.loads(snapshot.details_json)
    details[field] = value
    repository.records[snapshot.snapshot_id] = replace(snapshot, details_json=json.dumps(details))
    run = run_sma_backtest(
        uuid4(),
        snapshot.snapshot_id,
        config,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    report = json.loads(artifacts.read(run.report))
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    assert all(period["strategy"] is None for period in report["periods"].values())


def test_context_changes_do_not_change_retained_report(tmp_path: Path) -> None:
    artifacts, repository, snapshot, config = fixture(tmp_path)
    attempt = uuid4()
    first = run_sma_backtest(
        attempt,
        snapshot.snapshot_id,
        config,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    saved = DefaultContext.copy()
    try:
        DefaultContext.prec, DefaultContext.rounding, DefaultContext.Emax = 2, ROUND_UP, 1
        DefaultContext.clear_traps()
        with localcontext() as context:
            context.prec, context.rounding, context.Emax = 2, ROUND_UP, 1
            context.traps[Inexact] = True
            assert (
                run_sma_backtest(
                    attempt,
                    snapshot.snapshot_id,
                    config,
                    artifacts,
                    repository,
                    calendar=bist_calendar(),
                    descriptive=True,
                )
                == first
            )
    finally:
        DefaultContext.prec, DefaultContext.rounding, DefaultContext.Emax = (
            saved.prec,
            saved.rounding,
            saved.Emax,
        )
        DefaultContext.traps = saved.traps


@pytest.mark.parametrize(
    "change",
    [
        {"fast_period": 0},
        {"fast_period": True},
        {"slow_period": 2},
        {"split_on": date(2026, 1, 7)},
        {"split_on": date(2026, 1, 24)},
    ],
)
def test_config_requires_valid_ordered_periods_and_split(
    tmp_path: Path, change: dict[str, object]
) -> None:
    _, _, _, config = fixture(tmp_path)
    with pytest.raises(ValueError):
        replace(config, **change)  # type: ignore[arg-type]


def test_each_partition_requires_at_least_one_scheduled_session(tmp_path: Path) -> None:
    artifacts, repository, snapshot, config = fixture(tmp_path)
    weekend = replace(
        config,
        execution=replace(config.execution, start=date(2026, 1, 10)),
        split_on=date(2026, 1, 12),
    )
    with pytest.raises(ValueError, match="scheduled"):
        run_sma_backtest(
            uuid4(),
            snapshot.snapshot_id,
            weekend,
            artifacts,
            repository,
            calendar=bist_calendar(),
            descriptive=True,
        )


def test_benchmark_does_not_apply_strategy_stop(tmp_path: Path) -> None:
    artifacts, repository, snapshot, config = fixture(tmp_path)
    stopped = replace(
        config, execution=replace(config.execution, stop_loss_fraction=Decimal("0.05"))
    )
    run = run_sma_backtest(
        uuid4(),
        snapshot.snapshot_id,
        stopped,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    report = json.loads(artifacts.read(run.report))
    assert len(report["periods"]["full"]["benchmark"]["fills"]) == 1
    assert report["periods"]["full"]["strategy"]["fills"][1]["reason"] == "stop_gap"


def test_missing_warmup_breaks_crossover_comparison_without_bridging_gap(tmp_path: Path) -> None:
    artifacts, repository, snapshot, config = fixture(tmp_path)
    assert snapshot.prices is not None
    bars = tuple(
        bar
        for bar in decode_prices(artifacts.read(snapshot.prices))
        if bar.session_date != date(2026, 1, 5)
    )
    repository.records[snapshot.snapshot_id] = replace(
        snapshot, prices=artifacts.put(encode_prices(bars)), row_count=len(bars)
    )
    run = run_sma_backtest(
        uuid4(),
        snapshot.snapshot_id,
        config,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    full = json.loads(artifacts.read(run.report))["periods"]["full"]
    assert full["strategy"]["status"] == "complete"
    assert full["strategy"]["fills"][0]["session_date"] == "2026-01-19"
    assert Decimal(full["strategy"]["final_equity"]) == 628
    assert full["signals"][0] == {"session_date": "2026-01-12", "enter": False, "exit": True}


def test_invalid_future_data_blocks_only_windows_that_observe_it(tmp_path: Path) -> None:
    artifacts, repository, snapshot, config = fixture(tmp_path)
    assert snapshot.prices is not None
    bars = tuple(
        replace(bar, close=Decimal(-1)) if bar.session_date == date(2026, 1, 20) else bar
        for bar in decode_prices(artifacts.read(snapshot.prices))
    )
    repository.records[snapshot.snapshot_id] = replace(
        snapshot, prices=artifacts.put(encode_prices(bars))
    )
    run = run_sma_backtest(
        uuid4(),
        snapshot.snapshot_id,
        config,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    report = json.loads(artifacts.read(run.report))
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    assert report["periods"]["research"]["strategy"]["status"] == "complete"
    assert Decimal(report["periods"]["research"]["strategy"]["final_equity"]) == 1142
    for name in ("full", "out_of_sample"):
        assert report["periods"][name]["strategy"] is None
        assert "invalid_price_data" in report["periods"][name]["blocked_reasons"]


def test_report_is_verified_before_publishing_run(tmp_path: Path) -> None:
    artifacts, repository, snapshot, config = fixture(tmp_path)

    class MisreportingArtifacts(LocalArtifacts):
        def put(self, payload: bytes) -> ArtifactRef:
            ref = super().put(payload)
            return replace(ref, size=ref.size + 1) if b'"workflow"' in payload else ref

    with pytest.raises(ValueError, match="integrity"):
        run_sma_backtest(
            uuid4(),
            snapshot.snapshot_id,
            config,
            MisreportingArtifacts(tmp_path),
            repository,
            calendar=bist_calendar(),
            descriptive=True,
        )
    assert not repository.runs
