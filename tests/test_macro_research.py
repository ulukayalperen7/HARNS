"""Stored D filters only C entries and pins decision-time macro evidence."""

import json
from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import ROUND_UP, Decimal, Inexact, localcontext
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import pytest

from harns.analytics.macro_filter import MacroEntryConfig
from harns.application.fundamental_research import run_fundamental_backtest
from harns.application.fundamental_verification import load_fundamental_backtest
from harns.application.inflation import import_cbrt_cpi
from harns.application.inflation_context import InflationContextConfig, build_inflation_context
from harns.application.macro import import_cbrt_fx
from harns.application.macro_bundle import build_macro_bundle
from harns.application.macro_context import MacroContextConfig, build_macro_context
from harns.application.macro_research import (
    MacroBacktestConfig,
    MacroBundleBinding,
    run_macro_backtest,
)
from harns.application.policy_context import PolicyContextConfig, build_policy_context
from harns.application.research import CompletedRun, replay_run
from harns.application.snapshots import ArtifactRef, canonical_json
from harns.data.bist_calendar import bist_calendar
from harns.storage.artifacts import LocalArtifacts
from tests.test_cbrt import bulletin
from tests.test_fundamental_research import fixture as fundamental_fixture
from tests.test_inflation import cpi
from tests.test_policy_context import sources
from tests.test_research import MemoryResearch


def bundle(
    store: LocalArtifacts,
    day: date,
    *,
    descriptive: bool = True,
    shift: int = 0,
    fx_age: int = 3,
    cpi_age: int = 45,
    start: date = date(2025, 1, 1),
    has_cpi: bool = True,
    cpi_yoy: str = "9.13",
) -> ArtifactRef:
    cutoff = datetime.combine(day, time(18, 10), ZoneInfo("Europe/Istanbul")) + timedelta(
        seconds=shift
    )
    payload = (
        bulletin()
        .replace(b"10.09.2026", day.strftime("%d.%m.%Y").encode())
        .replace(b"09/10/2026", day.strftime("%m/%d/%Y").encode())
    )
    fx_import = import_cbrt_fx(payload, day, datetime(2026, 11, 19, tzinfo=UTC), store)
    fx = build_macro_context(
        canonical_json(
            {"schema_version": "1", "manifests": [fx_import.to_dict()], "unavailable": []}
        ),
        MacroContextConfig(start, cutoff, time(16, 30) if descriptive else None),
        store,
        descriptive=descriptive,
    )
    policy = build_policy_context(
        sources(store),
        PolicyContextConfig(start, cutoff, time(9) if descriptive else None),
        store,
        descriptive=descriptive,
    )
    imported = import_cbrt_cpi(
        cpi(f"<tr><td>12-2025</td><td>{cpi_yoy}</td><td>0.42</td></tr>"),
        datetime(2026, 11, 19, tzinfo=UTC),
        store,
    )
    inflation = build_inflation_context(
        canonical_json(
            {
                "schema_version": "1",
                "manifest": imported.to_dict(),
                "availability": [
                    {
                        "observation_month": "2025-12-01",
                        "assumed_available_at": "2026-01-02T10:00:00+03:00",
                    }
                ]
                if has_cpi
                else [],
            }
        ),
        InflationContextConfig(start, cutoff, cpi_age),
        store,
        descriptive=descriptive,
    )
    return build_macro_bundle(fx.report, policy.report, inflation.report, fx_age, store).report


def fixture(
    tmp_path: Path, *, descriptive: bool = True, no_entries: bool = False
) -> tuple[LocalArtifacts, MemoryResearch, CompletedRun, MacroBacktestConfig]:
    store, repo, baseline, config = fundamental_fixture(
        tmp_path, descriptive=descriptive, no_entries=no_entries
    )
    source = run_fundamental_backtest(
        uuid4(),
        baseline.run_id,
        config,
        store,
        repo,
        calendar=bist_calendar(),
        descriptive=descriptive,
    )
    bindings = tuple(
        MacroBundleBinding(
            date(2026, 1, day), bundle(store, date(2026, 1, day), descriptive=descriptive)
        )
        for day in (7, 9, 16, 23)
    )
    return (
        store,
        repo,
        source,
        MacroBacktestConfig(
            MacroEntryConfig(Decimal(".10"), Decimal(20), Decimal(5), Decimal(20)), bindings
        ),
    )


