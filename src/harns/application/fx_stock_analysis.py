"""Controlled origination and portable reproduction of retained FX/stock studies."""

from dataclasses import asdict
from typing import Any
from uuid import UUID, uuid5

from harns.application.fx_stock_requests import (
    BoundedFxStockArtifacts,
    FxStockAnalysisInput,
    FxStockRequest,
    prepare_fx_stock_analysis,
)
from harns.application.fx_stock_research import publish_prepared_fx_stock_relationship
from harns.application.lifecycle import (
    STAGES,
    TERMINAL,
    HarnessPolicy,
    HarnessRun,
    LifecycleEvent,
    LifecycleService,
)
from harns.application.price_research import read_retained_calendar
from harns.application.research import CompletedRun, ResearchRepository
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
    require_fields,
    retain_verified,
)
from harns.domain.calendar import MarketCalendar
from harns.domain.reference import identifier

POLICY = HarnessPolicy("fx_stock_analysis", "1", True, False)
NAMESPACE = "fx-stock-analysis:1"


def _check_prepared(
    request: FxStockRequest, inputs: FxStockAnalysisInput, calendar: MarketCalendar
) -> None:
    if request != inputs.request or calendar != inputs.prepared.calendar:
        raise ValueError("FX stock preparation differs from the pinned request or calendar")


def fx_stock_configuration(
    request: FxStockRequest, inputs: FxStockAnalysisInput, calendar: MarketCalendar
) -> bytes:
    _check_prepared(request, inputs, calendar)
    return canonical_json(
        {
            "workflow": POLICY.name,
            "workflow_version": POLICY.version,
            "request": request.to_dict(),
            "snapshot": inputs.snapshot.to_dict(),
            "calendar": {
                "calendar_id": calendar.calendar_id,
                "digest": calendar.digest,
                "artifact": asdict(inputs.calendar_ref),
            },
        }
    )


def read_fx_stock_configuration(
    value: object, artifacts: ArtifactStore, research: ResearchRepository
) -> tuple[FxStockRequest, FxStockAnalysisInput, MarketCalendar]:
    config = require_fields(
        value, {"workflow", "workflow_version", "request", "snapshot", "calendar"}
    )
    if config["workflow"] != POLICY.name or config["workflow_version"] != POLICY.version:
        raise ValueError("unsupported FX stock configuration")
    stored = require_fields(config["calendar"], {"calendar_id", "digest", "artifact"})
    retained = RetainedArtifacts(artifacts)
    calendar = read_retained_calendar(retained, stored["artifact"])
    request = FxStockRequest.from_dict(config["request"])
    inputs = prepare_fx_stock_analysis(request, retained, research, calendar=calendar)
    if canonical_json(config) != fx_stock_configuration(request, inputs, calendar):
        raise ValueError("FX stock request, snapshot or calendar differs from pinned configuration")
    return request, inputs, calendar


