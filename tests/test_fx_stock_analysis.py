"""Controlled FX/stock origination pins evidence and reproduces the raw financial receipt."""

import json
from collections.abc import Callable
from dataclasses import asdict, replace
from datetime import timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from harns.analytics.fx_relationship import FxRelationshipReport, analyze_fx_relationship
from harns.application import fx_stock_research
from harns.application.context_selection import build_context_selection
from harns.application.fx_stock_analysis import inspect_fx_stock_analysis, start_fx_stock_analysis
from harns.application.fx_stock_requests import FxStockRequest
from harns.application.fx_stock_research import run_fx_stock_relationship
from harns.application.lifecycle import LifecycleEvent
from harns.application.macro_bundle import build_macro_bundle
from harns.application.research import CompletedRun
from harns.application.snapshots import canonical_json
from harns.data.bist_calendar import bist_calendar
from harns.storage.artifacts import ArtifactError
from tests.test_context_selection import config as selection_config
from tests.test_context_selection import source_index as selection_index
from tests.test_fx_stock_research import inputs
from tests.test_macro_bundle import fixture as bundle_inputs
from tests.test_scenario_recipes import RecipeMemory


@pytest.mark.parametrize("descriptive", [True, False])
def test_pins_the_same_financial_report_and_reopens_with_its_retained_calendar(
    tmp_path: Path, descriptive: bool
) -> None:
    artifacts, research, stock, fx, config = inputs(tmp_path, descriptive=descriptive)
    request = FxStockRequest(stock.snapshot_id, fx, None, None, config, descriptive)
    calendar, lifecycle, attempt = bist_calendar(), RecipeMemory(), uuid4()
    raw = run_fx_stock_relationship(
        uuid4(),
        stock.snapshot_id,
        fx,
        config,
        artifacts,
        research,
        calendar=calendar,
        descriptive=descriptive,
    )
    run = start_fx_stock_analysis(
        attempt, request, artifacts, research, lifecycle, calendar=calendar
    )
    stored = (dict(research.runs), dict(lifecycle.events), set(tmp_path.iterdir()))
    inspected = inspect_fx_stock_analysis(
        run.run_id,
        artifacts,
        research,
        lifecycle,
        calendar=replace(calendar, calendar_id="replacement"),
    )
    assert run.state == "HUMAN_REVIEW_PENDING"
    assert inspected["request"] == request.to_dict()
    assert inspected["source_run"]["report"] == asdict(raw.report)
    assert inspected["attachments"] == {"macro_bundle": None, "context_selection": None}
    assert inspected["committed_evidence"] == [] and inspected["point_in_time_eligible"] is False
    if descriptive:
        assert run.assessment == "INCONCLUSIVE"
        assert inspected["result"]["measurements"]["pair_count"] == 3
    else:
        assert run.assessment == "BLOCKED_BY_DATA_QUALITY"
        assert inspected["result"]["measurements"] is None
        assert "historical_fx_eligibility_unverified" in inspected["result"]["blocked_reasons"]
    assert (
        start_fx_stock_analysis(attempt, request, artifacts, research, lifecycle, calendar=calendar)
        == run
    )
    assert stored == (research.runs, lifecycle.events, set(tmp_path.iterdir()))


def test_observed_claims_and_macro_state_are_separate_from_the_calculation(tmp_path: Path) -> None:
    artifacts, research, stock, _, config = inputs(tmp_path)
    _, macro_refs = bundle_inputs(tmp_path, cutoff=config.as_of, has_cpi=False)
    bundle = build_macro_bundle(*macro_refs, 3, artifacts)
    index = selection_index(artifacts)
    selection = build_context_selection(
        index, replace(selection_config(), as_of=config.as_of), artifacts, descriptive_observed=True
    )
    request = FxStockRequest(
        stock.snapshot_id, macro_refs[0], bundle.report, selection.report, config, True
    )
    lifecycle, calendar = RecipeMemory(), bist_calendar()
    run = start_fx_stock_analysis(
        uuid4(), request, artifacts, research, lifecycle, calendar=calendar
    )
    result = inspect_fx_stock_analysis(
        run.run_id, artifacts, research, lifecycle, calendar=calendar
    )
    raw = run_fx_stock_relationship(
        uuid4(),
        stock.snapshot_id,
        macro_refs[0],
        config,
        artifacts,
        research,
        calendar=calendar,
        descriptive=True,
    )
    assert result["source_run"]["report"] == asdict(raw.report)
    assert (
        result["attachments"]["macro_bundle"]["result"]["components"]["CPI"]["status"]
        == "unavailable"
    )
    context = result["attachments"]["context_selection"]
    assert context["approval_status"] == "unverified"
    assert context["result"]["selected"][0]["trust"] == "untrusted_source_claim"
    assert (
        context["result"]["point_in_time_eligible"] is False and result["committed_evidence"] == []
    )
    (tmp_path / selection.report.key).unlink()
    with pytest.raises(ArtifactError):
        inspect_fx_stock_analysis(run.run_id, artifacts, research, lifecycle, calendar=calendar)