def evaluate(
    store: LocalArtifacts,
    repo: MemoryResearch,
    source: CompletedRun,
    config: MacroBacktestConfig,
    *,
    descriptive: bool = True,
    attempt: UUID | None = None,
) -> tuple[CompletedRun, dict[str, Any]]:
    run = run_macro_backtest(
        attempt or uuid4(),
        source.run_id,
        config,
        store,
        repo,
        calendar=bist_calendar(),
        descriptive=descriptive,
    )
    return run, json.loads(store.read(run.report))


def test_all_pass_preserves_c_fills_and_read_only_source_chain(tmp_path: Path) -> None:
    store, repo, source, config = fixture(tmp_path)
    original = store.read(source.report)
    baseline = json.loads(original)
    before = set(repo.runs)
    run, report = evaluate(store, repo, source, config)
    assert report["analytical_state"] == "INVESTIGATE" and set(repo.runs) - before == {run.run_id}
    assert store.read(source.report) == original
    for name, period in report["periods"].items():
        assert period["strategy"]["fills"] == baseline["periods"][name]["strategy"]["fills"]
        assert Decimal(period["macro_minus_fundamental_return"]) == 0


def test_macro_fail_filters_entries_but_preserves_exits(tmp_path: Path) -> None:
    store, repo, source, config = fixture(tmp_path)
    _, report = evaluate(
        store,
        repo,
        source,
        replace(config, entry=replace(config.entry, max_cbrt_percent=Decimal(9))),
    )
    assert report["analytical_state"] == "INVESTIGATE"
    assert report["periods"]["full"]["entry_counts"] == {
        "fundamental": 2,
        "pass": 0,
        "fail": 2,
        "unknown": 0,
    }
    assert report["periods"]["full"]["strategy"]["fills"] == []
    assert all(signal["exit"] for signal in report["periods"]["full"]["filtered_signals"])


def test_missing_binding_blocks_partial_available_evaluation(tmp_path: Path) -> None:
    store, repo, source, config = fixture(tmp_path)
    config = replace(
        config, bundles=tuple(item for item in config.bundles if item.session_date.day != 7)
    )
    _, report = evaluate(store, repo, source, config)
    assert report["periods"]["full"]["strategy"] is None
    assert report["periods"]["full"]["entry_counts"] == {
        "fundamental": 2,
        "pass": 1,
        "fail": 0,
        "unknown": 1,
    }
    assert report["periods"]["out_of_sample"]["strategy"]["status"] == "complete"


@pytest.mark.parametrize("bound", [True, False])
def test_zero_c_entries_still_require_end_window_macro_readiness(
    tmp_path: Path, bound: bool
) -> None:
    store, repo, source, config = fixture(tmp_path, no_entries=True)
    if not bound:
        config = replace(config, bundles=())
    _, report = evaluate(store, repo, source, config)
    assert (report["analytical_state"] == "INVESTIGATE") == bound
    assert all((p["strategy"] is not None) == bound for p in report["periods"].values())


@pytest.mark.parametrize(
    "case", ["future", "mode", "fx_age", "cpi_age", "window", "off_session", "duplicate"]
)
def test_inconsistent_bindings_are_rejected(tmp_path: Path, case: str) -> None:
    store, repo, source, config = fixture(tmp_path)
    day = date(2026, 1, 16)
    if case == "duplicate":
        with pytest.raises(ValueError):
            replace(config, bundles=config.bundles * 2)
        return
    replacement = MacroBundleBinding(
        date(2026, 1, 17) if case == "off_session" else day,
        bundle(
            store,
            day,
            shift=1 if case == "future" else 0,
            descriptive=case != "mode",
            fx_age=4 if case == "fx_age" else 3,
            cpi_age=46 if case == "cpi_age" else 45,
            start=date(2025, 2, 1) if case == "window" else date(2025, 1, 1),
        ),
    )
    config = replace(
        config,
        bundles=tuple(item for item in config.bundles if item.session_date != day) + (replacement,),
    )
    with pytest.raises(ValueError):
        evaluate(store, repo, source, config)


