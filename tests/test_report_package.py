"""Preserved report views must disclose missing roles and distinguish targets from inputs."""

import json
from dataclasses import asdict, replace
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from harns.analytics.catchup import CatchUpConfig
from harns.analytics.statistics import wilson_interval
from harns.analytics.technical_events import TechnicalEventConfig
from harns.analytics.weekday import WeekdayConfig
from harns.application.course_cohort import publish_course_cohort
from harns.application.disclosure_research import run_disclosure_reaction
from harns.application.report_package import build_report_package, export_report_package
from harns.application.research import run_catchup
from harns.application.snapshots import ArtifactRef, canonical_json
from harns.application.technical_event_research import run_technical_events
from harns.application.weekday_research import run_weekday
from harns.data.bist_calendar import bist_calendar
from harns.domain.course_cohort import course_cohort
from tests.test_disclosure_research import inputs


@pytest.mark.parametrize(
    "case,policy,sources",
    [
        ("none", "no_declared_splits", {}),
        ("single", "single_declared_split", {"scenario_2": "2026-01-15"}),
        (
            "matching",
            "matching_declared_splits",
            {"scenario_2": "2026-01-15", "scenario_3": "2026-01-15"},
        ),
        (
            "different",
            "different_declared_splits",
            {"scenario_2": "2026-01-15", "scenario_3": "2026-01-16"},
        ),
    ],
)
def test_declared_splits_are_separate_from_window_alignment(
    tmp_path: Path, case: str, policy: str, sources: dict[str, str]
) -> None:
    store, repo, index, _ = package_inputs(tmp_path, all_scenarios=case != "none")
    bindings = json.loads(index)
    if case == "single":
        bindings["scenario_runs"] = [r for r in bindings["scenario_runs"] if r["scenario"] != 3]
    if case == "different":
        identity = next(r["run_id"] for r in bindings["scenario_runs"] if r["scenario"] == 3)
        source = repo.get_run(UUID(identity))
        report = json.loads(store.read(source.report))
        report["parameters"]["split"] = "2026-01-16"
        repo.runs[source.run_id] = replace(source, report=store.put(canonical_json(report)))
    run = build_report_package(uuid4(), canonical_json(bindings), store, repo)
    manifest = json.loads(store.read(run.report))
    assert manifest["workflow_version"] == "2"
    assert manifest["split_alignment"] == {"policy": policy, "sources": sources}
    assert {
        k: v["source_split"] for k, v in manifest["views"].items() if v["source_split"]
    } == sources
    assert all(
        view["window_alignment"] == "partial_or_unspecified_source_window"
        for view in manifest["views"].values()
    )
    readme = store.read(ArtifactRef(**manifest["readme"])).decode()
    assert policy in readme and "source_split" in readme and "untouched holdout" in readme
    assert "course_complete" in manifest and manifest["course_complete"] is False


@pytest.mark.parametrize("value", ["not-a-date", "2026-02-30", "2026-01-15T00:00:00", 20260115])
def test_malformed_declared_split_is_rejected(tmp_path: Path, value: object) -> None:
    store, repo, index, _ = package_inputs(tmp_path, all_scenarios=True)
    binding = next(r for r in json.loads(index)["scenario_runs"] if r["scenario"] == 2)
    source = repo.get_run(UUID(binding["run_id"]))
    report = json.loads(store.read(source.report))
    report["parameters"]["split"] = value
    repo.runs[source.run_id] = replace(source, report=store.put(canonical_json(report)))
    with pytest.raises(ValueError, match="split"):
        build_report_package(uuid4(), index, store, repo)


def test_technical_view_preserves_sample_diagnostics_without_changing_json(tmp_path: Path) -> None:
    store, repo, index, _ = package_inputs(tmp_path, all_scenarios=True)
    binding = next(r for r in json.loads(index)["scenario_runs"] if r["scenario"] == 3)
    source = repo.get_run(UUID(binding["run_id"]))
    report = json.loads(store.read(source.report))
    summary = report["measurements"]["summaries"][0]
    interval = wilson_interval(1, 2)
    summary.update(unknown_conditions=37, small_sample=True, endpoint_interval=asdict(interval))
    original = canonical_json(report)
    repo.runs[source.run_id] = replace(source, report=store.put(original))
    run = build_report_package(uuid4(), index, store, repo)
    target = tmp_path / "export"
    export_report_package(run.run_id, store, repo, target)
    view = (target / "scenario_3.md").read_text()
    assert all(
        field in view for field in ("unknown_conditions", "small_sample", "endpoint_interval")
    )
    assert "37" in view and "True" in view and str(interval.lower) in view
    assert str(interval.upper) in view and "wilson_score" in view
    assert "Intervals are nominal references; selected or overlapping events" in view
    assert "untouched holdout" in view
    assert (target / "scenario_3.json").read_bytes() == original