@pytest.mark.parametrize("invalid", ["cutoff", "strict selection", "different FX"])
def test_context_mismatch_fails_before_creation(tmp_path: Path, invalid: str) -> None:
    artifacts, research, stock, fx, config = inputs(tmp_path)
    bundle_ref = selection_ref = None
    if invalid == "different FX":
        _, macro_refs = bundle_inputs(tmp_path, cutoff=config.as_of)
        bundle_ref = build_macro_bundle(*macro_refs, 3, artifacts).report
    else:
        cutoff = config.as_of + timedelta(days=1) if invalid == "cutoff" else config.as_of
        selection_ref = build_context_selection(
            selection_index(artifacts),
            replace(selection_config(), as_of=cutoff),
            artifacts,
            descriptive_observed=invalid != "strict selection",
        ).report
    request = FxStockRequest(stock.snapshot_id, fx, bundle_ref, selection_ref, config, True)
    lifecycle = RecipeMemory()
    with pytest.raises(ValueError, match="cutoff|observed|FX"):
        start_fx_stock_analysis(
            uuid4(), request, artifacts, research, lifecycle, calendar=bist_calendar()
        )
    assert lifecycle.runs == research.runs == {}


def test_strict_context_attachment_preserves_exclusions_without_claim_text(tmp_path: Path) -> None:
    artifacts, research, stock, fx, config = inputs(tmp_path, descriptive=False)
    selection = build_context_selection(
        selection_index(artifacts), replace(selection_config(), as_of=config.as_of), artifacts
    )
    request = FxStockRequest(stock.snapshot_id, fx, None, selection.report, config, False)
    lifecycle, calendar = RecipeMemory(), bist_calendar()
    run = start_fx_stock_analysis(
        uuid4(), request, artifacts, research, lifecycle, calendar=calendar
    )
    inspected = inspect_fx_stock_analysis(
        run.run_id, artifacts, research, lifecycle, calendar=calendar
    )
    context = inspected["attachments"]["context_selection"]
    assert context["approval_status"] == "unverified"
    assert context["result"]["mode"] == "strict" and context["result"]["selected"] == []
    assert "outside_course_source_selection" in context["result"]["sources"][0]["exclusion_reasons"]
    assert inspected["result"]["measurements"] is None


def test_strict_fx_rejects_a_descriptive_observed_context_attachment(tmp_path: Path) -> None:
    artifacts, research, stock, fx, config = inputs(tmp_path, descriptive=False)
    selection = build_context_selection(
        selection_index(artifacts),
        replace(selection_config(), as_of=config.as_of),
        artifacts,
        descriptive_observed=True,
    )
    request = FxStockRequest(stock.snapshot_id, fx, None, selection.report, config, False)
    lifecycle = RecipeMemory()
    with pytest.raises(ValueError, match="mode"):
        start_fx_stock_analysis(
            uuid4(), request, artifacts, research, lifecycle, calendar=bist_calendar()
        )
    assert lifecycle.runs == research.runs == {}


def test_rejected_price_snapshot_cannot_originate_a_controlled_study(tmp_path: Path) -> None:
    artifacts, research, stock, fx, config = inputs(tmp_path)
    research.records[stock.snapshot_id] = replace(stock, prices=None, row_count=0)
    request = FxStockRequest(stock.snapshot_id, fx, None, None, config, True)
    lifecycle = RecipeMemory()
    with pytest.raises(ValueError, match="rejected.*snapshot"):
        start_fx_stock_analysis(
            uuid4(), request, artifacts, research, lifecycle, calendar=bist_calendar()
        )
    assert lifecycle.runs == research.runs == {}


