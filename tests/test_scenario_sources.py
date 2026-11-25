"""Retained scenario admission must reproduce original parameters and source bytes."""

import importlib.util
import json
import shutil
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from experiments.acceptance.reports import strict_status
from harns.analytics.catchup import CatchUpConfig
from harns.analytics.indicators import IndicatorConfig
from harns.analytics.trend import TrendConfig
from harns.application.disclosure_research import run_disclosure_reaction
from harns.application.fx_stock_research import run_fx_stock_relationship
from harns.application.research import run_catchup
from harns.application.snapshots import canonical_json
from harns.application.technical_event_research import run_technical_events
from harns.application.weekday_research import run_weekday
from harns.data.bist_calendar import bist_calendar
from harns.storage.sqlite_research import SQLiteResearchStore
from tests.test_disclosure_issuer import binding
from tests.test_disclosure_research import inputs as disclosure_inputs
from tests.test_fx_stock_research import inputs as fx_inputs
from tests.test_research import inputs as catchup_inputs
from tests.test_technical_event_research import config as technical_config
from tests.test_weekday_research import inputs as weekday_inputs

KINDS = ("catch-up", "weekday", "technical-events", "disclosure-reaction", "fx-stock")


def test_strict_status_reproduces_all_four_blocks_without_publishing(tmp_path: Path) -> None:
    workspace = tmp_path / "restored"
    workspace.mkdir()
    repository = SQLiteResearchStore(workspace / "harns.sqlite")
    repository.migrate()
    rows = []
    for role, kind in enumerate(KINDS[:4], start=1):
        store, memory, run, _ = source(tmp_path / kind, kind, descriptive=False)
        shutil.copytree(store.root, workspace / "artifacts", dirs_exist_ok=True)
        for snapshot in memory.records.values():
            repository.publish(snapshot)
        repository.save_run(run)
        rows.append({"scenario": role, "run_id": str(run.run_id)})
    selection = tmp_path / "selections" / "strict"
    selection.mkdir(parents=True)
    (selection / "index.json").write_bytes(canonical_json({"scenario_runs": rows}))
    before = (workspace / "harns.sqlite").read_bytes()
    artifacts = sorted((workspace / "artifacts").iterdir())
    statuses = strict_status(workspace, selection.parent)
    assert [row["scenario"] for row in statuses] == list(KINDS[:4])
    assert all(not row["measurements_available"] and row["blocked_reasons"] for row in statuses)
    assert (workspace / "harns.sqlite").read_bytes() == before
    assert sorted((workspace / "artifacts").iterdir()) == artifacts


def source(
    tmp_path: Path,
    kind: str,
    descriptive: bool = True,
    *,
    custom: bool = False,
    attachments: bool = False,
    compare: bool = False,
    summary: bool = False,
) -> tuple[Any, Any, Any, date | datetime]:
    calendar = bist_calendar()
    config: Any
    if kind == "catch-up":
        store, repo, ids = catchup_inputs(tmp_path)
        config = CatchUpConfig(
            date(2026, 11, 1),
            date(2026, 11, 3),
            lookback=1,
            horizons=(1,),
            reference="selected_group" if custom else "other_peers",
        )
        run = run_catchup(
            uuid4(),
            ids,
            config,
            store,
            repo,
            calendar=calendar,
            descriptive=descriptive,
            split=date(2026, 11, 2) if custom else None,
        )
    elif kind == "weekday":
        store, repo, snapshot, config = weekday_inputs(tmp_path)
        config = replace(config, per_side_cost_bps=Decimal("7.5")) if custom else config
        run = run_weekday(
            uuid4(),
            snapshot.snapshot_id,
            config,
            store,
            repo,
            calendar=calendar,
            descriptive=descriptive,
        )
    elif kind == "technical-events":
        store, repo, snapshot, _ = weekday_inputs(tmp_path)
        config = technical_config()
        if custom:
            config = replace(
                config,
                indicators=IndicatorConfig(3, Decimal("1.7"), 2, 2, Decimal("2.4"), 3, 2, 3, 4, 2),
                trend=TrendConfig((2, 3), (2, 4), 3, 2, 5, 2, 4, 2, 1, 2),
                horizons=(1, 2),
                high_volume_ratio=Decimal("1.2"),
                min_sample=2,
                persistence=2,
            )
        run = run_technical_events(
            uuid4(),
            snapshot.snapshot_id,
            config,
            store,
            repo,
            calendar=calendar,
            descriptive=descriptive,
        )
    elif kind == "disclosure-reaction":
        store, repo, ids, refs, config, assumptions = disclosure_inputs(tmp_path)
        run = run_disclosure_reaction(
            uuid4(),
            ids,
            refs,
            config,
            store,
            repo,
            calendar=calendar,
            descriptive=descriptive,
            assumptions=assumptions if descriptive else None,
            issuer_evidence=(binding(store),) if attachments else (),
            compare_issuer_periods=compare,
            include_summary=summary,
        )
    else:
        store, repo, snapshot, macro, config = fx_inputs(tmp_path, descriptive=descriptive)
        run = run_fx_stock_relationship(
            uuid4(),
            snapshot.snapshot_id,
            macro,
            config,
            store,
            repo,
            calendar=calendar,
            descriptive=descriptive,
        )
    return store, repo, run, config.as_of


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("descriptive", [False, True])
def test_all_kinds_reproduce_without_new_objects_or_records(
    tmp_path: Path,
    kind: str,
    descriptive: bool,
) -> None:
    assert importlib.util.find_spec("harns.application.scenario_sources") is not None
    from harns.application.scenario_sources import read_scenario_source, reproduce_scenario_source

    store, repo, run, cutoff = source(tmp_path, kind, descriptive)
    original = store.read(run.report)
    files, records = set(tmp_path.rglob("*")), set(repo.runs)
    assert read_scenario_source(
        kind, run.run_id, cutoff, descriptive, store, repo, calendar=bist_calendar()
    ) == (run, json.loads(original))
    assert reproduce_scenario_source(
        kind, run.run_id, cutoff, descriptive, store, repo, calendar=bist_calendar()
    ) == (run, json.loads(original))
    assert set(tmp_path.rglob("*")) == files and set(repo.runs) == records
    assert store.read(run.report) == original