def test_strict_source_blocks_all_d_measurements(tmp_path: Path) -> None:
    store, repo, source, config = fixture(tmp_path, descriptive=False)
    _, report = evaluate(store, repo, source, config, descriptive=False)
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    assert all(p["strategy"] is None for p in report["periods"].values())


def test_forged_c_report_or_macro_bundle_cannot_publish(tmp_path: Path) -> None:
    store, repo, source, config = fixture(tmp_path)
    report = json.loads(store.read(source.report))
    report["periods"]["full"]["strategy"]["total_return"] = "999"
    repo.runs[source.run_id] = replace(source, report=store.put(canonical_json(report)))
    before = dict(repo.runs)
    with pytest.raises(ValueError):
        evaluate(store, repo, source, config)
    assert repo.runs == before


def test_retry_replay_and_hostile_arithmetic_context(tmp_path: Path) -> None:
    store, repo, source, config = fixture(tmp_path)
    attempt = uuid4()
    run, report = evaluate(store, repo, source, config, attempt=attempt)
    with localcontext() as context:
        context.prec, context.rounding = 2, ROUND_UP
        context.traps[Inexact] = True
        assert evaluate(store, repo, source, config, attempt=attempt)[0] == run
    assert replay_run(run.run_id, store, repo) == report
    with pytest.raises(ValueError):
        evaluate(
            store,
            repo,
            source,
            replace(config, entry=replace(config.entry, max_cbrt_percent=Decimal(21))),
            attempt=attempt,
        )


def test_c_loader_mode_and_snapshot_refs_are_verified(tmp_path: Path) -> None:
    store, repo, source, _ = fixture(tmp_path)
    with pytest.raises(ValueError):
        load_fundamental_backtest(source.run_id, store, repo, calendar=bist_calendar())
    repo.runs[source.run_id] = replace(source, snapshot_ids=tuple(reversed(source.snapshot_ids)))
    with pytest.raises(ValueError):
        load_fundamental_backtest(
            source.run_id, store, repo, calendar=bist_calendar(), descriptive=True
        )


def test_incomplete_bound_bundle_is_unknown_not_a_partial_macro_pass(tmp_path: Path) -> None:
    store, repo, source, config = fixture(tmp_path)
    day = date(2026, 1, 7)
    replacement = MacroBundleBinding(day, bundle(store, day, has_cpi=False))
    config = replace(
        config,
        bundles=tuple(item for item in config.bundles if item.session_date != day) + (replacement,),
    )
    _, report = evaluate(store, repo, source, config)
    full = report["periods"]["full"]
    assert full["strategy"] is None and full["entry_counts"]["unknown"] == 1
    assert (
        full["entry_decisions"][0]["decision"]["reason"] == "required_macro_component_unavailable"
    )


def test_later_valid_macro_values_do_not_change_research_measurements(tmp_path: Path) -> None:
    store, repo, source, config = fixture(tmp_path)
    _, before = evaluate(store, repo, source, config)
    day = date(2026, 1, 16)
    replacement = MacroBundleBinding(day, bundle(store, day, cpi_yoy="30"))
    changed = replace(
        config,
        bundles=tuple(item for item in config.bundles if item.session_date != day) + (replacement,),
    )
    _, after = evaluate(store, repo, source, changed)
    assert before["periods"]["research"] == after["periods"]["research"]
    assert (
        before["periods"]["out_of_sample"]["strategy"]["fills"]
        != after["periods"]["out_of_sample"]["strategy"]["fills"]
    )


def test_forged_macro_bundle_is_rejected_before_publication(tmp_path: Path) -> None:
    store, repo, source, config = fixture(tmp_path)
    first = config.bundles[0]
    packet = json.loads(store.read(first.bundle_ref))
    packet["components"]["CPI"]["value"]["year_to_year_percent"] = "999"
    forged = replace(first, bundle_ref=store.put(canonical_json(packet)))
    before = dict(repo.runs)
    with pytest.raises(ValueError):
        evaluate(store, repo, source, replace(config, bundles=(forged, *config.bundles[1:])))
    assert repo.runs == before