def test_retained_package_rendering_reproduces_without_current_diagnostics(tmp_path: Path) -> None:
    from harns.application.report_package import _build_report_package

    store, repo, index, _ = package_inputs(tmp_path, all_scenarios=True)
    attempt = uuid4()
    run = _build_report_package(attempt, index, store, repo, rendering_version="1")
    assert _build_report_package(attempt, index, store, repo, rendering_version="1") == run
    original = store.read(run.report)
    manifest = json.loads(original)
    assert manifest["workflow_version"] == "1" and "split_alignment" not in manifest
    assert all("source_split" not in view for view in manifest["views"].values())
    target = tmp_path / "retained-export"
    export_report_package(run.run_id, store, repo, target)
    assert (target / "manifest.json").read_bytes() == original
    assert "unknown_conditions" not in (target / "scenario_3.md").read_text()
    assert (
        "| family | cohort | period | horizon | completed | incomplete | endpoint_positive | "
        "within_window_positive | mean_return | nonoverlap_completed | nonoverlap_mean_return |"
    ) in (target / "scenario_3.md").read_text()
    assert "| source | start | cutoff | window_alignment |" in (target / "README.md").read_text()
    for path in target.glob("scenario_*.md"):
        assert "Chronological OOS" not in path.read_text()
        assert "Intervals are nominal" not in path.read_text()
    assert "untouched holdout" not in (target / "README.md").read_text()
    before = {p.name: p.stat().st_mtime_ns for p in target.iterdir()}
    export_report_package(run.run_id, store, repo, target)
    assert before == {p.name: p.stat().st_mtime_ns for p in target.iterdir()}
    with pytest.raises(ValueError, match="conflict"):
        build_report_package(attempt, index, store, repo)


@pytest.mark.parametrize("role", [1, 4])
def test_unsplit_roles_do_not_acquire_split_from_extra_parameter(tmp_path: Path, role: int) -> None:
    store, repo, index, _ = package_inputs(tmp_path, all_scenarios=True)
    binding = next(r for r in json.loads(index)["scenario_runs"] if r["scenario"] == role)
    source = repo.get_run(UUID(binding["run_id"]))
    report = json.loads(store.read(source.report))
    report["parameters"]["split"] = "not-a-date"
    repo.runs[source.run_id] = replace(source, report=store.put(canonical_json(report)))
    run = build_report_package(uuid4(), index, store, repo)
    manifest = json.loads(store.read(run.report))
    assert manifest["views"][f"scenario_{role}"]["source_split"] is None
    assert f"scenario_{role}" not in manifest["split_alignment"]["sources"]


def test_current_catchup_view_exposes_reference_without_peer_label(tmp_path: Path) -> None:
    store, repo, index, _ = package_inputs(tmp_path, all_scenarios=True)
    run = build_report_package(uuid4(), index, store, repo)
    destination = tmp_path / "export"
    export_report_package(run.run_id, store, repo, destination)
    source = json.loads((destination / "scenario_1.json").read_bytes())
    assert source["workflow_version"] == "5"
    assert source["reference_definition"] == "explicit_group_excluding_target"
    view = (destination / "scenario_1.md").read_text()
    assert "Reference definition: explicit_group_excluding_target" in view
    assert "reference_return" in view and "peer_return" not in view


