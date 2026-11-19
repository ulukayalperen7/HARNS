"""Stored diagnostics require exact read-only performance/source reproduction."""

import importlib.util
import json
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import pytest

from harns.analytics.performance import PerformanceConfig
from harns.analytics.stability import StabilityConfig
from harns.application.performance_research import run_performance
from harns.application.research import CompletedRun, replay_run
from harns.application.snapshots import canonical_json
from harns.application.stability_research import run_stability
from harns.data.bist_calendar import bist_calendar
from harns.storage.artifacts import LocalArtifacts
from tests.test_performance_research import prepare
from tests.test_research import MemoryResearch


def performance(
    tmp_path: Path, stage: str = "A", descriptive: bool = True
) -> tuple[LocalArtifacts, MemoryResearch, CompletedRun]:
    store, repo, baseline = prepare(tmp_path, stage, descriptive)
    source = run_performance(
        uuid4(),
        baseline.run_id,
        PerformanceConfig(252, None),
        store,
        repo,
        calendar=bist_calendar(),
        descriptive=descriptive,
    )
    return store, repo, source


@pytest.mark.parametrize("stage", ["A", "B", "C", "D"])
def test_shared_performance_loader_is_read_only(tmp_path: Path, stage: str) -> None:
    assert importlib.util.find_spec("harns.application.performance_verification") is not None
    from harns.application.performance_verification import load_performance

    store, repo, source = performance(tmp_path, stage)
    before_runs = set(repo.runs)
    before_files = set(tmp_path.rglob("*"))
    loaded, report = load_performance(
        source.run_id, store, repo, calendar=bist_calendar(), descriptive=True
    )
    assert loaded == source and report == json.loads(store.read(source.report))
    assert set(repo.runs) == before_runs and set(tmp_path.rglob("*")) == before_files
    with pytest.raises(ValueError, match="mode"):
        load_performance(source.run_id, store, repo, calendar=bist_calendar(), descriptive=False)
    assert set(repo.runs) == before_runs and set(tmp_path.rglob("*")) == before_files


@pytest.mark.parametrize("stage", ["A", "B", "C", "D"])
def test_reproduced_sources_retry_and_read_only_source_chain(tmp_path: Path, stage: str) -> None:
    store, repo, source = performance(tmp_path, stage)
    original = store.read(source.report)
    before = set(repo.runs)
    attempt = uuid4()
    config = StabilityConfig(1, 2)
    run = run_stability(
        attempt, source.run_id, config, store, repo, calendar=bist_calendar(), descriptive=True
    )
    report = json.loads(store.read(run.report))
    assert set(repo.runs) == before | {run.run_id}
    assert report["source_run"]["run_id"] == str(source.run_id)
    assert report["point_in_time_eligible"] is False
    assert report["periods"]["full"]["stability"]["buy_and_hold"] is not None
    assert report["parameters"] == {"max_lag": 1, "lookback": 2}
    assert (
        run_stability(
            attempt, source.run_id, config, store, repo, calendar=bist_calendar(), descriptive=True
        )
        == run
    )
    assert replay_run(run.run_id, store, repo) == report
    assert store.read(source.report) == original
    assert report["assessment"] == json.loads(original)["assessment"]
    with pytest.raises(ValueError, match="conflict"):
        run_stability(
            attempt,
            source.run_id,
            StabilityConfig(0, 2),
            store,
            repo,
            calendar=bist_calendar(),
            descriptive=True,
        )


def test_strict_blocked_strategy_stays_unavailable(tmp_path: Path) -> None:
    store, repo, source = performance(tmp_path, descriptive=False)
    result = run_stability(
        uuid4(), source.run_id, StabilityConfig(1, 2), store, repo, calendar=bist_calendar()
    )
    report = json.loads(store.read(result.report))
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    for period in report["periods"].values():
        assert period["stability"]["strategy"] is None
        assert period["stability"]["paired_difference"] is None
        assert period["stability"]["conditions"] == []


@pytest.mark.parametrize(
    "mutation", ["scalar", "returns", "version", "snapshots", "identity", "mode"]
)
def test_forged_performance_rejected_before_publication(tmp_path: Path, mutation: str) -> None:
    store, repo, source = performance(tmp_path)
    raw = json.loads(store.read(source.report))
    if mutation == "scalar":
        raw["periods"]["full"]["strategy"]["total_return"] = "99"
    elif mutation == "returns":
        raw["periods"]["full"]["strategy"]["session_returns"][0] = ".9"
    elif mutation == "version":
        raw["workflow_version"] = "999"
    elif mutation == "snapshots":
        raw["snapshot_ids"] = []
    elif mutation == "mode":
        raw["mode"] = "strict"
    if mutation == "identity":
        repo.runs[source.run_id] = replace(source, run_id=uuid4())
    else:
        repo.runs[source.run_id] = replace(source, report=store.put(canonical_json(raw)))
    before_runs = set(repo.runs)
    before_files = set(tmp_path.rglob("*"))
    with pytest.raises(ValueError):
        run_stability(
            uuid4(),
            source.run_id,
            StabilityConfig(1, 2),
            store,
            repo,
            calendar=bist_calendar(),
            descriptive=True,
        )
    assert set(repo.runs) == before_runs and set(tmp_path.rglob("*")) == before_files


def test_source_size_bound_precedes_read(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    store, repo, source = performance(tmp_path)
    repo.runs[source.run_id] = replace(
        source, report=replace(source.report, size=16 * 1024 * 1024 + 1)
    )

    def forbidden(*args: object) -> bytes:
        pytest.fail("oversized source read")

    monkeypatch.setattr(store, "read", forbidden)
    with pytest.raises(ValueError, match="size"):
        run_stability(
            uuid4(),
            source.run_id,
            StabilityConfig(1, 2),
            store,
            repo,
            calendar=bist_calendar(),
            descriptive=True,
        )
