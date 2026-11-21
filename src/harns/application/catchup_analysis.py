"""Originate and verify a catch-up study over pinned peer snapshots."""

from dataclasses import asdict
from typing import Any
from uuid import UUID, uuid5

from harns.application.catchup_requests import CatchUpRequest, prepare_catchup
from harns.application.lifecycle import (
    REVIEW_CLOSURE_ACTOR,
    STAGES,
    TERMINAL,
    HarnessPolicy,
    HarnessRun,
    LifecycleService,
)
from harns.application.price_research import read_retained_calendar
from harns.application.research import CatchUpInput, CompletedRun, ResearchRepository, run_catchup
from harns.application.scenario_recipes import ScenarioLifecycleRepository
from harns.application.scenario_sources import reproduce_scenario_source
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
    require_fields,
    retain_verified,
)
from harns.domain.calendar import MarketCalendar
from harns.domain.reference import identifier

POLICY = HarnessPolicy("catchup_analysis", "1", True, False)
NAMESPACE = "catchup-analysis:1"


def catchup_configuration(
    request: CatchUpRequest, inputs: CatchUpInput, calendar: MarketCalendar
) -> bytes:
    return canonical_json(
        {
            "workflow": POLICY.name,
            "workflow_version": POLICY.version,
            "request": request.to_dict(),
            "snapshots": [snapshot.to_dict() for snapshot in inputs.snapshots],
            "calendar": {
                "calendar_id": calendar.calendar_id,
                "digest": calendar.digest,
                "artifact": asdict(inputs.calendar_ref),
            },
        }
    )


def read_catchup_configuration(
    value: object, artifacts: ArtifactStore, research: ResearchRepository
) -> tuple[CatchUpRequest, CatchUpInput, MarketCalendar]:
    config = require_fields(
        value, {"workflow", "workflow_version", "request", "snapshots", "calendar"}
    )
    retained = RetainedArtifacts(artifacts)
    request = CatchUpRequest.from_dict(config["request"])
    calendar_record = require_fields(config["calendar"], {"calendar_id", "digest", "artifact"})
    calendar = read_retained_calendar(retained, calendar_record["artifact"])
    inputs = prepare_catchup(request, retained, research, calendar=calendar)
    if canonical_json(config) != catchup_configuration(request, inputs, calendar):
        raise ValueError("catch-up request, snapshots or calendar differ from pinned configuration")
    return request, inputs, calendar


def _adjudication(blocked: bool) -> dict[str, Any]:
    return {
        "status": "BLOCKED_BY_DATA_QUALITY" if blocked else "INCONCLUSIVE",
        "classification": None,
        "candidate": None,
        "missing_evidence": ["comparable_fundamental_evidence", "comparable_macro_evidence"],
    }


