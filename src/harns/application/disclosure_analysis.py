"""Controlled origination and reproduction of retained disclosure price reactions."""

from dataclasses import asdict, replace
from datetime import date
from typing import Any
from uuid import UUID, uuid5

from harns.analytics.disclosure import (
    DisclosureReaction,
    DisclosureReactionResult,
    ReactionOutcome,
    disclosure_overlap_sensitivity,
)
from harns.application.disclosure_issuer import add_issuer_period_changes
from harns.application.disclosure_requests import (
    BoundedDisclosureArtifacts,
    DisclosureReactionInput,
    DisclosureReactionRequest,
    prepare_disclosure_reaction,
)
from harns.application.disclosure_research import (
    publish_prepared_disclosure_reaction,
    read_disclosure_evidence,
    require_disclosure_ticker,
)
from harns.application.lifecycle import (
    REVIEW_CLOSURE_ACTOR,
    STAGES,
    TERMINAL,
    HarnessPolicy,
    HarnessRun,
    LifecycleEvent,
    LifecycleService,
)
from harns.application.price_research import read_retained_calendar
from harns.application.research import CompletedRun, ResearchRepository
from harns.application.run_verification import ReproducedResearch
from harns.application.scenario_recipes import ScenarioLifecycleRepository
from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.application.study_analysis import (
    complete_pinned_study,
    create_pinned_study,
    study_proof_source,
    study_stage_command,
)
from harns.application.verification import (
    RetainedArtifacts,
    read_json,
    require_decimal,
    require_fields,
    retain_verified,
)
from harns.domain.calendar import MarketCalendar
from harns.domain.reference import identifier

POLICY = HarnessPolicy("disclosure_reaction_analysis", "1", True, False)
NAMESPACE = "disclosure-reaction-analysis:1"


def summarize_verified_disclosure_overlap(view: dict[str, Any]) -> dict[str, Any]:
    """Build an optional diagnostic from the reproduced, pinned result."""
    report = view["result"]
    if report is None or report["measurements"] is None:
        return {"status": "unavailable", "reason": "completed_measurements_required"}
    events = []
    for entry in report["measurements"]["events"]:
        outcomes = []
        for row in entry["outcomes"]:
            outcomes.append(
                ReactionOutcome(
                    horizon=row["horizon"],
                    end_session=(
                        date.fromisoformat(row["end_session"]) if row["end_session"] else None
                    ),
                    stock_return=(
                        require_decimal(row["stock_return"])
                        if row["stock_return"] is not None
                        else None
                    ),
                    benchmark_difference=(
                        require_decimal(row["benchmark_difference"])
                        if row["benchmark_difference"] is not None
                        else None
                    ),
                    sector_difference=(
                        require_decimal(row["sector_difference"])
                        if row["sector_difference"] is not None
                        else None
                    ),
                    reason=row["reason"],
                )
            )
        events.append(
            DisclosureReaction(
                disclosure_id=entry["disclosure_id"],
                source_ref=entry["source_ref"],
                published_at=None,
                known_at=None,
                point_in_time_eligible=False,
                anchor_session=(
                    date.fromisoformat(entry["anchor_session"]) if entry["anchor_session"] else None
                ),
                outcomes=tuple(outcomes),
            )
        )
    summaries = disclosure_overlap_sensitivity(
        DisclosureReactionResult(tuple(events)), tuple(report["parameters"]["horizons"])
    )
    return {
        "status": "available",
        "source_report": view["source_run"]["report"],
        "selection": "earliest_closed_window_per_horizon",
        "independence_established": False,
        "horizons": [asdict(summary) for summary in summaries],
    }


def _calendar_record(inputs: DisclosureReactionInput, calendar: MarketCalendar) -> dict[str, Any]:
    return {
        "calendar_id": calendar.calendar_id,
        "digest": calendar.digest,
        "artifact": asdict(inputs.calendar_ref),
    }


def disclosure_reaction_configuration(
    request: DisclosureReactionRequest, inputs: DisclosureReactionInput, calendar: MarketCalendar
) -> bytes:
    return canonical_json(
        {
            "workflow": POLICY.name,
            "workflow_version": POLICY.version,
            "request": request.to_dict(),
            "snapshots": [snapshot.to_dict() for snapshot in inputs.snapshots],
            "calendar": _calendar_record(inputs, calendar),
        }
    )


