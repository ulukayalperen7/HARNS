"""Strategy B changes entry admission while preserving reproduced technical exits."""

import json
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import ROUND_UP, Decimal, DefaultContext, Inexact, localcontext
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest

from harns.analytics.sector_filter import SectorEntryConfig
from harns.application.backtest_research import run_sma_backtest
from harns.application.backtest_verification import load_sma_backtest
from harns.application.course_cohort import publish_course_cohort
from harns.application.research import CompletedRun, replay_run
from harns.application.sector_research import PeerBinding, SectorBacktestConfig, run_sector_backtest
from harns.application.snapshots import ArtifactRef, SnapshotManifest, canonical_json
from harns.data.bist_calendar import bist_calendar
from harns.domain.course_cohort import course_cohort
from harns.storage.artifacts import ArtifactError, LocalArtifacts
from harns.storage.prices import decode_prices, encode_prices
from tests.test_backtest_research import fixture as stock_fixture
from tests.test_research import MemoryResearch


def fixture(
    tmp_path: Path,
    *,
    descriptive: bool = True,
    target_code: str = "EREGL",
    missing_target: date | None = None,
) -> tuple[LocalArtifacts, MemoryResearch, CompletedRun, SnapshotManifest, SectorBacktestConfig]:
    artifacts, repository, stock, sma = stock_fixture(tmp_path)
    assert stock.prices is not None
    bars = tuple(
        bar
        for bar in decode_prices(artifacts.read(stock.prices))
        if bar.session_date != missing_target
    )
    stock = replace(
        stock,
        symbol=target_code + ".IS",
        prices=artifacts.put(encode_prices(bars)),
        row_count=len(bars),
    )
    repository.records[stock.snapshot_id] = stock
    source = run_sma_backtest(
        uuid4(),
        stock.snapshot_id,
        sma,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=descriptive,
    )
    identity = uuid4()
    peer_bars = tuple(
        replace(
            bar,
            instrument_id=identity,
            open=Decimal(
                140
                if bar.session_date == date(2026, 1, 7)
                else 400
                if bar.session_date == date(2026, 1, 16)
                else 100
            ),
            high=Decimal(
                140
                if bar.session_date == date(2026, 1, 7)
                else 400
                if bar.session_date == date(2026, 1, 16)
                else 100
            ),
            low=Decimal(
                140
                if bar.session_date == date(2026, 1, 7)
                else 400
                if bar.session_date == date(2026, 1, 16)
                else 100
            ),
            close=Decimal(
                140
                if bar.session_date == date(2026, 1, 7)
                else 400
                if bar.session_date == date(2026, 1, 16)
                else 100
            ),
        )
        for bar in bars
    )
    peer = replace(
        stock,
        snapshot_id=uuid4(),
        attempt_id=uuid4(),
        instrument_id=identity,
        symbol="KRDMD.IS",
        prices=artifacts.put(encode_prices(peer_bars)),
    )
    repository.records[peer.snapshot_id] = peer
    cohort_ref = publish_course_cohort(
        course_cohort(date(2026, 1, 2), date(2026, 1, 23), datetime(2026, 11, 19, tzinfo=UTC)),
        artifacts,
    )
    config = SectorBacktestConfig(
        cohort_ref,
        target_code,
        () if target_code == "ASELS" else (PeerBinding("KRDMD", peer.snapshot_id),),
        SectorEntryConfig(2, Decimal("0.05")),
    )
    return artifacts, repository, source, peer, config


def evaluate(
    artifacts: LocalArtifacts,
    repository: MemoryResearch,
    source: CompletedRun,
    config: SectorBacktestConfig,
    *,
    descriptive: bool = True,
    attempt: UUID | None = None,
) -> tuple[CompletedRun, dict[str, Any]]:
    run = run_sector_backtest(
        attempt or uuid4(),
        source.run_id,
        config,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=descriptive,
    )
    return run, json.loads(artifacts.read(run.report))