def _proof(
    run: HarnessRun,
    stage: str,
    inputs: CatchUpInput,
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
        body["approval_scope"] = "registered_catchup_template"
    if step >= STAGES.index("DATA_ACQUIRED"):
        body["snapshot_ids"] = [str(snapshot.snapshot_id) for snapshot in inputs.snapshots]
        body["calendar"] = asdict(inputs.calendar_ref)
    if step >= STAGES.index("DATA_QUALITY_CHECKED"):
        body["blocked_reasons"] = inputs.blocked
        body["warnings"] = inputs.warnings
        body["calendar_coverage"] = inputs.coverage
    if step >= STAGES.index("ANALYSIS_EXECUTED"):
        if source is None:
            raise ValueError("published catch-up result required")
        body["source_run"] = source.to_dict()
        body["measurement_pointer"] = None if inputs.blocked else "/measurements"
        body["evaluation_kind"] = "conditional_price_event_study"
    if step >= STAGES.index("EVIDENCE_ASSEMBLED"):
        body["committed_evidence"] = []
        body["point_in_time_eligible"] = False
    if step >= STAGES.index("RISK_REVIEWED"):
        body["adjudication"] = _adjudication(bool(inputs.blocked))
    return retain_verified(canonical_json(body), artifacts)


def verify_catchup_source(
    source: CompletedRun,
    run: HarnessRun,
    request: CatchUpRequest,
    inputs: CatchUpInput,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    calendar: MarketCalendar,
) -> dict[str, Any]:
    if source.attempt_id != uuid5(run.run_id, NAMESPACE + ":financial") or (
        source.snapshot_ids != request.snapshot_ids
    ):
        raise ValueError("catch-up result identity differs from the pinned request")
    actual, result = reproduce_scenario_source(
        "catch-up",
        source.run_id,
        request.config.as_of,
        request.descriptive,
        artifacts,
        research,
        calendar=calendar,
    )
    if actual != source or result["parameters"] != request.report_parameters():
        raise ValueError("catch-up result differs from the pinned request")
    if result["blocked_reasons"] != list(inputs.blocked):
        raise ValueError("catch-up quality differs from pinned preparation")
    return result


def start_catchup_analysis(
    attempt_id: UUID,
    request: CatchUpRequest,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    lifecycle: ScenarioLifecycleRepository,
    *,
    calendar: MarketCalendar,
) -> HarnessRun:
    identifier(attempt_id)
    inputs = prepare_catchup(request, artifacts, research, calendar=calendar)
    configuration = retain_verified(catchup_configuration(request, inputs, calendar), artifacts)
    run = create_pinned_study(attempt_id, configuration, POLICY, artifacts, lifecycle)
    if run.state in TERMINAL or run.state == "HUMAN_REVIEW_PENDING":
        inspect_catchup_analysis(run.run_id, artifacts, research, lifecycle, calendar=calendar)
        return run

    def publish(attempt: UUID, repository: ResearchRepository) -> CompletedRun:
        return run_catchup(
            attempt,
            request.snapshot_ids,
            request.config,
            artifacts,
            repository,
            calendar=calendar,
            descriptive=request.descriptive,
            split=request.split,
        )

    return complete_pinned_study(
        run,
        artifacts,
        research,
        lifecycle,
        namespace=NAMESPACE,
        snapshots=inputs.snapshots,
        blocked=bool(inputs.blocked),
        proof=lambda stage, source: _proof(run, stage, inputs, source, artifacts),
        publish=publish,
        verify=lambda source: verify_catchup_source(
            source, run, request, inputs, artifacts, research, calendar
        ),
    )


def inspect_catchup_analysis(
    run_id: UUID,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    lifecycle: ScenarioLifecycleRepository,
    *,
    calendar: MarketCalendar,
) -> dict[str, Any]:
    run, events = LifecycleService(artifacts, lifecycle).inspect(run_id)
    if run.policy != POLICY:
        raise ValueError("unsupported catch-up lifecycle policy")
    retained = RetainedArtifacts(artifacts)
    request, inputs, pinned_calendar = read_catchup_configuration(
        read_json(artifacts.read(run.configuration)), retained, research
    )
    calendar = calendar if calendar == pinned_calendar else pinned_calendar
    if run.state in {"FAILED", "CANCELLED"} or (
        run.state == "CLOSED" and events and events[-1].command.actor_id == REVIEW_CLOSURE_ACTOR
    ):
        events = events[:-1]
    source, result = None, None
    if len(events) >= STAGES.index("ANALYSIS_EXECUTED"):
        acknowledgement = events[STAGES.index("ANALYSIS_EXECUTED") - 1].command.artifact
        if acknowledgement is None:
            raise ValueError("catch-up result proof required")
        source = study_proof_source(artifacts.read(acknowledgement))
        result = verify_catchup_source(source, run, request, inputs, retained, research, calendar)
    for event, stage in zip(events, STAGES[1 : len(events) + 1], strict=True):
        proof = _proof(run, stage, inputs, source, retained)
        if event.command != study_stage_command(
            NAMESPACE, run, stage, proof, event.command.at, bool(inputs.blocked)
        ):
            raise ValueError("catch-up stage proof differs from the registered recipe")
    return {
        "run": run.to_dict(),
        "request": request.to_dict(),
        "source_run": source.to_dict() if source is not None else None,
        "result": result,
        "analytical_state": result["analytical_state"] if result is not None else None,
        "adjudication": _adjudication(bool(inputs.blocked)) if result is not None else None,
        "committed_evidence": [],
        "point_in_time_eligible": False,
        "verification_scope": "reproduced_catchup_and_lifecycle"
        if result is not None
        else "pinned_inputs_and_lifecycle",
    }