def read_disclosure_reaction_configuration(
    value: object, artifacts: ArtifactStore, research: ResearchRepository
) -> tuple[DisclosureReactionRequest, DisclosureReactionInput, MarketCalendar]:
    config = require_fields(
        value, {"workflow", "workflow_version", "request", "snapshots", "calendar"}
    )
    stored = require_fields(config["calendar"], {"calendar_id", "digest", "artifact"})
    retained = RetainedArtifacts(artifacts)
    calendar = read_retained_calendar(retained, stored["artifact"])
    request = DisclosureReactionRequest.from_dict(config["request"])
    inputs = prepare_disclosure_reaction(request, retained, research, calendar=calendar)
    if canonical_json(config) != disclosure_reaction_configuration(request, inputs, calendar):
        raise ValueError(
            "disclosure request, snapshots or calendar differ from pinned configuration"
        )
    return request, inputs, calendar


def _adjudication(blocked: bool) -> dict[str, Any]:
    return {
        "status": "BLOCKED_BY_DATA_QUALITY" if blocked else "INCONCLUSIVE",
        "fundamental_change": None,
        "causal_effect": None,
        "limitations": [
            "publication_and_revision_unverified",
            "quarterly_comparability_unverified",
        ],
    }


def _proof(
    run: HarnessRun,
    stage: str,
    inputs: DisclosureReactionInput,
    source: CompletedRun | None,
    artifacts: ArtifactStore,
) -> ArtifactRef:
    body: dict[str, Any] = {
        "recipe": POLICY.name,
        "recipe_version": POLICY.version,
        "run_id": str(run.run_id),
        "configuration": asdict(run.configuration),
        "stage": stage,
    }
    step = STAGES.index(stage)
    if stage == "PLAN_APPROVED":
        body["approval_scope"] = "registered_disclosure_reaction_template"
    if step >= STAGES.index("DATA_ACQUIRED"):
        body["snapshot_ids"] = [str(snapshot.snapshot_id) for snapshot in inputs.snapshots]
        body["disclosures"] = inputs.prepared.disclosures
        body["calendar"] = asdict(inputs.calendar_ref)
    if step >= STAGES.index("DATA_QUALITY_CHECKED"):
        body["blocked_reasons"] = inputs.prepared.blocked
        body["price_validation_through"] = inputs.prepared.price_cutoff
    if step >= STAGES.index("ANALYSIS_EXECUTED"):
        if source is None:
            raise ValueError("published disclosure reaction result required")
        body["source_run"] = source.to_dict()
        body["measurement_pointer"] = None if inputs.prepared.blocked else "/measurements"
        body["evaluation_kind"] = "conditional_disclosure_price_event_study"
    if step >= STAGES.index("EVIDENCE_ASSEMBLED"):
        body["committed_evidence"] = []
        body["point_in_time_eligible"] = False
    if step >= STAGES.index("RISK_REVIEWED"):
        body["adjudication"] = _adjudication(bool(inputs.prepared.blocked))
    return retain_verified(canonical_json(body), artifacts)


