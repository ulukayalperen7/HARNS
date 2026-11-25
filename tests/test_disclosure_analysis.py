"""Controlled filing reactions preserve pinned data, scope, quality and idempotency."""

import json
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from harns.application.disclosure_analysis import (
    inspect_disclosure_reaction_analysis,
    start_disclosure_reaction_analysis,
    summarize_verified_disclosure_overlap,
)
from harns.application.disclosure_requests import DisclosureIssuerRequest, DisclosureReactionRequest
from harns.application.disclosure_research import run_disclosure_reaction
from harns.application.disclosures import import_disclosure
from harns.application.lifecycle import LifecycleCommand, LifecycleEvent, LifecycleService
from harns.application.research import CompletedRun
from harns.data.bist_calendar import bist_calendar
from harns.storage.artifacts import ArtifactError, LocalArtifacts
from tests.test_disclosure_issuer import binding
from tests.test_disclosure_research import inputs as stock_inputs
from tests.test_kap import document
from tests.test_research import MemoryResearch
from tests.test_scenario_recipes import RecipeMemory


def inputs(
    path: Path, *, descriptive: bool = True, with_issuer: bool = False
) -> tuple[LocalArtifacts, MemoryResearch, DisclosureReactionRequest]:
    artifacts, research, ids, refs, cfg, assumptions = stock_inputs(path)
    late = import_disclosure(
        document().replace(b"04.08.2026", b"26.01.2026").replace(b"Bildirim/123", b"Bildirim/124"),
        124,
        datetime(2026, 11, 19, tzinfo=UTC),
        artifacts,
    )
    attached: tuple[DisclosureIssuerRequest, ...] = ()
    if with_issuer:
        item = binding(artifacts)
        attached = (
            DisclosureIssuerRequest(
                item.disclosure_id,
                item.issuer_ref,
                item.assumed_available_at,
                artifacts.put(item.manifest),
            ),
        )
    return (
        artifacts,
        research,
        DisclosureReactionRequest(
            (ids[0], ids[1], ids[3], ids[2]),
            (late.evidence, *refs),
            attached,
            cfg.as_of,
            assumptions if descriptive else None,
            bool(attached),
            descriptive,
        ),
    )


def test_new_disclosure_study_rejects_filing_for_another_ticker(tmp_path: Path) -> None:
    artifacts, research, request = inputs(tmp_path)
    foreign = import_disclosure(
        document().replace(b">SYN</a>", b">OTHER</a>"),
        123,
        datetime(2026, 11, 19, tzinfo=UTC),
        artifacts,
    )
    request = replace(request, disclosure_refs=(foreign.evidence,))
    lifecycle = RecipeMemory()
    with pytest.raises(ValueError, match="enrolled target ticker"):
        start_disclosure_reaction_analysis(
            uuid4(), request, artifacts, research, lifecycle, calendar=bist_calendar()
        )
    assert not research.runs and not lifecycle.events


