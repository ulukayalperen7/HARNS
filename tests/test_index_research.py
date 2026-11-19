"""Retained comparisons use authored observations and independently replayed SMA inputs."""

import json
from dataclasses import replace
from datetime import date
from decimal import ROUND_DOWN, Decimal, Inexact, localcontext
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest

from harns.application.backtest_research import run_sma_backtest
from harns.application.index_research import run_index_comparison
from harns.application.research import CompletedRun
from harns.application.snapshots import ArtifactRef, SnapshotManifest, canonical_json
from harns.data.bist_calendar import bist_calendar
from harns.domain.calendar import CalendarCoverageError
from harns.storage.artifacts import LocalArtifacts
from harns.storage.prices import decode_prices, encode_prices
from tests.test_backtest_research import fixture as stock_fixture
from tests.test_research import MemoryResearch


def fixture(
    tmp_path: Path,
    *,
    descriptive: bool = True,
) -> tuple[LocalArtifacts, MemoryResearch, CompletedRun, SnapshotManifest]:
    artifacts, repository, stock, config = stock_fixture(tmp_path)
    source = run_sma_backtest(
        uuid4(),
        stock.snapshot_id,
        config,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=descriptive,
    )
    assert stock.prices is not None
    identity = uuid4()
    bars = tuple(
        replace(
            bar,
            instrument_id=identity,
            open=Decimal(100),
            high=Decimal(120),
            low=Decimal(90),
            close=Decimal(110),
            price_unit="index-points",
            volume_unit="provider-index-activity",
            volume=None,
        )
        for bar in decode_prices(artifacts.read(stock.prices))
    )
    details = json.loads(stock.details_json)
    details.update(price_unit="index-points", volume_unit="provider-index-activity")
    index = replace(
        stock,
        snapshot_id=uuid4(),
        attempt_id=uuid4(),
        instrument_id=identity,
        symbol="AUTHORED_INDEX",
        prices=artifacts.put(encode_prices(bars)),
        details_json=canonical_json(details).decode(),
    )
    repository.records[index.snapshot_id] = index
    return artifacts, repository, source, index


def compare(
    artifacts: LocalArtifacts,
    repository: MemoryResearch,
    source: CompletedRun,
    index: SnapshotManifest,
    *,
    descriptive: bool = True,
    attempt: UUID | None = None,
) -> tuple[CompletedRun, dict[str, Any]]:
    run = run_index_comparison(
        attempt or uuid4(),
        source.run_id,
        index.snapshot_id,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=descriptive,
    )
    return run, json.loads(artifacts.read(run.report))


def test_comparison_reproduces_baseline_without_mutating_it(tmp_path: Path) -> None:
    artifacts, repository, source, index = fixture(tmp_path)
    original = artifacts.read(source.report)
    records = dict(repository.runs)
    run, report = compare(artifacts, repository, source, index)
    assert run.snapshot_ids == (source.snapshot_ids[0], index.snapshot_id)
    assert report["workflow"] == "strategy_index_price_comparison"
    assert report["analytical_state"] == "INVESTIGATE"
    assert report["source_run"]["report"]["digest"] == source.report.digest
    assert report["stock_snapshot"]["snapshot_id"] == str(source.snapshot_ids[0])
    full = report["periods"]["full"]
    assert full["index"]["endpoint_return"] == "0.1"
    assert full["strategy_total_return"] == "-0.73"
    assert full["strategy_minus_index_return"] == "-0.83"
    assert full["start"] == "2026-01-07" and full["as_of"] == "2026-01-23"
    assert report["periods"]["research"]["as_of"] == "2026-01-11"
    assert report["periods"]["out_of_sample"]["start"] == "2026-01-12"
    assert artifacts.read(source.report) == original
    assert all(repository.runs[identity] == record for identity, record in records.items())
    assert len(repository.runs) == len(records) + 1


def test_verification_performs_no_metadata_writes(tmp_path: Path) -> None:
    artifacts, repository, source, index = fixture(tmp_path)

    class OneWrite(MemoryResearch):
        writes = 0

        def save_run(self, record: CompletedRun) -> CompletedRun:
            self.writes += 1
            assert record.attempt_id != source.attempt_id
            return super().save_run(record)

        def publish(self, manifest: SnapshotManifest) -> SnapshotManifest:
            raise AssertionError("verification must not publish snapshots")

    tracking = OneWrite()
    tracking.records, tracking.runs = repository.records, repository.runs
    compare(artifacts, tracking, source, index)
    assert tracking.writes == 1