def validate_disclosure_reaction_report(
    request: DisclosureReactionRequest,
    inputs: DisclosureReactionInput,
    calendar: MarketCalendar,
    report: object,
) -> dict[str, Any]:
    if not isinstance(report, dict):
        raise ValueError("disclosure reaction receipt report required")
    blocked = bool(inputs.prepared.blocked)
    expected = {
        "workflow": "disclosure_price_reaction_event_study",
        "workflow_version": "4",
        "calculation_version": "3",
        "mode": "descriptive_assumed_time_latest_vintage" if request.descriptive else "strict",
        "snapshot_ids": list(map(str, request.snapshot_ids)),
        "parameters": request.report_parameters(inputs.config),
        "assumptions": request.assumptions.to_dict() if request.assumptions else None,
        "disclosures": inputs.prepared.disclosures,
        "calendar": _calendar_record(inputs, calendar),
        "price_validation_through": inputs.prepared.price_cutoff.isoformat(),
        "blocked_reasons": list(inputs.prepared.blocked),
        "assessment": "BLOCKED_BY_DATA_QUALITY" if blocked else "INCONCLUSIVE",
        "analytical_state": "ANALYSIS_UNSAFE" if blocked else "INVESTIGATE",
    }
    if (
        any(key not in report or report[key] != value for key, value in expected.items())
        or report.get("horizon_summaries_requested") is not True
        or ("issuer_evidence" in report) != bool(request.issuer_evidence)
        or ("issuer_period_changes_requested" in report) != request.compare_issuer_periods
    ) or (request.compare_issuer_periods and report["issuer_period_changes_requested"] is not True):
        raise ValueError("disclosure reaction report differs from the pinned request")
    for key, measured_type in (("measurements", dict), ("horizon_summaries", list)):
        if key not in report or not isinstance(
            report[key], type(None) if blocked else measured_type
        ):
            raise ValueError("disclosure reaction receipt differs from the pinned quality gate")
    attached = report.get("issuer_evidence", [])
    if (
        not isinstance(attached, list)
        or any(
            not isinstance(item, dict)
            or ("period_changes" in item) != request.compare_issuer_periods
            for item in attached
        )
        or canonical_json(
            [
                {key: value for key, value in item.items() if key != "period_changes"}
                for item in attached
            ]
        )
        != canonical_json(inputs.prepared.attached)
    ):
        raise ValueError("disclosure issuer receipts differ from pinned attachments")
    return report


def _publish(
    attempt_id: UUID,
    request: DisclosureReactionRequest,
    inputs: DisclosureReactionInput,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    calendar: MarketCalendar,
) -> CompletedRun:
    for snapshot in inputs.snapshots:
        if research.get_snapshot(snapshot.snapshot_id) != snapshot:
            raise ValueError("disclosure reaction snapshot differs from the pinned input")
    bounded = BoundedDisclosureArtifacts(artifacts)
    prepared = inputs.prepared
    if request.compare_issuer_periods:
        prepared = replace(
            prepared,
            attached=add_issuer_period_changes(prepared.attached, inputs.issuer_bindings, bounded),
        )
    return publish_prepared_disclosure_reaction(
        attempt_id,
        prepared,
        inputs.config,
        bounded,
        research,
        calendar=calendar,
        assumptions=request.assumptions,
        descriptive=request.descriptive,
        compare_issuer_periods=request.compare_issuer_periods,
        include_summary=True,
    )


def verify_disclosure_reaction_source(
    source: CompletedRun,
    run: HarnessRun,
    request: DisclosureReactionRequest,
    inputs: DisclosureReactionInput,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    calendar: MarketCalendar,
) -> dict[str, Any]:
    if (
        source.attempt_id != uuid5(run.run_id, NAMESPACE + ":financial")
        or source.snapshot_ids != request.snapshot_ids
        or research.get_run(source.run_id) != source
    ):
        raise ValueError("disclosure reaction result identity differs from the pinned request")
    retained = RetainedArtifacts(artifacts)
    report = validate_disclosure_reaction_report(
        request,
        inputs,
        calendar,
        read_json(BoundedDisclosureArtifacts(retained).read(source.report)),
    )
    guard = ReproducedResearch(research, source)
    _publish(source.attempt_id, request, inputs, retained, guard, calendar)
    if not guard.verified:
        raise ValueError("disclosure reaction reproduction was not verified")
    return report


def start_disclosure_reaction_analysis(
    attempt_id: UUID,
    request: DisclosureReactionRequest,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    lifecycle: ScenarioLifecycleRepository,
    *,
    calendar: MarketCalendar,
) -> HarnessRun:
    identifier(attempt_id)
    inputs = prepare_disclosure_reaction(request, artifacts, research, calendar=calendar)
    return start_prepared_disclosure_reaction_analysis(
        attempt_id, request, inputs, artifacts, research, lifecycle, calendar=calendar
    )