@pytest.mark.parametrize("mode", [True, False])
@pytest.mark.parametrize("with_issuer", [True, False])
def test_run_pins_inputs_reproduces_bytes_and_keeps_quarterly_claims_unadjudicated(
    tmp_path: Path, mode: bool, with_issuer: bool
) -> None:
    artifacts, research, request = inputs(tmp_path, descriptive=mode, with_issuer=with_issuer)
    calendar, lifecycle, attempt = bist_calendar(), RecipeMemory(), uuid4()
    run = start_disclosure_reaction_analysis(
        attempt, request, artifacts, research, lifecycle, calendar=calendar
    )
    assert run.state == "HUMAN_REVIEW_PENDING"
    before = (dict(research.runs), dict(lifecycle.events), set(tmp_path.iterdir()))
    result = inspect_disclosure_reaction_analysis(
        run.run_id,
        artifacts,
        research,
        lifecycle,
        calendar=replace(calendar, calendar_id="different"),
    )
    assert result["request"] == request.to_dict()
    assert (
        start_disclosure_reaction_analysis(
            attempt, request, artifacts, research, lifecycle, calendar=calendar
        )
        == run
    )
    assert (research.runs, lifecycle.events, set(tmp_path.iterdir())) == before
    report = result["result"]
    assert report["workflow_version"] == "4" and report["calculation_version"] == "3"
    assert report["parameters"]["peers"] == ["P2", "P1"]
    assert result["source_run"]["snapshot_ids"] == list(map(str, request.snapshot_ids))
    assert [item["disclosure_id"] for item in report["disclosures"]] == [124, 123]
    assert result["point_in_time_eligible"] is False and result["committed_evidence"] == []
    assert (
        result["adjudication"]["fundamental_change"]
        is result["adjudication"]["causal_effect"]
        is None
    )
    if mode:
        assert run.assessment == "INCONCLUSIVE"
        assert result["analytical_state"] == "INVESTIGATE"
        summaries = report["horizon_summaries"]
        assert [item["horizon"] for item in summaries] == [1, 5, 20]
        assert [item["completed"] for item in summaries] == [1, 1, 0]
        assert [item["incomplete"] for item in summaries] == [1, 1, 2]
        assert any(reason == "disclosure_after_cutoff" for reason, _ in summaries[0]["exclusions"])
        first = next(
            event for event in report["measurements"]["events"] if event["disclosure_id"] == 123
        )
        assert first["published_at"] is first["known_at"] is None
        assert first["availability_basis"] == "assumed_reported_time"
    else:
        assert run.assessment == "BLOCKED_BY_DATA_QUALITY"
        assert result["analytical_state"] == "ANALYSIS_UNSAFE"
        assert report["measurements"] is report["horizon_summaries"] is None
        assert "disclosure_publication_and_revision_unverified" in report["blocked_reasons"]
    overlap = summarize_verified_disclosure_overlap(result)
    if mode:
        assert overlap["source_report"] == result["source_run"]["report"]
        assert overlap["independence_established"] is False
        assert [row["all_windows"]["completed"] for row in overlap["horizons"]] == [1, 1, 0]
        assert all(row["overlapping_disclosure_ids"] == () for row in overlap["horizons"])
    else:
        assert overlap == {"status": "unavailable", "reason": "completed_measurements_required"}
    if with_issuer:
        item = report["issuer_evidence"][0]
        assert item["binding_verified"] is item["point_in_time_eligible"] is False
        assert item["status"] == ("descriptive_unverified" if mode else "reference_only")
        assert (item["report"] is not None) == mode
        assert (item["period_changes"] is not None) == mode

    _, _, _, _, config, _ = stock_inputs(tmp_path / "comparison")
    direct = run_disclosure_reaction(
        uuid4(),
        request.snapshot_ids,
        request.disclosure_refs,
        replace(config, peers=("P2", "P1")),
        artifacts,
        research,
        calendar=calendar,
        descriptive=mode,
        assumptions=request.assumptions,
        issuer_evidence=(binding(artifacts),) if with_issuer else (),
        compare_issuer_periods=with_issuer,
        include_summary=True,
    )
    assert direct.report == CompletedRun.from_dict(result["source_run"]).report


def test_request_normalizes_explicit_clocks_and_rejects_unbounded_or_inconsistent_fields(
    tmp_path: Path,
) -> None:
    _, _, request = inputs(tmp_path, with_issuer=True)
    data = request.to_dict()
    assert DisclosureReactionRequest.from_dict(data) == request
    params = data["parameters"]
    changed = dict(params, as_of="2026-01-24T00:00:00+03:00")
    changed["assumptions"] = dict(params["assumptions"], full_close="18:10")
    assert DisclosureReactionRequest.from_dict(dict(data, parameters=changed)) == request
    invalid: tuple[dict[str, Any], ...] = (
        {"snapshot_ids": data["snapshot_ids"][:3]},
        {"snapshot_ids": [data["snapshot_ids"][0]] * 4},
        {"issuer_evidence": []},
        {"disclosure_refs": data["disclosure_refs"] * 33},
        {"descriptive": False},
        {"parameters": dict(params, as_of="2026-01-23T21:00:00")},
        {"parameters": dict(params, compare_issuer_periods=1)},
        {"parameters": dict(params, horizons=[1, 5, 20])},
        {"parameters": dict(params, assumptions=dict(params["assumptions"], half_close="19:00"))},
    )
    for update in invalid:
        with pytest.raises(ValueError):
            DisclosureReactionRequest.from_dict(data | update)