@pytest.mark.parametrize("mutation", ["return", "parameters", "workflow", "version", "snapshot"])
def test_forged_or_unsupported_baseline_is_rejected(tmp_path: Path, mutation: str) -> None:
    artifacts, repository, source, index = fixture(tmp_path)
    raw = json.loads(artifacts.read(source.report))
    if mutation == "return":
        raw["periods"]["full"]["strategy"]["total_return"] = "9000"
    elif mutation == "parameters":
        raw["parameters"]["fast_period"] = True
    elif mutation == "workflow":
        raw["workflow"] = "arbitrary"
    elif mutation == "version":
        raw["workflow_version"] = "2"
    else:
        raw["snapshot_ids"] = [str(index.snapshot_id)]
    forged = replace(source, report=artifacts.put(canonical_json(raw)))
    repository.runs[source.run_id] = forged
    before = dict(repository.runs)
    with pytest.raises(ValueError):
        compare(artifacts, repository, forged, index)
    assert repository.runs == before


@pytest.mark.parametrize("source_descriptive", [False, True])
def test_mode_mismatch_never_upgrades_or_downgrades_source(
    tmp_path: Path,
    source_descriptive: bool,
) -> None:
    artifacts, repository, source, index = fixture(tmp_path, descriptive=source_descriptive)
    with pytest.raises(ValueError, match="mode"):
        compare(artifacts, repository, source, index, descriptive=not source_descriptive)


def test_strict_suppresses_unverified_measurements(tmp_path: Path) -> None:
    artifacts, repository, source, index = fixture(tmp_path, descriptive=False)
    _, report = compare(artifacts, repository, source, index, descriptive=False)
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    for period in report["periods"].values():
        assert period["index"] is None and period["strategy_total_return"] is None
        assert period["strategy_minus_index_return"] is None
        assert "point_in_time_eligibility_unverified" in period["blocked_reasons"]


@pytest.mark.parametrize("missing", [date(2026, 1, 8), date(2026, 1, 7), date(2026, 1, 23)])
def test_index_gaps_preserve_baseline_and_endpoint_availability(
    tmp_path: Path, missing: date
) -> None:
    artifacts, repository, source, index = fixture(tmp_path)
    assert index.prices is not None
    bars = tuple(
        bar for bar in decode_prices(artifacts.read(index.prices)) if bar.session_date != missing
    )
    index = replace(index, prices=artifacts.put(encode_prices(bars)), row_count=len(bars))
    repository.records[index.snapshot_id] = index
    original = artifacts.read(source.report)
    _, report = compare(artifacts, repository, source, index)
    full = report["periods"]["full"]
    assert full["strategy_total_return"] == "-0.73"
    assert full["index"]["missing_sessions"] == [str(missing)]
    assert full["index"]["path"] is None and full["index"]["max_drawdown"] is None
    if missing == date(2026, 1, 8):
        assert full["index"]["endpoint_return"] == "0.1"
        assert full["strategy_minus_index_return"] == "-0.83"
        assert report["analytical_state"] == "INVESTIGATE"
    else:
        assert full["index"]["endpoint_return"] is None
        assert full["strategy_minus_index_return"] is None
        assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    assert artifacts.read(source.report) == original


@pytest.mark.parametrize(
    "change",
    [
        {"price_unit": "quote-per-share"},
        {"volume_unit": "shares"},
        {"currency": "USD", "quote_asset": "USD"},
        {"basis": "unverified"},
        {"timezone": "UTC"},
        {"venue": "OTHER"},
    ],
)
def test_incompatible_index_source_suppresses_values(
    tmp_path: Path, change: dict[str, str]
) -> None:
    artifacts, repository, source, index = fixture(tmp_path)
    details = json.loads(index.details_json)
    details.update(change)
    index = replace(index, details_json=canonical_json(details).decode())
    repository.records[index.snapshot_id] = index
    _, report = compare(artifacts, repository, source, index)
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    assert all(period["index"] is None for period in report["periods"].values())


def test_stock_snapshot_cannot_be_used_as_index(tmp_path: Path) -> None:
    artifacts, repository, source, _ = fixture(tmp_path)
    stock = repository.get_snapshot(source.snapshot_ids[0])
    with pytest.raises(ValueError, match="distinct"):
        compare(artifacts, repository, source, stock)


def test_calendar_mismatch_rejected_before_publication(tmp_path: Path) -> None:
    artifacts, repository, source, index = fixture(tmp_path)
    before = dict(repository.runs)
    calendar = replace(bist_calendar(), calendar_id="different_calendar")
    with pytest.raises(ValueError, match="calendar"):
        run_index_comparison(
            uuid4(),
            source.run_id,
            index.snapshot_id,
            artifacts,
            repository,
            calendar=calendar,
            descriptive=True,
        )
    assert repository.runs == before


def test_corrupted_stock_inputs_fail_readonly_reproduction(tmp_path: Path) -> None:
    artifacts, repository, source, index = fixture(tmp_path)
    stock = repository.get_snapshot(source.snapshot_ids[0])
    assert stock.prices is not None
    (artifacts.root / stock.prices.key).write_bytes(b"corrupt")
    before = dict(repository.runs)
    with pytest.raises(ValueError):
        compare(artifacts, repository, source, index)
    assert repository.runs == before