@pytest.mark.parametrize("corruption", [None, "missing_split", "period_start"])
def test_partitioned_catchup_view_exposes_periods_uncertainty_and_declared_split(
    tmp_path: Path,
    corruption: str | None,
) -> None:
    store, repo, index, _ = package_inputs(tmp_path, all_scenarios=True)
    bindings = json.loads(index)
    binding = next(r for r in bindings["scenario_runs"] if r["scenario"] == 1)
    source = repo.get_run(UUID(binding["run_id"]))
    partitioned = run_catchup(
        uuid4(),
        source.snapshot_ids,
        CatchUpConfig(date(2026, 1, 5), date(2026, 1, 23), lookback=2),
        store,
        repo,
        calendar=bist_calendar(),
        descriptive=True,
        split=date(2026, 1, 15),
    )
    binding["run_id"] = str(partitioned.run_id)
    if corruption is not None:
        document = json.loads(store.read(partitioned.report))
        if corruption == "missing_split":
            del document["parameters"]["split"]
        else:
            document["measurements"]["periods"][1]["start"] = "2026-01-16"
        repo.runs[partitioned.run_id] = replace(
            partitioned, report=store.put(canonical_json(document))
        )
        with pytest.raises(ValueError, match="split"):
            build_report_package(uuid4(), canonical_json(bindings), store, repo)
        return
    run = build_report_package(uuid4(), canonical_json(bindings), store, repo)
    target = tmp_path / "split-export"
    export_report_package(run.run_id, store, repo, target)
    view = (target / "scenario_1.md").read_text()
    assert "in_sample" in view and "out_of_sample" in view
    assert "positive_relative_interval" in view and "gap_closure_interval" in view
    assert "reference_return" in view and "Reference definition:" in view
    manifest = json.loads((target / "manifest.json").read_bytes())
    assert manifest["views"]["scenario_1"]["source_split"] == "2026-01-15"
    assert manifest["split_alignment"]["sources"]["scenario_1"] == "2026-01-15"
    assert (target / "scenario_1.json").read_bytes() == store.read(partitioned.report)


def package_inputs(tmp_path: Path, *, all_scenarios: bool = False, include_summary: bool = False):  # type: ignore[no-untyped-def]
    store, repo, ids, refs, config, assumptions = inputs(tmp_path)
    names = ("TUPRS", "XU100", "EREGL", "KRDMD")
    for identity, name in zip(ids, names, strict=True):
        repo.records[identity] = replace(repo.records[identity], symbol=name)
    config = replace(config, symbol="TUPRS", benchmark="XU100", peers=("EREGL", "KRDMD"))
    reaction = run_disclosure_reaction(
        uuid4(),
        ids,
        refs,
        config,
        store,
        repo,
        calendar=bist_calendar(),
        descriptive=True,
        assumptions=assumptions,
        include_summary=include_summary,
    )
    cohort = publish_course_cohort(
        course_cohort(date(2024, 1, 1), date(2026, 1, 24), datetime(2026, 11, 19, tzinfo=UTC)),
        store,
    )
    roles = [{"scenario": 4, "run_id": str(reaction.run_id)}]
    if all_scenarios:
        catchup = run_catchup(
            uuid4(),
            (ids[0], ids[2]),
            CatchUpConfig(date(2026, 1, 5), date(2026, 1, 23), lookback=2),
            store,
            repo,
            calendar=bist_calendar(),
            descriptive=True,
        )
        weekday = run_weekday(
            uuid4(),
            ids[0],
            WeekdayConfig(date(2026, 1, 5), date(2026, 1, 15), date(2026, 1, 23), Decimal(0)),
            store,
            repo,
            calendar=bist_calendar(),
            descriptive=True,
        )
        technical = run_technical_events(
            uuid4(),
            ids[0],
            TechnicalEventConfig(date(2026, 1, 5), date(2026, 1, 15), date(2026, 1, 23)),
            store,
            repo,
            calendar=bist_calendar(),
            descriptive=True,
        )
        roles.extend(
            {"scenario": scenario, "run_id": str(run.run_id)}
            for scenario, run in [(1, catchup), (2, weekday), (3, technical)]
        )
    index = canonical_json(
        {
            "schema_version": "1",
            "cohort_ref": asdict(cohort),
            "scenario_runs": roles,
            "performance_runs": [],
        }
    )
    return store, repo, index, reaction


def test_disclosure_summary_view_preserves_source_statistics(tmp_path: Path) -> None:
    store, repo, index, source = package_inputs(tmp_path, include_summary=True)
    run = build_report_package(uuid4(), index, store, repo)
    target = tmp_path / "summary-export"
    export_report_package(run.run_id, store, repo, target)
    view = (target / "scenario_4.md").read_text()
    assert "completed" in view and "exclusions" in view
    assert "mean_benchmark_difference" in view and "median_sector_difference" in view
    assert (target / "scenario_4.json").read_bytes() == store.read(source.report)


def test_peer_inputs_are_not_counted_as_analyzed_targets(tmp_path: Path) -> None:
    store, repo, index, _ = package_inputs(tmp_path)
    run = build_report_package(uuid4(), index, store, repo)
    report = json.loads(store.read(run.report))
    assert report["coverage"]["target_cohort_symbols"] == ["TUPRS"]
    assert report["coverage"]["input_cohort_symbols"] == ["EREGL", "KRDMD", "TUPRS"]
    assert len(report["coverage"]["missing_target_cohort_symbols"]) == 29
    assert report["missing_scenarios"] == [1, 2, 3]
    assert report["course_complete"] is False and report["point_in_time_eligible"] is False