def test_all_entries_pass_preserves_a_fills_and_only_final_publication_writes(
    tmp_path: Path,
) -> None:
    artifacts, repository, source, peer, config = fixture(tmp_path)
    original = artifacts.read(source.report)
    baseline = json.loads(original)

    class OneWrite(MemoryResearch):
        writes = 0

        def save_run(self, record: CompletedRun) -> CompletedRun:
            self.writes += 1
            assert record.attempt_id != source.attempt_id
            return super().save_run(record)

    tracking = OneWrite()
    tracking.records, tracking.runs = repository.records, repository.runs
    run, report = evaluate(artifacts, tracking, source, config)
    assert tracking.writes == 1 and artifacts.read(source.report) == original
    assert run.snapshot_ids == (source.snapshot_ids[0], peer.snapshot_id)
    assert report["analytical_state"] == "INVESTIGATE"
    for name, period in report["periods"].items():
        assert period["strategy"]["fills"] == baseline["periods"][name]["strategy"]["fills"]
        assert Decimal(period["sector_minus_technical_return"]) == 0
        assert period["entry_counts"]["pass"] == len(period["entry_decisions"])
        assert "fills" not in period["technical_baseline"]
        assert "equity" not in period["buy_and_hold"]
    assert report["periods"]["full"]["entry_decisions"][0]["lag_gap"] == "-0.2"
    assert report["cohort"]["historical_aliases_verified"] is False
    assert report["cohort"]["historical_membership_verified"] is False
    assert report["source_run"]["report"]["digest"] == source.report.digest


def test_failed_entries_are_suppressed_but_all_technical_exits_remain(tmp_path: Path) -> None:
    artifacts, repository, source, peer, config = fixture(tmp_path)
    assert peer.prices is not None
    bars = tuple(
        replace(bar, open=Decimal(100), high=Decimal(100), low=Decimal(100), close=Decimal(100))
        for bar in decode_prices(artifacts.read(peer.prices))
    )
    repository.records[peer.snapshot_id] = replace(peer, prices=artifacts.put(encode_prices(bars)))
    _, report = evaluate(artifacts, repository, source, config)
    full = report["periods"]["full"]
    assert full["strategy"]["fills"] == [] and Decimal(full["strategy"]["total_return"]) == 0
    assert full["entry_counts"] == {"technical": 2, "pass": 0, "fail": 2, "unknown": 0}
    assert [signal["session_date"] for signal in full["filtered_signals"]] == [
        "2026-01-12",
        "2026-01-22",
    ]
    assert all(signal["exit"] for signal in full["filtered_signals"])
    assert len(full["strategy"]["skipped_orders"]) == 2


def test_partial_unknown_suppresses_only_unknown_entry_and_wholly_unknown_blocks(
    tmp_path: Path,
) -> None:
    artifacts, repository, source, peer, config = fixture(tmp_path)
    assert peer.prices is not None
    bars = tuple(
        bar
        for bar in decode_prices(artifacts.read(peer.prices))
        if bar.session_date != date(2026, 1, 6)
    )
    repository.records[peer.snapshot_id] = replace(
        peer, prices=artifacts.put(encode_prices(bars)), row_count=len(bars)
    )
    _, report = evaluate(artifacts, repository, source, config)
    full = report["periods"]["full"]
    assert full["entry_counts"] == {"technical": 2, "pass": 1, "fail": 0, "unknown": 1}
    assert full["entry_decisions"][0]["reason"] == "missing_peer_history"
    assert full["strategy"]["status"] == "complete"
    assert full["strategy"]["fills"][0]["session_date"] == "2026-01-19"
    assert report["periods"]["research"]["strategy"] is None
    assert "required_entry_evidence_unavailable" in report["periods"]["research"]["blocked_reasons"]
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"


def test_missing_target_execution_session_is_incomplete_not_zero(tmp_path: Path) -> None:
    artifacts, repository, source, _, config = fixture(tmp_path, missing_target=date(2026, 1, 9))
    _, report = evaluate(artifacts, repository, source, config)
    full = report["periods"]["full"]
    assert full["strategy"] is None
    assert "missing_execution_sessions" in full["blocked_reasons"]
    assert full["technical_baseline"]["status"] == "incomplete"
    baseline = json.loads(artifacts.read(source.report))
    assert baseline["periods"]["full"]["strategy"]["missing_sessions"] == ["2026-01-09"]


def test_empty_within_cohort_group_blocks_metrics(tmp_path: Path) -> None:
    artifacts, repository, source, _, config = fixture(tmp_path, target_code="ASELS")
    _, report = evaluate(artifacts, repository, source, config)
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    assert all(period["strategy"] is None for period in report["periods"].values())
    assert all(
        "no_within_cohort_peer" in period["blocked_reasons"]
        for period in report["periods"].values()
    )