@pytest.mark.parametrize("field", ["as_of", "assumed_available_at"])
@pytest.mark.parametrize("value", ["0001-01-01T00:00:00+03:00", "9999-12-31T23:59:59-03:00"])
def test_request_rejects_unrepresentable_utc_timestamps(
    tmp_path: Path, field: str, value: str
) -> None:
    _, _, request = inputs(tmp_path, with_issuer=True)
    data = request.to_dict()
    if field == "as_of":
        data["parameters"][field] = value
    else:
        data["issuer_evidence"][0][field] = value
    with pytest.raises(ValueError, match="outside supported UTC range"):
        DisclosureReactionRequest.from_dict(data)


@pytest.mark.parametrize("tamper", ["order", "capture", "unknown_binding", "same_instrument"])
def test_invalid_inputs_fail_before_lifecycle_creation(tmp_path: Path, tamper: str) -> None:
    artifacts, research, request = inputs(tmp_path, with_issuer=True)
    lifecycle, calendar = RecipeMemory(), bist_calendar()
    if tamper == "order":
        stock, index, *peers = request.snapshot_ids
        request = replace(request, snapshot_ids=(index, stock, *peers))
    elif tamper == "capture":
        filing = json.loads(artifacts.read(request.disclosure_refs[0]))
        (tmp_path / filing["capture"]["key"]).unlink()
    elif tamper == "unknown_binding":
        request = replace(
            request, issuer_evidence=(replace(request.issuer_evidence[0], disclosure_id=1),)
        )
    else:
        first, second = (research.get_snapshot(i) for i in request.snapshot_ids[-2:])
        research.records[second.snapshot_id] = replace(second, instrument_id=first.instrument_id)
    with pytest.raises((ArtifactError, ValueError)):
        start_disclosure_reaction_analysis(
            uuid4(), request, artifacts, research, lifecycle, calendar=calendar
        )
    assert lifecycle.runs == lifecycle.events == research.runs == {}


@pytest.mark.parametrize("cancel", [True, False])
def test_lost_acknowledgement_preserves_one_financial_receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cancel: bool
) -> None:
    artifacts, research, request = inputs(tmp_path)
    lifecycle, calendar, attempt = RecipeMemory(), bist_calendar(), uuid4()
    append: Callable[[LifecycleEvent], LifecycleEvent] = lifecycle.append

    def lose_ack(event: LifecycleEvent) -> LifecycleEvent:
        if event.command.target == "ANALYSIS_EXECUTED":
            raise OSError("lost acknowledgement")
        return append(event)

    monkeypatch.setattr(lifecycle, "append", lose_ack)
    with pytest.raises(OSError, match="acknowledgement"):
        start_disclosure_reaction_analysis(
            attempt, request, artifacts, research, lifecycle, calendar=calendar
        )
    run = lifecycle.find_creation(attempt)
    assert run.state == "DATA_QUALITY_CHECKED" and len(research.runs) == 1
    before = dict(research.runs)
    monkeypatch.setattr(lifecycle, "append", append)
    if cancel:
        LifecycleService(artifacts, lifecycle).advance(
            run.run_id,
            LifecycleCommand(
                uuid4(),
                run.revision,
                "CANCELLED",
                "human",
                "stop",
                datetime.now(UTC),
                None,
            ),
        )
    resumed = start_disclosure_reaction_analysis(
        attempt, request, artifacts, research, lifecycle, calendar=calendar
    )
    assert resumed.run_id == run.run_id
    assert resumed.state == ("CANCELLED" if cancel else "HUMAN_REVIEW_PENDING")
    assert research.runs == before


def test_pinned_replay_fails_if_issuer_manifest_disappears(tmp_path: Path) -> None:
    artifacts, research, request = inputs(tmp_path, with_issuer=True)
    lifecycle, calendar = RecipeMemory(), bist_calendar()
    run = start_disclosure_reaction_analysis(
        uuid4(), request, artifacts, research, lifecycle, calendar=calendar
    )
    (tmp_path / request.issuer_evidence[0].manifest.key).unlink()
    with pytest.raises(ArtifactError):
        inspect_disclosure_reaction_analysis(
            run.run_id, artifacts, research, lifecycle, calendar=calendar
        )