def test_four_views_preserve_originals_and_export_idempotently(tmp_path: Path) -> None:
    store, repo, index, source = package_inputs(tmp_path / "objects", all_scenarios=True)
    original = store.read(source.report)
    attempt = uuid4()
    run = build_report_package(attempt, index, store, repo)
    assert build_report_package(attempt, index, store, repo) == run
    report = json.loads(store.read(run.report))
    assert report["missing_scenarios"] == [] and report["all_required_scenarios_present"] is True
    assert report["course_complete"] is False
    folder = tmp_path / "export"
    export_report_package(run.run_id, store, repo, folder)
    assert {p.name for p in folder.iterdir()} == {
        "README.md",
        "manifest.json",
        "index.json",
        "cohort.json",
        "data_dictionary.json",
        *[f"scenario_{i}.{ext}" for i in range(1, 5) for ext in ["json", "md"]],
    }
    assert (folder / "scenario_4.json").read_bytes() == original
    assert "Stored-view" in (folder / "README.md").read_text()
    assert "benchmark_difference" in (folder / "scenario_4.md").read_text()
    before = {p.name: p.stat().st_mtime_ns for p in folder.iterdir()}
    export_report_package(run.run_id, store, repo, folder)
    assert {p.name: p.stat().st_mtime_ns for p in folder.iterdir()} == before
    assert store.read(source.report) == original


