"""The FX evidence policy commits exact, reproducible measurements."""

from copy import deepcopy
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from harns.application.evidence_verification import build_fx_evidence, verify_fx_claims
from harns.application.fx_stock_analysis import inspect_fx_stock_analysis, start_fx_stock_analysis
from harns.application.fx_stock_requests import FxStockRequest
from harns.application.snapshots import canonical_json
from harns.application.verification import artifact_ref
from harns.data.bist_calendar import bist_calendar
from harns.storage.artifacts import ArtifactError
from harns.storage.prices import decode_prices, encode_prices
from tests.test_fx_stock_research import inputs
from tests.test_scenario_recipes import RecipeMemory


def retained_fx(tmp_path: Path, *, descriptive: bool = True) -> tuple[Any, ...]:
    artifacts, research, snapshot, macro, config = inputs(tmp_path, descriptive=descriptive)
    bars = decode_prices(artifacts.read(snapshot.prices))
    last_close = Decimal("95")
    last = replace(bars[-1], open=last_close, high=last_close, low=last_close, close=last_close)
    research.records[snapshot.snapshot_id] = replace(
        snapshot, prices=artifacts.put(encode_prices((*bars[:-1], last)))
    )
    request = FxStockRequest(snapshot.snapshot_id, macro, None, None, config, descriptive)
    lifecycle = RecipeMemory()
    calendar = bist_calendar()
    run = start_fx_stock_analysis(
        uuid4(), request, artifacts, research, lifecycle, calendar=calendar
    )
    view = inspect_fx_stock_analysis(run.run_id, artifacts, research, lifecycle, calendar=calendar)
    return view, run, artifacts, research, lifecycle, calendar


def test_verified_fx_evidence_replays_with_exact_values_and_provenance(tmp_path: Path) -> None:

    view, run, artifacts, research, lifecycle, calendar = retained_fx(tmp_path)
    before = deepcopy(view)
    bundle = build_fx_evidence(view)
    repeated = inspect_fx_stock_analysis(
        run.run_id, artifacts, research, lifecycle, calendar=calendar
    )
    assert bundle == build_fx_evidence(repeated)
    result = verify_fx_claims(bundle, bundle["proposal"])
    assert result["bundle_id"] == bundle["bundle_id"]
    assert {item["role"] for item in result["claims"]} >= {"supporting", "contradicting"}
    correlation = next(
        item for item in result["claims"] if item["claim_id"] == "pearson_correlation"
    )
    assert correlation["value"] == view["result"]["measurements"]["correlation"]
    assert correlation["unit"] == "dimensionless"
    assert correlation["sample_count"] == 3
    assert correlation["period"] == {"start": "2026-09-09", "end": "2026-09-11"}
    assert correlation["artifact_locator"] == "/measurements/correlation"
    assert correlation["source_refs"]["report"] == view["source_run"]["report"]
    dependence = next(
        caveat
        for caveat in bundle["caveats"]
        if caveat["caveat_id"] == "paired_returns_independence_unverified"
    )
    assert dependence["artifact_locator"] == "/measurements/limitations/2"
    assert dependence["caveat_id"] in result["caveat_ids"]
    for item in result["claims"]:
        pointed = view["result"]
        for key in item["artifact_locator"].split("/")[1:]:
            pointed = pointed[key]
        assert pointed == item["value"]
    assert view == before


@pytest.mark.parametrize(
    "field,value",
    [
        ("value", "-0.126"),
        ("unit", "fraction"),
        ("period", {"start": "2026-09-09", "end": "2026-09-12"}),
        ("sample_count", True),
        ("evidence_id", "f" * 64),
        ("claim_id", "causal_effect"),
        ("artifact_locator", "/measurements/pair_count"),
        ("role", "supporting"),
        ("statement", "A buy recommendation."),
    ],
)
def test_each_claim_field_is_bound_to_committed_evidence(
    tmp_path: Path, field: str, value: object
) -> None:

    bundle = build_fx_evidence(retained_fx(tmp_path)[0])
    proposal = deepcopy(bundle["proposal"])
    claim = next(item for item in proposal["claims"] if item["claim_id"] == "pearson_correlation")
    claim[field] = value
    with pytest.raises(ValueError):
        verify_fx_claims(bundle, proposal)