@pytest.mark.parametrize(
    "case", ["missing", "wrong_group", "self", "target_alias", "peer_alias", "same_instrument"]
)
def test_bad_binding_or_identity_rejected(tmp_path: Path, case: str) -> None:
    artifacts, repository, source, peer, config = fixture(tmp_path)
    if case == "missing":
        config = replace(config, peers=())
    elif case == "wrong_group":
        config = replace(config, peers=(PeerBinding("TUPRS", peer.snapshot_id),))
    elif case == "self":
        config = replace(config, peers=(PeerBinding("KRDMD", source.snapshot_ids[0]),))
    elif case == "target_alias":
        config = replace(
            config, target_code="KRDMD", peers=(PeerBinding("EREGL", peer.snapshot_id),)
        )
    elif case == "peer_alias":
        repository.records[peer.snapshot_id] = replace(peer, symbol="OTHER.IS")
    else:
        stock = repository.records[source.snapshot_ids[0]]
        repository.records[peer.snapshot_id] = replace(peer, instrument_id=stock.instrument_id)
    with pytest.raises(ValueError):
        evaluate(artifacts, repository, source, config)


def test_duplicate_bindings_and_uncovered_course_interval_rejected(tmp_path: Path) -> None:
    artifacts, repository, source, peer, config = fixture(tmp_path)
    for bindings in (
        (PeerBinding("KRDMD", peer.snapshot_id), PeerBinding("KRDMD", uuid4())),
        (PeerBinding("KRDMD", peer.snapshot_id), PeerBinding("TUPRS", peer.snapshot_id)),
    ):
        with pytest.raises(ValueError):
            replace(config, peers=bindings)
    short_ref = publish_course_cohort(
        course_cohort(date(2026, 1, 8), date(2026, 1, 23), datetime(2026, 11, 19, tzinfo=UTC)),
        artifacts,
    )
    with pytest.raises(ValueError, match="cover"):
        evaluate(artifacts, repository, source, replace(config, cohort_ref=short_ref))


def test_strict_suppresses_unverified_measurements_and_mode_mismatch_rejects(
    tmp_path: Path,
) -> None:
    artifacts, repository, source, _, config = fixture(tmp_path, descriptive=False)
    _, report = evaluate(artifacts, repository, source, config, descriptive=False)
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    assert all(period["strategy"] is None for period in report["periods"].values())
    with pytest.raises(ValueError, match="mode"):
        evaluate(artifacts, repository, source, config, descriptive=True)


def test_future_valid_peer_changes_do_not_change_research_measurements(tmp_path: Path) -> None:
    artifacts, repository, source, peer, config = fixture(tmp_path)
    _, before = evaluate(artifacts, repository, source, config)
    assert peer.prices is not None
    bars = tuple(
        replace(bar, open=Decimal(100), high=Decimal(100), low=Decimal(100), close=Decimal(100))
        if bar.session_date >= date(2026, 1, 12)
        else bar
        for bar in decode_prices(artifacts.read(peer.prices))
    )
    repository.records[peer.snapshot_id] = replace(peer, prices=artifacts.put(encode_prices(bars)))
    _, after = evaluate(artifacts, repository, source, config)
    assert before["periods"]["research"] == after["periods"]["research"]
    assert before["periods"]["full"]["strategy"] != after["periods"]["full"]["strategy"]


def test_retry_conflict_integrity_and_stored_replay(tmp_path: Path) -> None:
    artifacts, repository, source, peer, config = fixture(tmp_path)
    attempt = uuid4()
    run, report = evaluate(artifacts, repository, source, config, attempt=attempt)
    assert evaluate(artifacts, repository, source, config, attempt=attempt)[0] == run
    with pytest.raises(ValueError, match="conflict"):
        evaluate(
            artifacts,
            repository,
            source,
            replace(config, entry=SectorEntryConfig(2, Decimal("0.06"))),
            attempt=attempt,
        )
    assert report["peer_snapshots"][0]["fingerprint"] == peer.fingerprint
    assert (
        json.loads(artifacts.read(ArtifactRef(**report["config_artifact"]))) == report["parameters"]
    )
    assert peer.prices is not None
    (tmp_path / peer.prices.key).unlink()
    assert replay_run(run.run_id, artifacts, repository) == report
    with pytest.raises(ArtifactError):
        evaluate(artifacts, repository, source, config)


def test_forged_source_evidence_is_rejected_without_publication(tmp_path: Path) -> None:
    artifacts, repository, source, _, config = fixture(tmp_path)
    document = json.loads(artifacts.read(source.report))
    document["periods"]["full"]["strategy"]["total_return"] = "123"
    repository.runs[source.run_id] = replace(source, report=artifacts.put(canonical_json(document)))
    before = dict(repository.runs)
    with pytest.raises(ValueError):
        evaluate(artifacts, repository, source, config)
    assert repository.runs == before