def test_future_index_contents_do_not_affect_earlier_partition(tmp_path: Path) -> None:
    artifacts, repository, source, index = fixture(tmp_path)
    _, first = compare(artifacts, repository, source, index)
    assert index.prices is not None
    bars = tuple(
        replace(bar, close=Decimal(-1)) if bar.session_date == date(2026, 1, 20) else bar
        for bar in decode_prices(artifacts.read(index.prices))
    )
    index = replace(index, prices=artifacts.put(encode_prices(bars)))
    repository.records[index.snapshot_id] = index
    _, second = compare(artifacts, repository, source, index)
    assert first["periods"]["research"] == second["periods"]["research"]
    assert second["periods"]["full"]["index"] is None


def test_retry_is_idempotent_and_conflicting_index_fails(tmp_path: Path) -> None:
    artifacts, repository, source, index = fixture(tmp_path)
    attempt = uuid4()
    first, _ = compare(artifacts, repository, source, index, attempt=attempt)
    assert compare(artifacts, repository, source, index, attempt=attempt)[0] == first
    other = replace(index, snapshot_id=uuid4())
    repository.records[other.snapshot_id] = other
    with pytest.raises(ValueError, match="conflict"):
        compare(artifacts, repository, source, other, attempt=attempt)


def test_decimal_ambient_context_cannot_change_comparison(tmp_path: Path) -> None:
    artifacts, repository, source, index = fixture(tmp_path)
    attempt = uuid4()
    first, _ = compare(artifacts, repository, source, index, attempt=attempt)
    with localcontext() as context:
        context.prec, context.rounding, context.Emax = 2, ROUND_DOWN, 1
        context.traps[Inexact] = True
        assert compare(artifacts, repository, source, index, attempt=attempt)[0] == first


def test_oversized_baseline_ref_is_rejected_before_read(tmp_path: Path) -> None:
    artifacts, repository, source, index = fixture(tmp_path)
    oversized = replace(source, report=replace(source.report, size=16 * 1024 * 1024 + 1))
    repository.runs[source.run_id] = oversized

    class GuardedArtifacts(LocalArtifacts):
        def read(self, ref: ArtifactRef) -> bytes:
            assert ref != oversized.report
            return super().read(ref)

    with pytest.raises(ValueError, match="size"):
        compare(GuardedArtifacts(tmp_path), repository, oversized, index)


@pytest.mark.parametrize("mutation", ["config_ref", "calendar_ref", "duplicate_json"])
def test_forged_retained_refs_and_duplicate_json_fail_before_save(
    tmp_path: Path,
    mutation: str,
) -> None:
    artifacts, repository, source, index = fixture(tmp_path)
    raw = json.loads(artifacts.read(source.report))
    if mutation == "config_ref":
        raw["config_artifact"]["size"] += 1
        payload = canonical_json(raw)
    elif mutation == "calendar_ref":
        raw["calendar"]["artifact"]["size"] += 1
        payload = canonical_json(raw)
    else:
        payload = canonical_json(raw)[:-1] + b',"workflow":"sma_strategy_backtest"}'
    forged = replace(source, report=artifacts.put(payload))
    repository.runs[source.run_id] = forged
    before = dict(repository.runs)
    with pytest.raises(ValueError):
        compare(artifacts, repository, forged, index)
    assert repository.runs == before


@pytest.mark.parametrize("mutation", ["maximum_date", "empty_partition"])
def test_invalid_baseline_dates_fail_before_increment_or_writes(
    tmp_path: Path, mutation: str
) -> None:
    artifacts, repository, source, index = fixture(tmp_path)
    raw = json.loads(artifacts.read(source.report))
    error: type[ValueError]
    if mutation == "maximum_date":
        raw["parameters"]["execution"]["as_of"] = "9999-12-31"
        error = CalendarCoverageError
    else:
        raw["parameters"]["execution"]["start"] = "2026-01-10"
        error = ValueError
    forged = replace(source, report=artifacts.put(canonical_json(raw)))
    repository.runs[source.run_id] = forged
    before = set(artifacts.root.iterdir())
    runs = dict(repository.runs)
    with pytest.raises(error):
        compare(artifacts, repository, forged, index)
    assert set(artifacts.root.iterdir()) == before
    assert repository.runs == runs


def test_final_report_integrity_failure_prevents_metadata_save(tmp_path: Path) -> None:
    artifacts, repository, source, index = fixture(tmp_path)

    class MisreportingArtifacts(LocalArtifacts):
        def put(self, payload: bytes) -> ArtifactRef:
            ref = super().put(payload)
            return (
                replace(ref, size=ref.size + 1)
                if b'"strategy_index_price_comparison"' in payload
                else ref
            )

    before = dict(repository.runs)
    with pytest.raises(ValueError, match="integrity"):
        compare(MisreportingArtifacts(tmp_path), repository, source, index)
    assert repository.runs == before