def test_lost_acknowledgement_reuses_only_one_financial_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    artifacts, research, stock, fx, config = inputs(tmp_path)
    request = FxStockRequest(stock.snapshot_id, fx, None, None, config, True)
    lifecycle, calendar, attempt = RecipeMemory(), bist_calendar(), uuid4()
    append: Callable[[LifecycleEvent], LifecycleEvent] = lifecycle.append

    def lose_acknowledgement(event: LifecycleEvent) -> LifecycleEvent:
        if event.command.target == "ANALYSIS_EXECUTED":
            raise OSError("lost acknowledgement")
        return append(event)

    monkeypatch.setattr(lifecycle, "append", lose_acknowledgement)
    with pytest.raises(OSError, match="lost acknowledgement"):
        start_fx_stock_analysis(attempt, request, artifacts, research, lifecycle, calendar=calendar)
    assert len(research.runs) == 1
    financial = dict(research.runs)
    monkeypatch.setattr(lifecycle, "append", append)
    recovered = start_fx_stock_analysis(
        attempt, request, artifacts, research, lifecycle, calendar=calendar
    )
    assert recovered.state == "HUMAN_REVIEW_PENDING"
    assert research.runs == financial


def test_request_has_exact_fields_and_normalizes_equivalent_iso_clocks(tmp_path: Path) -> None:
    _, _, stock, fx, config = inputs(tmp_path)
    request = FxStockRequest(stock.snapshot_id, fx, None, None, config, True)
    data = request.to_dict()
    assert FxStockRequest.from_dict(data) == request
    params = data["parameters"]
    equivalent = dict(params, as_of="2026-09-11T19:00:00+03:00", assumed_full_close_time="18:00")
    assert FxStockRequest.from_dict(dict(data, parameters=equivalent)) == request
    for invalid in (
        dict(data, analysis_status="approved"),
        dict(data, descriptive=1),
        dict(data, parameters=dict(params, as_of="2026-09-11T16:00:00")),
        dict(data, parameters=dict(params, minimum_pairs=True)),
        dict(data, parameters=dict(params, assumed_half_close_time="13:00+03:00")),
        dict(data, parameters=dict(params, assumed_half_close_time="18:00:00")),
        dict(data, parameters=dict(params, assumed_half_close_time="18:01:00")),
        dict(data, parameters=dict(params, start="20260909")),
        dict(data, macro_bundle=dict(asdict(fx), size=16 * 1024 * 1024 + 1)),
    ):
        with pytest.raises(ValueError):
            FxStockRequest.from_dict(invalid)


def test_origination_calculates_the_financial_report_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    artifacts, research, stock, fx, config = inputs(tmp_path)
    request = FxStockRequest(stock.snapshot_id, fx, None, None, config, True)
    calls = 0

    def count_analysis(*args: Any) -> FxRelationshipReport:
        nonlocal calls
        calls += 1
        return analyze_fx_relationship(*args)

    monkeypatch.setattr(fx_stock_research, "analyze_fx_relationship", count_analysis)
    start_fx_stock_analysis(
        uuid4(), request, artifacts, research, RecipeMemory(), calendar=bist_calendar()
    )
    assert calls == 1


def test_origination_rejects_a_rehashed_financial_report_with_changed_arithmetic(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    artifacts, research, stock, fx, config = inputs(tmp_path)
    request = FxStockRequest(stock.snapshot_id, fx, None, None, config, True)
    save: Callable[[CompletedRun], CompletedRun] = research.save_run

    def change_measurement(record: CompletedRun) -> CompletedRun:
        report = json.loads(artifacts.read(record.report))
        report["measurements"]["pair_count"] = 1
        return save(replace(record, report=artifacts.put(canonical_json(report))))

    monkeypatch.setattr(research, "save_run", change_measurement)
    attempt, lifecycle = uuid4(), RecipeMemory()
    with pytest.raises(ValueError, match="pinned deterministic result"):
        start_fx_stock_analysis(
            attempt, request, artifacts, research, lifecycle, calendar=bist_calendar()
        )
    assert lifecycle.find_creation(attempt).state == "DATA_QUALITY_CHECKED"
