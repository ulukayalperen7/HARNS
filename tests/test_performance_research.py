"""Metrics are computed only from reproduced full ledgers, never trusted scalar claims."""

import json
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest

from harns.analytics.performance import PerformanceConfig
from harns.application.backtest_research import run_sma_backtest
from harns.application.macro_research import run_macro_backtest
from harns.application.macro_verification import load_macro_backtest
from harns.application.performance_research import run_performance
from harns.application.research import CompletedRun, replay_run
from harns.application.snapshots import canonical_json
from harns.data.bist_calendar import bist_calendar
from harns.storage.artifacts import LocalArtifacts
from tests.test_backtest_research import fixture as sma_fixture
from tests.test_macro_research import fixture as macro_fixture
from tests.test_research import MemoryResearch
from tests.test_sector_research import evaluate as sector_evaluate
from tests.test_sector_research import fixture as sector_fixture


def prepare(
    tmp_path: Path, stage: str, descriptive: bool = True
) -> tuple[LocalArtifacts, MemoryResearch, CompletedRun]:
    if stage == "A":
        store, repo, snapshot, sma = sma_fixture(tmp_path)
        source = run_sma_backtest(
            uuid4(),
            snapshot.snapshot_id,
            sma,
            store,
            repo,
            calendar=bist_calendar(),
            descriptive=descriptive,
        )
    elif stage == "B":
        store, repo, baseline, _, config = sector_fixture(tmp_path, descriptive=descriptive)
        source, _ = sector_evaluate(store, repo, baseline, config, descriptive=descriptive)
    else:
        store, repo, source, macro = macro_fixture(tmp_path, descriptive=descriptive)
        if stage == "D":
            source = run_macro_backtest(
                uuid4(),
                source.run_id,
                macro,
                store,
                repo,
                calendar=bist_calendar(),
                descriptive=descriptive,
            )
    return store, repo, source


@pytest.mark.parametrize("stage", ["A", "B", "C", "D"])
def test_all_supported_ledgers_reproduce_and_publish_metrics(tmp_path: Path, stage: str) -> None:
    store, repo, source = prepare(tmp_path, stage)
    original = store.read(source.report)
    config = PerformanceConfig(252, None)
    attempt = uuid4()
    run = run_performance(
        attempt, source.run_id, config, store, repo, calendar=bist_calendar(), descriptive=True
    )
    report = json.loads(store.read(run.report))
    baseline = json.loads(original)
    assert report["source_run"]["run_id"] == str(source.run_id)
    assert report["point_in_time_eligible"] is False
    assert report["periods"]["full"]["buy_and_hold"] is not None
    for name, period in report["periods"].items():
        if period["strategy"] is not None:
            assert (
                period["strategy"]["total_return"]
                == baseline["periods"][name]["strategy"]["total_return"]
            )
            assert (
                period["strategy"]["max_drawdown"]
                == baseline["periods"][name]["strategy"]["max_drawdown"]
            )
            assert period["strategy"]["session_sharpe"] is None
            assert period["strategy"]["sharpe_reason"] == "risk_free_not_supplied"
    assert (
        run_performance(
            attempt, source.run_id, config, store, repo, calendar=bist_calendar(), descriptive=True
        )
        == run
    )
    assert replay_run(run.run_id, store, repo) == report and store.read(source.report) == original
    with pytest.raises(ValueError, match="conflict"):
        run_performance(
            attempt,
            source.run_id,
            PerformanceConfig(252, Decimal(0)),
            store,
            repo,
            calendar=bist_calendar(),
            descriptive=True,
        )


def test_strict_source_preserves_blocked_metrics(tmp_path: Path) -> None:
    store, repo, source = prepare(tmp_path, "A", False)
    run = run_performance(
        uuid4(), source.run_id, PerformanceConfig(252, None), store, repo, calendar=bist_calendar()
    )
    report = json.loads(store.read(run.report))
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    assert all(p["strategy"] is None for p in report["periods"].values())


@pytest.mark.parametrize("stage", ["A", "D"])
def test_forged_source_results_are_rejected_before_metric_publication(
    tmp_path: Path, stage: str
) -> None:
    store, repo, source = prepare(tmp_path, stage)
    original = json.loads(store.read(source.report))
    original["periods"]["full"]["strategy"]["total_return"] = "999"
    repo.runs[source.run_id] = replace(source, report=store.put(canonical_json(original)))
    before = set(repo.runs)
    with pytest.raises(ValueError):
        run_performance(
            uuid4(),
            source.run_id,
            PerformanceConfig(252, None),
            store,
            repo,
            calendar=bist_calendar(),
            descriptive=True,
        )
    assert set(repo.runs) == before


def test_macro_loader_rejects_mode_mismatch(tmp_path: Path) -> None:
    store, repo, source = prepare(tmp_path, "D")
    with pytest.raises(ValueError):
        load_macro_backtest(source.run_id, store, repo, calendar=bist_calendar())