@pytest.mark.parametrize("kind", ["catch-up", "weekday", "technical-events"])
def test_custom_parameters_are_reconstructed_without_defaults(tmp_path: Path, kind: str) -> None:
    from harns.application.scenario_sources import reproduce_scenario_source

    store, repo, run, cutoff = source(tmp_path, kind, custom=True)
    assert (
        reproduce_scenario_source(
            kind, run.run_id, cutoff, True, store, repo, calendar=bist_calendar()
        )[0]
        == run
    )


@pytest.mark.parametrize("descriptive", [False, True])
@pytest.mark.parametrize("compare,summary", [(False, False), (True, False), (True, True)])
def test_issuer_bindings_are_independently_reconstructed(
    tmp_path: Path,
    descriptive: bool,
    compare: bool,
    summary: bool,
) -> None:
    from harns.application.scenario_sources import reproduce_scenario_source

    store, repo, run, cutoff = source(
        tmp_path,
        "disclosure-reaction",
        descriptive,
        attachments=True,
        compare=compare,
        summary=summary,
    )
    before = set(tmp_path.rglob("*")), set(repo.runs)
    assert (
        reproduce_scenario_source(
            "disclosure-reaction",
            run.run_id,
            cutoff,
            descriptive,
            store,
            repo,
            calendar=bist_calendar(),
        )[0]
        == run
    )
    assert (set(tmp_path.rglob("*")), set(repo.runs)) == before


@pytest.mark.parametrize("descriptive", [False, True])
def test_disclosure_horizon_summary_without_issuer_attachments_reproduces(
    tmp_path: Path,
    descriptive: bool,
) -> None:
    from harns.application.scenario_sources import reproduce_scenario_source

    store, repo, run, cutoff = source(tmp_path, "disclosure-reaction", descriptive, summary=True)
    original = store.read(run.report)
    assert json.loads(original)["workflow_version"] == "4"
    assert reproduce_scenario_source(
        "disclosure-reaction",
        run.run_id,
        cutoff,
        descriptive,
        store,
        repo,
        calendar=bist_calendar(),
    ) == (run, json.loads(original))


@pytest.mark.parametrize(
    "change",
    ["workflow", "version", "calculation", "mode", "extra_param", "bool_integer", "snapshots"],
)
def test_invalid_metadata_rejects_before_reproduction(tmp_path: Path, change: str) -> None:
    from harns.application.scenario_sources import read_scenario_source

    store, repo, run, cutoff = source(tmp_path, "weekday")
    report = json.loads(store.read(run.report))
    if change == "workflow":
        report["workflow"] = "arbitrary_function"
    elif change == "version":
        report["workflow_version"] = "unsupported"
    elif change == "calculation":
        report["calculation_version"] = "unsupported"
    elif change == "mode":
        report["mode"] = "strict"
    elif change == "extra_param":
        report["parameters"]["override_quality"] = True
    elif change == "bool_integer":
        report["parameters"]["per_side_cost_bps"] = True
    else:
        report["snapshot_ids"] = []
    repo.runs[run.run_id] = replace(run, report=store.put(canonical_json(report)))
    before = set(repo.runs), set(tmp_path.rglob("*"))
    with pytest.raises(ValueError):
        read_scenario_source(
            "weekday", run.run_id, cutoff, True, store, repo, calendar=bist_calendar()
        )
    assert (set(repo.runs), set(tmp_path.rglob("*"))) == before