def start_prepared_disclosure_reaction_analysis(
    attempt_id: UUID,
    request: DisclosureReactionRequest,
    inputs: DisclosureReactionInput,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    lifecycle: ScenarioLifecycleRepository,
    *,
    calendar: MarketCalendar,
) -> HarnessRun:
    if lifecycle.find_creation(attempt_id) is None:
        bounded = BoundedDisclosureArtifacts(artifacts)
        for ref in request.disclosure_refs:
            source, _ = read_disclosure_evidence(ref, bounded)
            require_disclosure_ticker(source, inputs.config.symbol)
    configuration = retain_verified(
        disclosure_reaction_configuration(request, inputs, calendar), artifacts
    )
    run = create_pinned_study(attempt_id, configuration, POLICY, artifacts, lifecycle)
    if run.state in TERMINAL or run.state == "HUMAN_REVIEW_PENDING":
        current, events = LifecycleService(artifacts, lifecycle).inspect(run.run_id)
        _inspect_prepared(current, events, request, inputs, artifacts, research, calendar)
        return run
    return complete_pinned_study(
        run,
        artifacts,
        research,
        lifecycle,
        namespace=NAMESPACE,
        snapshots=inputs.snapshots,
        blocked=bool(inputs.prepared.blocked),
        proof=lambda stage, source: _proof(run, stage, inputs, source, artifacts),
        publish=lambda attempt, repository: _publish(
            attempt, request, inputs, artifacts, repository, calendar
        ),
        verify=lambda source: verify_disclosure_reaction_source(
            source, run, request, inputs, artifacts, research, calendar
        ),
    )


def inspect_disclosure_reaction_analysis(
    run_id: UUID,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    lifecycle: ScenarioLifecycleRepository,
    *,
    calendar: MarketCalendar,
) -> dict[str, Any]:
    run, events = LifecycleService(artifacts, lifecycle).inspect(run_id)
    if run.policy != POLICY:
        raise ValueError("unsupported disclosure reaction lifecycle policy")
    retained = RetainedArtifacts(artifacts)
    request, inputs, pinned = read_disclosure_reaction_configuration(
        read_json(artifacts.read(run.configuration)), retained, research
    )
    return _inspect_prepared(
        run,
        events,
        request,
        inputs,
        artifacts,
        research,
        calendar if calendar == pinned else pinned,
    )


def _inspect_prepared(
    run: HarnessRun,
    events: tuple[LifecycleEvent, ...],
    request: DisclosureReactionRequest,
    inputs: DisclosureReactionInput,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    calendar: MarketCalendar,
) -> dict[str, Any]:
    retained = RetainedArtifacts(artifacts)
    if run.state in {"FAILED", "CANCELLED"} or (
        run.state == "CLOSED" and events and events[-1].command.actor_id == REVIEW_CLOSURE_ACTOR
    ):
        # An authenticated review closure follows the completed study without altering its proof.
        events = events[:-1]
    source, result = None, None
    if len(events) >= STAGES.index("ANALYSIS_EXECUTED"):
        acknowledgement = events[STAGES.index("ANALYSIS_EXECUTED") - 1].command.artifact
        if acknowledgement is None:
            raise ValueError("disclosure reaction acknowledgement required")
        source = study_proof_source(artifacts.read(acknowledgement))
        result = verify_disclosure_reaction_source(
            source, run, request, inputs, retained, research, calendar
        )
    blocked = bool(inputs.prepared.blocked)
    for event, stage in zip(events, STAGES[1 : len(events) + 1], strict=True):
        proof = _proof(run, stage, inputs, source, retained)
        if event.command != study_stage_command(
            NAMESPACE, run, stage, proof, event.command.at, blocked
        ):
            raise ValueError("disclosure reaction stage proof differs from the registered recipe")
    return {
        "run": run.to_dict(),
        "request": request.to_dict(),
        "source_run": source.to_dict() if source is not None else None,
        "result": result,
        "analytical_state": result["analytical_state"] if result is not None else None,
        "adjudication": _adjudication(blocked) if result is not None else None,
        "committed_evidence": [],
        "point_in_time_eligible": False,
        "verification_scope": "reproduced_disclosure_reaction_and_lifecycle"
        if result is not None
        else "pinned_inputs_and_lifecycle",
    }