def test_ambient_and_default_context_changes_preserve_retained_result(tmp_path: Path) -> None:
    artifacts, repository, source, _, config = fixture(tmp_path)
    attempt = uuid4()
    run, _ = evaluate(artifacts, repository, source, config, attempt=attempt)
    saved = DefaultContext.copy()
    try:
        DefaultContext.prec, DefaultContext.rounding, DefaultContext.Emax = 2, ROUND_UP, 1
        DefaultContext.clear_traps()
        with localcontext() as context:
            context.prec, context.rounding, context.Emax = 2, ROUND_UP, 1
            context.traps[Inexact] = True
            assert evaluate(artifacts, repository, source, config, attempt=attempt)[0] == run
    finally:
        DefaultContext.prec, DefaultContext.rounding, DefaultContext.Emax = (
            saved.prec,
            saved.rounding,
            saved.Emax,
        )
        DefaultContext.traps = saved.traps


def test_requested_peer_binding_cannot_resolve_to_another_snapshot_identity(tmp_path: Path) -> None:
    artifacts, repository, source, peer, config = fixture(tmp_path)
    repository.records[peer.snapshot_id] = replace(peer, snapshot_id=uuid4())
    with pytest.raises(ValueError, match="identity"):
        evaluate(artifacts, repository, source, config)


def test_unready_source_blocks_sector_measurements(tmp_path: Path) -> None:
    artifacts, repository, source, _, config = fixture(tmp_path)
    _, _, sma = load_sma_backtest(
        source.run_id, artifacts, repository, calendar=bist_calendar(), descriptive=True
    )
    no_signal = run_sma_backtest(
        uuid4(),
        source.snapshot_ids[0],
        replace(sma, fast_period=20, slow_period=50),
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    _, report = evaluate(artifacts, repository, no_signal, config)
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    for period in report["periods"].values():
        assert "no_ready_sma_comparison_in_window" in period["blocked_reasons"]
        assert period["strategy"] is None
        assert period["entry_decisions"] is None


def test_no_technical_entries_is_a_valid_no_signal_evaluation(tmp_path: Path) -> None:
    artifacts, repository, source, _, config = fixture(tmp_path)
    _, _, sma = load_sma_backtest(
        source.run_id, artifacts, repository, calendar=bist_calendar(), descriptive=True
    )
    stock = repository.get_snapshot(source.snapshot_ids[0])
    assert stock.prices is not None
    bars = tuple(
        replace(bar, open=Decimal(10), high=Decimal(10), low=Decimal(10), close=Decimal(10))
        for bar in decode_prices(artifacts.read(stock.prices))
    )
    stock = replace(
        stock, snapshot_id=uuid4(), attempt_id=uuid4(), prices=artifacts.put(encode_prices(bars))
    )
    repository.records[stock.snapshot_id] = stock
    no_signal = run_sma_backtest(
        uuid4(),
        stock.snapshot_id,
        sma,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    _, report = evaluate(artifacts, repository, no_signal, config)
    assert report["analytical_state"] == "INVESTIGATE"
    for period in report["periods"].values():
        assert period["entry_decisions"] == []
        assert period["entry_counts"] == {"technical": 0, "pass": 0, "fail": 0, "unknown": 0}
        assert period["strategy"]["status"] == "complete"
        assert Decimal(period["strategy"]["total_return"]) == 0


@pytest.mark.parametrize(
    "field,value",
    [("currency", "USD"), ("price_unit", "index-points"), ("basis", "other"), ("venue", "XOTHER")],
)
def test_incompatible_peer_semantics_block_measurements(
    tmp_path: Path, field: str, value: str
) -> None:
    artifacts, repository, source, peer, config = fixture(tmp_path)
    details = json.loads(peer.details_json)
    details[field] = value
    repository.records[peer.snapshot_id] = replace(
        peer, details_json=canonical_json(details).decode()
    )
    _, report = evaluate(artifacts, repository, source, config)
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    assert all(
        period["strategy"] is None and period["entry_decisions"] is None
        for period in report["periods"].values()
    )


def test_peer_binding_order_is_canonical_in_configuration(tmp_path: Path) -> None:
    _, _, _, _, config = fixture(tmp_path)
    first, second = PeerBinding("BIMAS", uuid4()), PeerBinding("MGROS", uuid4())
    assert replace(config, target_code="EREGL", peers=(second, first)) == replace(
        config, target_code="EREGL", peers=(first, second)
    )


def test_exact_declared_peer_code_alias_is_supported(tmp_path: Path) -> None:
    artifacts, repository, source, peer, config = fixture(tmp_path)
    repository.records[peer.snapshot_id] = replace(peer, symbol="KRDMD")
    _, report = evaluate(artifacts, repository, source, config)
    assert report["analytical_state"] == "INVESTIGATE"
    assert report["cohort"]["historical_aliases_verified"] is False