def test_tampered_price_capture_cannot_be_treated_as_a_complete_retained_chain(
    tmp_path: Path,
) -> None:
    from harns.application.scenario_sources import reproduce_scenario_source

    store, repo, run, cutoff = source(tmp_path, "weekday", True)
    snapshot = repo.records[run.snapshot_ids[0]]
    (store.root / snapshot.capture.key).write_bytes(b"tampered archived provider capture")
    with pytest.raises(ValueError):
        reproduce_scenario_source(
            "weekday", run.run_id, cutoff, True, store, repo, calendar=bist_calendar()
        )


@pytest.mark.parametrize("kind", KINDS)
def test_cutoff_kind_and_value_and_mode_are_exact(tmp_path: Path, kind: str) -> None:
    from harns.application.scenario_sources import read_scenario_source

    store, repo, run, cutoff = source(tmp_path, kind)
    wrong_type = (
        cutoff.date()
        if isinstance(cutoff, datetime)
        else datetime.combine(cutoff, datetime.min.time(), UTC)
    )
    for requested in (wrong_type, cutoff + timedelta(days=1)):
        with pytest.raises(ValueError):
            read_scenario_source(
                kind, run.run_id, requested, True, store, repo, calendar=bist_calendar()
            )
    with pytest.raises(ValueError, match="mode"):
        read_scenario_source(kind, run.run_id, cutoff, False, store, repo, calendar=bist_calendar())


def test_well_hashed_forged_result_is_not_accepted_as_reproduction(tmp_path: Path) -> None:
    from harns.application.scenario_sources import reproduce_scenario_source

    store, repo, run, cutoff = source(tmp_path, "weekday")
    report = json.loads(store.read(run.report))
    report["measurements"]["summaries"][0]["completed"] = 9876
    repo.runs[run.run_id] = replace(run, report=store.put(canonical_json(report)))
    before = set(repo.runs), set(tmp_path.rglob("*"))
    with pytest.raises(ValueError, match="reproduc"):
        reproduce_scenario_source(
            "weekday", run.run_id, cutoff, True, store, repo, calendar=bist_calendar()
        )
    assert (set(repo.runs), set(tmp_path.rglob("*"))) == before


def test_snapshot_binding_and_nested_reference_bounds_are_checked(tmp_path: Path) -> None:
    from harns.application.scenario_sources import read_scenario_source
    from harns.application.snapshots import ArtifactRef

    store, repo, run, cutoff = source(tmp_path, "weekday")
    identity = run.snapshot_ids[0]
    snapshot = repo.records[identity]
    repo.records[identity] = replace(snapshot, snapshot_id=uuid4())
    with pytest.raises(ValueError, match="snapshot"):
        read_scenario_source(
            "weekday", run.run_id, cutoff, True, store, repo, calendar=bist_calendar()
        )
    repo.records[identity] = replace(
        snapshot, capture=ArtifactRef("a" * 64, "a" * 64, 16 * 1024 * 1024 + 1)
    )
    with pytest.raises(ValueError, match="size"):
        read_scenario_source(
            "weekday", run.run_id, cutoff, True, store, repo, calendar=bist_calendar()
        )


def test_equal_aware_cutoffs_with_different_offsets_are_accepted(tmp_path: Path) -> None:
    from datetime import timezone

    from harns.application.scenario_sources import reproduce_scenario_source

    store, repo, run, cutoff = source(tmp_path, "fx-stock")
    assert isinstance(cutoff, datetime)
    same_instant = cutoff.astimezone(timezone(timedelta(hours=3)))
    assert (
        reproduce_scenario_source(
            "fx-stock", run.run_id, same_instant, True, store, repo, calendar=bist_calendar()
        )[0]
        == run
    )


def test_issuer_inline_values_cannot_replace_original_transcription(tmp_path: Path) -> None:
    from harns.application.scenario_sources import reproduce_scenario_source

    store, repo, run, cutoff = source(tmp_path, "disclosure-reaction", attachments=True)
    report = json.loads(store.read(run.report))
    report["issuer_evidence"][0]["report"]["result"]["metrics"][0]["value"] = "99"
    repo.runs[run.run_id] = replace(run, report=store.put(canonical_json(report)))
    before = set(repo.runs), set(tmp_path.rglob("*"))
    with pytest.raises(ValueError, match="reproduc"):
        reproduce_scenario_source(
            "disclosure-reaction", run.run_id, cutoff, True, store, repo, calendar=bist_calendar()
        )
    assert (set(repo.runs), set(tmp_path.rglob("*"))) == before