def _proof(
    run: HarnessRun,
    stage: str,
    inputs: FxStockAnalysisInput,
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
        body["approval_scope"] = "registered_fx_stock_template"
    if step >= STAGES.index("DATA_ACQUIRED"):
        body["snapshot_id"] = str(inputs.snapshot.snapshot_id)
        body["calendar"] = asdict(inputs.calendar_ref)
        body["macro_context"] = asdict(inputs.request.macro_context)
    if step >= STAGES.index("DATA_QUALITY_CHECKED"):
        body["blocked_reasons"] = inputs.prepared.blocked
        body["last_completed_session"] = inputs.prepared.cutoff_day
    if step >= STAGES.index("ANALYSIS_EXECUTED"):
        if source is None:
            raise ValueError("published FX stock report required")
        body["source_run"] = source.to_dict()
        body["measurement_pointer"] = None if inputs.prepared.blocked else "/measurements"
        body["evaluation_kind"] = "descriptive_fx_stock_association"
    if step >= STAGES.index("EVIDENCE_ASSEMBLED"):
        body["attachments"] = {
            key: item["report"] if item is not None else None
            for key, item in inputs.attachments.items()
        }
        body["committed_evidence"] = []
        body["point_in_time_eligible"] = False
    return retain_verified(canonical_json(body), artifacts)


def validate_fx_stock_report(
    request: FxStockRequest,
    inputs: FxStockAnalysisInput,
    calendar: MarketCalendar,
    report: object,
) -> dict[str, Any]:
    _check_prepared(request, inputs, calendar)
    if not isinstance(report, dict) or canonical_json(report) != inputs.prepared.report_payload:
        raise ValueError("FX stock report differs from the pinned deterministic result")
    return report


def _verify_source(
    source: CompletedRun,
    run: HarnessRun,
    inputs: FxStockAnalysisInput,
    artifacts: ArtifactStore,
    research: ResearchRepository,
) -> dict[str, Any]:
    if (
        source.attempt_id != uuid5(run.run_id, NAMESPACE + ":financial")
        or source.snapshot_ids != (inputs.request.snapshot_id,)
        or research.get_run(source.run_id) != source
    ):
        raise ValueError("FX stock result identity differs from the pinned request")
    payload = BoundedFxStockArtifacts(artifacts).read(source.report)
    if payload != inputs.prepared.report_payload:
        raise ValueError("FX stock report differs from the pinned deterministic result")
    report = read_json(payload)
    assert isinstance(report, dict)
    return report


def start_fx_stock_analysis(
    attempt_id: UUID,
    request: FxStockRequest,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    lifecycle: ScenarioLifecycleRepository,
    *,
    calendar: MarketCalendar,
) -> HarnessRun:
    identifier(attempt_id)
    inputs = prepare_fx_stock_analysis(request, artifacts, research, calendar=calendar)
    return start_prepared_fx_stock_analysis(
        attempt_id, request, inputs, artifacts, research, lifecycle, calendar=calendar
    )


def start_prepared_fx_stock_analysis(
    attempt_id: UUID,
    request: FxStockRequest,
    inputs: FxStockAnalysisInput,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    lifecycle: ScenarioLifecycleRepository,
    *,
    calendar: MarketCalendar,
) -> HarnessRun:
    identifier(attempt_id)
    if research.get_snapshot(request.snapshot_id) != inputs.snapshot:
        raise ValueError("FX stock snapshot differs from prepared input")
    configuration = retain_verified(fx_stock_configuration(request, inputs, calendar), artifacts)
    run = create_pinned_study(attempt_id, configuration, POLICY, artifacts, lifecycle)
    if run.state in TERMINAL or run.state == "HUMAN_REVIEW_PENDING":
        current, events = LifecycleService(artifacts, lifecycle).inspect(run.run_id)
        _inspect_prepared(current, events, inputs, artifacts, research)
        return current
    return complete_pinned_study(
        run,
        artifacts,
        research,
        lifecycle,
        namespace=NAMESPACE,
        snapshots=(inputs.snapshot,),
        blocked=bool(inputs.prepared.blocked),
        proof=lambda stage, source: _proof(run, stage, inputs, source, artifacts),
        publish=lambda attempt, repository: publish_prepared_fx_stock_relationship(
            attempt, inputs.prepared, BoundedFxStockArtifacts(artifacts), repository
        ),
        verify=lambda source: _verify_source(source, run, inputs, artifacts, research),
    )


def inspect_fx_stock_analysis(
    run_id: UUID,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    lifecycle: ScenarioLifecycleRepository,
    *,
    calendar: MarketCalendar,
) -> dict[str, Any]:
    """Verify against the pinned calendar so a workspace calendar update cannot alter replay."""
    run, events = LifecycleService(artifacts, lifecycle).inspect(run_id)
    if run.policy != POLICY:
        raise ValueError("unsupported FX stock lifecycle policy")
    _, inputs, _ = read_fx_stock_configuration(
        read_json(artifacts.read(run.configuration)), artifacts, research
    )
    return _inspect_prepared(run, events, inputs, artifacts, research)


def _inspect_prepared(
    run: HarnessRun,
    events: tuple[LifecycleEvent, ...],
    inputs: FxStockAnalysisInput,
    artifacts: ArtifactStore,
    research: ResearchRepository,
) -> dict[str, Any]:
    retained = RetainedArtifacts(artifacts)
    if run.state in {"FAILED", "CANCELLED"}:
        events = events[:-1]
    source, result = None, None
    analysis_step = STAGES.index("ANALYSIS_EXECUTED")
    if len(events) >= analysis_step:
        acknowledgement = events[analysis_step - 1].command.artifact
        if acknowledgement is None:
            raise ValueError("FX stock result acknowledgement required")
        source = study_proof_source(artifacts.read(acknowledgement))
        result = _verify_source(source, run, inputs, retained, research)
    blocked = bool(inputs.prepared.blocked)
    for event, stage in zip(events, STAGES[1 : len(events) + 1], strict=True):
        proof = _proof(run, stage, inputs, source, retained)
        if event.command != study_stage_command(
            NAMESPACE, run, stage, proof, event.command.at, blocked
        ):
            raise ValueError("FX stock stage proof differs from the registered recipe")
    return {
        "run": run.to_dict(),
        "request": inputs.request.to_dict(),
        "source_run": source.to_dict() if source is not None else None,
        "result": result,
        "attachments": inputs.attachments,
        "analytical_state": result["analytical_state"] if result is not None else None,
        "committed_evidence": [],
        "point_in_time_eligible": False,
        "verification_scope": "reproduced_fx_stock_and_lifecycle"
        if result is not None
        else "pinned_inputs_and_lifecycle",
    }
