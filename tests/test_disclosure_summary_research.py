"""Optional summaries preserve source price outcomes and strict exclusion gates."""

import json
from pathlib import Path
from uuid import uuid4

from harns.application.disclosure_research import run_disclosure_reaction
from harns.data.bist_calendar import bist_calendar
from tests.test_disclosure_research import inputs


def test_optional_summary_pins_version_and_preserves_price_outcomes(tmp_path: Path) -> None:
    store, repo, ids, refs, config, assumptions = inputs(tmp_path)
    baseline = run_disclosure_reaction(
        uuid4(),
        ids,
        refs,
        config,
        store,
        repo,
        calendar=bist_calendar(),
        descriptive=True,
        assumptions=assumptions,
    )
    original = json.loads(store.read(baseline.report))
    attempt = uuid4()
    run = run_disclosure_reaction(
        attempt,
        ids,
        refs,
        config,
        store,
        repo,
        calendar=bist_calendar(),
        descriptive=True,
        assumptions=assumptions,
        include_summary=True,
    )
    assert (
        run_disclosure_reaction(
            attempt,
            ids,
            refs,
            config,
            store,
            repo,
            calendar=bist_calendar(),
            descriptive=True,
            assumptions=assumptions,
            include_summary=True,
        )
        == run
    )
    report = json.loads(store.read(run.report))
    assert report["workflow_version"] == "4" and report["calculation_version"] == "3"
    assert report["horizon_summaries_requested"] is True
    assert report["measurements"] == original["measurements"]
    assert [row["horizon"] for row in report["horizon_summaries"]] == list(config.horizons)
    assert all(
        row["event_count"] == len(original["measurements"]["events"])
        for row in report["horizon_summaries"]
    )
    assert original["workflow_version"] == "1" and "horizon_summaries" not in original


def test_strict_summary_stays_unavailable_without_eligible_source(tmp_path: Path) -> None:
    store, repo, ids, refs, config, _ = inputs(tmp_path)
    run = run_disclosure_reaction(
        uuid4(), ids, refs, config, store, repo, calendar=bist_calendar(), include_summary=True
    )
    report = json.loads(store.read(run.report))
    assert report["workflow_version"] == "4" and report["horizon_summaries_requested"] is True
    assert report["horizon_summaries"] is report["measurements"] is None
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"


def test_summary_flag_false_preserves_exact_source_report_bytes(tmp_path: Path) -> None:
    store, repo, ids, refs, config, assumptions = inputs(tmp_path)
    first = run_disclosure_reaction(
        uuid4(),
        ids,
        refs,
        config,
        store,
        repo,
        calendar=bist_calendar(),
        descriptive=True,
        assumptions=assumptions,
    )
    explicit = run_disclosure_reaction(
        uuid4(),
        ids,
        refs,
        config,
        store,
        repo,
        calendar=bist_calendar(),
        descriptive=True,
        assumptions=assumptions,
        include_summary=False,
    )
    assert store.read(first.report) == store.read(explicit.report)


def test_summary_keeps_issuer_evidence_and_comparison_requests(tmp_path: Path) -> None:
    from tests.test_disclosure_issuer import binding

    store, repo, ids, refs, config, assumptions = inputs(tmp_path)
    issuer = binding(store)
    baseline = run_disclosure_reaction(
        uuid4(),
        ids,
        refs,
        config,
        store,
        repo,
        calendar=bist_calendar(),
        descriptive=True,
        assumptions=assumptions,
        issuer_evidence=(issuer,),
        compare_issuer_periods=True,
    )
    current = run_disclosure_reaction(
        uuid4(),
        ids,
        refs,
        config,
        store,
        repo,
        calendar=bist_calendar(),
        descriptive=True,
        assumptions=assumptions,
        issuer_evidence=(issuer,),
        compare_issuer_periods=True,
        include_summary=True,
    )
    original, report = (json.loads(store.read(run.report)) for run in (baseline, current))
    assert original["workflow_version"] == "3" and report["workflow_version"] == "4"
    assert report["issuer_evidence"] == original["issuer_evidence"]
    assert report["issuer_period_changes_requested"] is True
    assert report["measurements"] == original["measurements"]