@pytest.mark.parametrize("field", ["policy_id", "policy_version", "run_id", "bundle_id"])
def test_proposal_must_name_this_run_and_registered_policy(tmp_path: Path, field: str) -> None:

    bundle = build_fx_evidence(retained_fx(tmp_path)[0])
    proposal = deepcopy(bundle["proposal"])
    proposal[field] = "different"
    with pytest.raises(ValueError):
        verify_fx_claims(bundle, proposal)


def test_proposal_preserves_opposing_observations_caveats_and_source_digest(tmp_path: Path) -> None:

    bundle = build_fx_evidence(retained_fx(tmp_path)[0])
    opposing = next(item for item in bundle["evidence"] if item["role"] == "contradicting")
    for mutation in ("opposition", "caveat", "digest", "duplicate"):
        proposal = deepcopy(bundle["proposal"])
        if mutation == "opposition":
            proposal["claims"] = [
                item
                for item in proposal["claims"]
                if item["evidence_id"] != opposing["evidence_id"]
            ]
        elif mutation == "caveat":
            proposal["caveat_ids"].pop()
        elif mutation == "digest":
            proposal["claims"][0]["source_refs"]["report"]["digest"] = "0" * 64
        else:
            proposal["claims"].append(proposal["claims"][0])
        with pytest.raises(ValueError):
            verify_fx_claims(bundle, proposal)


def test_strict_blocked_result_and_unverified_report_are_ineligible(tmp_path: Path) -> None:

    view, *_ = retained_fx(tmp_path, descriptive=False)
    assert view["result"]["measurements"] is None
    with pytest.raises(ValueError):
        build_fx_evidence(view)
    valid, *_ = retained_fx(tmp_path)
    for altered in (
        {**valid, "result": None},
        {**valid, "source_run": None},
        {**valid, "verification_scope": "pinned_inputs_and_lifecycle"},
        {**valid, "run": {**valid["run"], "state": "FAILED"}},
        {**valid, "point_in_time_eligible": True},
        {**valid, "result": {**valid["result"], "workflow_version": "9"}},
    ):
        with pytest.raises(ValueError):
            build_fx_evidence(altered)


def test_rebound_report_with_a_later_pair_cannot_supply_evidence(tmp_path: Path) -> None:

    view, *_ = retained_fx(tmp_path)
    view["result"]["measurements"]["pairs"][-1]["date"] = "2026-09-12"
    payload = canonical_json(view["result"])
    digest = sha256(payload).hexdigest()
    view["source_run"]["report"] = {"key": digest, "digest": digest, "size": len(payload)}
    with pytest.raises(ValueError, match="outside the pinned sample"):
        build_fx_evidence(view)


def test_retained_report_digest_is_rechecked_and_observed_attachments_stay_out(
    tmp_path: Path,
) -> None:

    view, *_ = retained_fx(tmp_path)
    bundle = build_fx_evidence(view)
    view["attachments"]["context_selection"] = {
        "approval_status": "unverified",
        "result": {"statement": "Current voices insist stocks will rise."},
    }
    assert build_fx_evidence(view) == bundle
    view["result"]["measurements"]["correlation"] = "0.23"
    with pytest.raises(ValueError, match="retained financial result"):
        build_fx_evidence(view)


def test_later_closure_metadata_does_not_move_the_measurement_binding(tmp_path: Path) -> None:

    view, run, *_ = retained_fx(tmp_path)
    bundle = build_fx_evidence(view)
    closed = replace(
        run,
        state="CLOSED",
        revision=run.revision + 1,
        last_event_at=run.created_at + timedelta(days=1),
    )
    assert build_fx_evidence({**view, "run": closed.to_dict()}) == bundle


@pytest.mark.parametrize("corrupt", [False, True])
def test_missing_or_corrupt_report_blocks_reproduction(tmp_path: Path, corrupt: bool) -> None:
    view, run, artifacts, research, lifecycle, calendar = retained_fx(tmp_path)
    reference = artifact_ref(view["source_run"]["report"])
    path = tmp_path / reference.key
    if corrupt:
        path.write_bytes(b"{}")
    else:
        path.unlink()
    with pytest.raises(ArtifactError, match="artifact (unavailable|integrity mismatch)"):
        inspect_fx_stock_analysis(run.run_id, artifacts, research, lifecycle, calendar=calendar)