def test_export_uses_pinned_dictionary_after_application_update(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import harns.application.report_package as service

    store, repo, index, _ = package_inputs(tmp_path / "objects")
    run = build_report_package(uuid4(), index, store, repo)
    manifest = json.loads(store.read(run.report))
    original = store.read(ArtifactRef(**manifest["dictionary"]))
    updated = tmp_path / "installed"
    updated.mkdir()
    data = json.loads(original)
    data["scope"] = "Different installed dictionary"
    (updated / "report_dictionary.json").write_bytes(canonical_json(data))
    monkeypatch.setattr(service, "files", lambda _: updated)
    assert build_report_package(run.attempt_id, index, store, repo) == run
    with pytest.raises(ValueError, match="conflict"):
        build_report_package(run.attempt_id, index + b" ", store, repo)
    fresh = build_report_package(uuid4(), index, store, repo)
    assert json.loads(store.read(fresh.report))["dictionary"] != manifest["dictionary"]
    export_report_package(run.run_id, store, repo, tmp_path / "saved")
    assert (tmp_path / "saved" / "data_dictionary.json").read_bytes() == original


def test_export_conflict_does_not_overwrite_existing_files(tmp_path: Path) -> None:
    store, repo, index, _ = package_inputs(tmp_path / "objects")
    run = build_report_package(uuid4(), index, store, repo)
    folder = tmp_path / "export"
    folder.mkdir()
    (folder / "scenario_4.json").write_bytes(b"private user notes")
    with pytest.raises(ValueError):
        export_report_package(run.run_id, store, repo, folder)
    assert (folder / "scenario_4.json").read_bytes() == b"private user notes"
    assert {p.name for p in folder.iterdir()} == {"scenario_4.json"}


@pytest.mark.parametrize("change", ["duplicate", "wrong_role", "snapshot_ids", "version"])
def test_mismatched_or_unsupported_source_cannot_be_presented(tmp_path: Path, change: str) -> None:
    store, repo, index, source = package_inputs(tmp_path)
    config = json.loads(index)
    if change == "duplicate":
        config["scenario_runs"] *= 2
    elif change == "wrong_role":
        config["scenario_runs"][0]["scenario"] = 1
    else:
        report = json.loads(store.read(source.report))
        report["snapshot_ids" if change == "snapshot_ids" else "workflow_version"] = (
            [] if change == "snapshot_ids" else "999"
        )
        repo.runs[source.run_id] = replace(source, report=store.put(canonical_json(report)))
    with pytest.raises(ValueError):
        build_report_package(uuid4(), canonical_json(config), store, repo)


def test_report_size_bound_is_checked_before_body_read(tmp_path: Path) -> None:
    store, repo, index, source = package_inputs(tmp_path)
    repo.runs[source.run_id] = replace(source, report=ArtifactRef("a" * 64, "a" * 64, 16777217))
    with pytest.raises(ValueError, match="size"):
        build_report_package(uuid4(), index, store, repo)


def test_markdown_cells_cannot_inject_table_rows_or_html(tmp_path: Path) -> None:
    store, repo, index, source = package_inputs(tmp_path)
    report = json.loads(store.read(source.report))
    report["warnings"].append("untrusted|cell\n<script>bad</script>")
    repo.runs[source.run_id] = replace(source, report=store.put(canonical_json(report)))
    run = build_report_package(uuid4(), index, store, repo)
    manifest = json.loads(store.read(run.report))
    markdown = store.read(ArtifactRef(**manifest["views"]["scenario_4"]["markdown"])).decode()
    assert "<script>" not in markdown and "\n<script>" not in markdown
    assert "untrusted\\|cell" in markdown


@pytest.mark.parametrize("cutoff", ["2099-01-01T00:00:00+00:00", "2026-01-23T12:00:00"])
def test_out_of_scope_or_naive_source_cutoffs_are_rejected(tmp_path: Path, cutoff: str) -> None:
    store, repo, index, source = package_inputs(tmp_path)
    report = json.loads(store.read(source.report))
    report["parameters"]["as_of"] = cutoff
    repo.runs[source.run_id] = replace(source, report=store.put(canonical_json(report)))
    with pytest.raises(ValueError):
        build_report_package(uuid4(), index, store, repo)


def test_forged_export_filename_fails_before_writing(tmp_path: Path) -> None:
    store, repo, index, _ = package_inputs(tmp_path / "objects")
    run = build_report_package(uuid4(), index, store, repo)
    report = json.loads(store.read(run.report))
    report["views"]["scenario_4"]["json_filename"] = "../escape.json"
    repo.runs[run.run_id] = replace(run, report=store.put(canonical_json(report)))
    folder = tmp_path / "export"
    with pytest.raises(ValueError):
        export_report_package(run.run_id, store, repo, folder)
    assert not folder.exists() and not (tmp_path / "escape.json").exists()


def test_unexportable_aggregate_is_rejected_before_run_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import harns.application.report_package as service

    store, repo, index, source = package_inputs(tmp_path)
    before = set(repo.runs)
    monkeypatch.setattr(service, "MAX_EXPORT_BYTES", source.report.size + 10)
    with pytest.raises(ValueError, match="size"):
        build_report_package(uuid4(), index, store, repo)
    assert set(repo.runs) == before


def test_performance_view_retains_reference_conventions(tmp_path: Path) -> None:
    from harns.analytics.performance import PerformanceConfig
    from harns.application.performance_research import run_performance
    from tests.test_performance_research import prepare

    store, repo, source = prepare(tmp_path, "A")
    metric = run_performance(
        uuid4(),
        source.run_id,
        PerformanceConfig(252, None),
        store,
        repo,
        calendar=bist_calendar(),
        descriptive=True,
    )
    cohort = publish_course_cohort(
        course_cohort(date(2024, 1, 1), date(2026, 1, 23), datetime(2026, 11, 19, tzinfo=UTC)),
        store,
    )
    index = canonical_json(
        {
            "schema_version": "1",
            "cohort_ref": asdict(cohort),
            "scenario_runs": [],
            "performance_runs": [str(metric.run_id)],
        }
    )
    run = build_report_package(uuid4(), index, store, repo)
    manifest = json.loads(store.read(run.report))
    assert manifest["missing_scenarios"] == [1, 2, 3, 4]
    assert (
        manifest["views"]["performance_1"]["source_split"]
        == json.loads(store.read(metric.report))["periods"]["out_of_sample"]["start"]
    )
    assert manifest["split_alignment"]["policy"] == "single_declared_split"
    assert (
        manifest["views"]["performance_1"]["source_split"]
        == json.loads(store.read(source.report))["parameters"]["split_on"]
    )
    markdown = store.read(ArtifactRef(**manifest["views"]["performance_1"]["markdown"]))
    assert b"risk_free_not_supplied" in markdown
    assert manifest["coverage"]["target_cohort_symbols"] == []


@pytest.mark.parametrize("value", ["999", [], {}, None])
def test_unsupported_package_version_fails_before_export(tmp_path: Path, value: object) -> None:
    store, repo, index, _ = package_inputs(tmp_path)
    run = build_report_package(uuid4(), index, store, repo)
    report = json.loads(store.read(run.report))
    report["workflow_version"] = value
    repo.runs[run.run_id] = replace(run, report=store.put(canonical_json(report)))
    destination = tmp_path / "invalid-export"
    with pytest.raises(ValueError, match="unsupported"):
        export_report_package(run.run_id, store, repo, destination)
    assert not destination.exists()
