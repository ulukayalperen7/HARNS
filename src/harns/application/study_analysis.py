"""Originate studies through trusted pinned lifecycle recipes."""

from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
from datetime import UTC, date, datetime
from typing import Any, Protocol
from uuid import UUID, uuid5

from harns.application.lifecycle import (
    REVIEW_CLOSURE_ACTOR,
    STAGES,
    TERMINAL,
    HarnessPolicy,
    HarnessRun,
    LifecycleCommand,
    LifecycleService,
)
from harns.application.price_research import PriceResearchInput, read_retained_calendar
from harns.application.research import CompletedRun, ResearchRepository
from harns.application.scenario_recipes import ScenarioLifecycleRepository
from harns.application.scenario_sources import reproduce_scenario_source
from harns.application.snapshots import ArtifactRef, ArtifactStore, SnapshotManifest, canonical_json
from harns.application.verification import (
    RetainedArtifacts,
    read_json,
    require_fields,
    retain_verified,
)
from harns.domain.calendar import MarketCalendar
from harns.domain.reference import identifier


class StudyRequest(Protocol):
    @property
    def snapshot_id(self) -> UUID: ...

    @property
    def descriptive(self) -> bool: ...

    def to_dict(self) -> dict[str, Any]: ...


@dataclass(frozen=True)
class StudyRecipe[RequestT: StudyRequest]:
    policy: HarnessPolicy
    namespace: str
    scenario_kind: str
    approval_scope: str
    evaluation_kind: str
    verification_scope: str
    parse_request: Callable[[object], RequestT]
    prepare: Callable[
        [RequestT, ArtifactStore, ResearchRepository, MarketCalendar], PriceResearchInput
    ]
    publish: Callable[
        [UUID, RequestT, ArtifactStore, ResearchRepository, MarketCalendar], CompletedRun
    ]
    cutoff: Callable[[RequestT], date]


def _attempt(namespace: str, run: HarnessRun, step: str) -> UUID:
    return uuid5(run.run_id, namespace + ":" + step)


def study_configuration[RequestT: StudyRequest](
    recipe: StudyRecipe[RequestT],
    request: RequestT,
    snapshot: SnapshotManifest,
    calendar: MarketCalendar,
) -> bytes:
    return canonical_json(
        {
            "workflow": recipe.policy.name,
            "workflow_version": recipe.policy.version,
            "request": request.to_dict(),
            "snapshot": snapshot.to_dict(),
            "calendar": {"calendar_id": calendar.calendar_id, "digest": calendar.digest},
        }
    )


def _proof(
    recipe: StudyRecipe[Any],
    run: HarnessRun,
    stage: str,
    inputs: PriceResearchInput,
    source: CompletedRun | None,
    artifacts: ArtifactStore,
) -> ArtifactRef:
    body: dict[str, Any] = {
        "recipe": recipe.policy.name,
        "recipe_version": recipe.policy.version,
        "run_id": str(run.run_id),
        "configuration": asdict(run.configuration),
        "stage": stage,
    }
    if stage == "PLAN_APPROVED":
        body["approval_scope"] = recipe.approval_scope
    if STAGES.index(stage) >= STAGES.index("DATA_ACQUIRED"):
        body["snapshot_id"] = str(inputs.snapshot.snapshot_id)
        body["calendar"] = asdict(inputs.calendar_ref)
    if STAGES.index(stage) >= STAGES.index("DATA_QUALITY_CHECKED"):
        body["blocked_reasons"] = list(inputs.blocked)
        body["warnings"] = list(inputs.warnings)
        body["calendar_coverage"] = inputs.coverage
        body["quality_diagnostics"] = [asdict(d) for d in inputs.diagnostics]
    if STAGES.index(stage) >= STAGES.index("ANALYSIS_EXECUTED"):
        if source is None:
            raise ValueError("published study result required")
        body["source_run"] = source.to_dict()
        body["measurement_pointer"] = None if inputs.blocked else "/measurements"
        body["evaluation_kind"] = recipe.evaluation_kind
    if STAGES.index(stage) >= STAGES.index("EVIDENCE_ASSEMBLED"):
        body["committed_evidence"] = []
        body["point_in_time_eligible"] = False
        body["scope"] = "deterministic_study_not_full_question_adjudication"
    return retain_verified(canonical_json(body), artifacts)


def study_stage_command(
    namespace: str,
    run: HarnessRun,
    stage: str,
    proof: ArtifactRef,
    at: datetime,
    blocked: bool,
) -> LifecycleCommand:
    return LifecycleCommand(
        _attempt(namespace, run, stage),
        STAGES.index(stage) - 1,
        stage,
        "policy" if stage == "PLAN_APPROVED" else "harness",
        run.policy.name,
        at,
        proof,
        "quality_block"
        if blocked
        and stage
        in {
            "ANALYSIS_EXECUTED",
            "HISTORICAL_EVALUATION_EXECUTED",
            "AI_EXPLANATION_GENERATED",
            "CLAIMS_VERIFIED",
        }
        else "policy_omits_stage"
        if stage
        in {
            "AI_EXPLANATION_GENERATED",
            "CLAIMS_VERIFIED",
        }
        else None,
        "BLOCKED_BY_DATA_QUALITY"
        if blocked and stage == "DATA_QUALITY_CHECKED"
        else "INCONCLUSIVE"
        if not blocked and stage == "RISK_REVIEWED"
        else None,
    )


def _advance(
    namespace: str,
    service: LifecycleService,
    run: HarnessRun,
    stage: str,
    proof: ArtifactRef,
    blocked: bool,
) -> bool:
    current = service.repository.get(run.run_id)
    if current.state in TERMINAL:
        return False
    prior = service.repository.find_event(_attempt(namespace, run, stage))
    command = study_stage_command(
        namespace,
        run,
        stage,
        proof,
        prior.command.at
        if prior
        else max(datetime.now(UTC), current.last_event_at or current.created_at),
        blocked,
    )
    try:
        service.advance(run.run_id, command)
    except ValueError:
        winner = service.repository.find_event(command.attempt_id)
        if winner is not None and replace(command, at=winner.command.at) == winner.command:
            service.advance(run.run_id, winner.command)
        elif service.repository.get(run.run_id).state in TERMINAL:
            return False
        else:
            raise
    return service.repository.get(run.run_id).state not in TERMINAL


class _CancelledPublication(Exception):
    pass


class _Publication:
    def __init__(
        self,
        namespace: str,
        research: ResearchRepository,
        lifecycle: ScenarioLifecycleRepository,
        run: HarnessRun,
        snapshots: tuple[SnapshotManifest, ...],
    ) -> None:
        self.namespace = namespace
        self.research, self.lifecycle, self.run = research, lifecycle, run
        self.snapshots = {snapshot.snapshot_id: snapshot for snapshot in snapshots}

    def get_snapshot(self, identity: UUID) -> SnapshotManifest:
        snapshot = self.research.get_snapshot(identity)
        if snapshot != self.snapshots.get(identity):
            raise ValueError("study snapshot differs from pinned input")
        return snapshot

    def get_run(self, identity: UUID) -> CompletedRun:
        return self.research.get_run(identity)

    def publish(self, manifest: SnapshotManifest) -> SnapshotManifest:
        raise ValueError("study analysis cannot publish snapshots")

    def save_run(self, record: CompletedRun) -> CompletedRun:
        if record.attempt_id != _attempt(
            self.namespace, self.run, "financial"
        ) or record.snapshot_ids != tuple(self.snapshots):
            raise ValueError("study publication identity differs")
        if self.lifecycle.get(self.run.run_id).state in TERMINAL:
            raise _CancelledPublication
        return self.research.save_run(record)


def _source(value: object) -> CompletedRun:
    fields = require_fields(value, {"run_id", "attempt_id", "snapshot_ids", "report"})
    return CompletedRun.from_dict(fields)


def study_proof_source(payload: bytes) -> CompletedRun:
    body = read_json(payload)
    if not isinstance(body, dict) or "source_run" not in body:
        raise ValueError("study result proof required")
    return _source(body["source_run"])


def _verify_source[RequestT: StudyRequest](
    recipe: StudyRecipe[RequestT],
    source: CompletedRun,
    run: HarnessRun,
    request: RequestT,
    inputs: PriceResearchInput,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    calendar: MarketCalendar,
) -> dict[str, Any]:
    if source.attempt_id != _attempt(recipe.namespace, run, "financial") or source.snapshot_ids != (
        request.snapshot_id,
    ):
        raise ValueError("study result identity differs")
    actual, result = reproduce_scenario_source(
        recipe.scenario_kind,
        source.run_id,
        recipe.cutoff(request),
        request.descriptive,
        RetainedArtifacts(artifacts),
        research,
        calendar=calendar,
    )
    if actual != source or result["parameters"] != request.to_dict()["parameters"]:
        raise ValueError("study result differs from pinned request")
    if result["blocked_reasons"] != list(inputs.blocked):
        raise ValueError("study quality differs from pinned preparation")
    return result


def create_pinned_study(
    attempt_id: UUID,
    configuration: ArtifactRef,
    policy: HarnessPolicy,
    artifacts: ArtifactStore,
    lifecycle: ScenarioLifecycleRepository,
) -> HarnessRun:
    run = lifecycle.find_creation(attempt_id)
    service = LifecycleService(artifacts, lifecycle)
    if run is None:
        try:
            run = service.create(attempt_id, configuration, policy, at=datetime.now(UTC))
        except ValueError:
            run = lifecycle.find_creation(attempt_id)
            if run is None:
                raise
    if run.configuration != configuration or run.policy != policy:
        raise ValueError("study analysis attempt conflict")
    return service.inspect(run.run_id)[0]


def complete_pinned_study(
    run: HarnessRun,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    lifecycle: ScenarioLifecycleRepository,
    *,
    namespace: str,
    snapshots: tuple[SnapshotManifest, ...],
    blocked: bool,
    proof: Callable[[str, CompletedRun | None], ArtifactRef],
    publish: Callable[[UUID, ResearchRepository], CompletedRun],
    verify: Callable[[CompletedRun], object],
) -> HarnessRun:
    service = LifecycleService(artifacts, lifecycle)
    for stage in STAGES[1:5]:
        if not _advance(namespace, service, run, stage, proof(stage, None), blocked):
            return lifecycle.get(run.run_id)
    acknowledged = lifecycle.find_event(_attempt(namespace, run, "ANALYSIS_EXECUTED"))
    if acknowledged is not None:
        assert acknowledged.command.artifact is not None
        source = study_proof_source(artifacts.read(acknowledged.command.artifact))
    else:
        if lifecycle.get(run.run_id).state in TERMINAL:
            return lifecycle.get(run.run_id)
        try:
            source = publish(
                _attempt(namespace, run, "financial"),
                _Publication(namespace, research, lifecycle, run, snapshots),
            )
        except _CancelledPublication:
            return lifecycle.get(run.run_id)
    verify(source)
    for stage in STAGES[5:12]:
        if not _advance(namespace, service, run, stage, proof(stage, source), blocked):
            break
    return lifecycle.get(run.run_id)


def start_study_analysis[RequestT: StudyRequest](
    attempt_id: UUID,
    request: RequestT,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    lifecycle: ScenarioLifecycleRepository,
    *,
    recipe: StudyRecipe[RequestT],
    calendar: MarketCalendar,
) -> HarnessRun:
    identifier(attempt_id)
    inputs = recipe.prepare(request, artifacts, research, calendar)
    configuration = retain_verified(
        study_configuration(recipe, request, inputs.snapshot, calendar), artifacts
    )
    run = create_pinned_study(attempt_id, configuration, recipe.policy, artifacts, lifecycle)
    if run.state in TERMINAL or run.state == "HUMAN_REVIEW_PENDING":
        inspect_study_analysis(
            run.run_id, artifacts, research, lifecycle, recipe=recipe, calendar=calendar
        )
        return run
    return complete_pinned_study(
        run,
        artifacts,
        research,
        lifecycle,
        namespace=recipe.namespace,
        snapshots=(inputs.snapshot,),
        blocked=bool(inputs.blocked),
        proof=lambda stage, source: _proof(recipe, run, stage, inputs, source, artifacts),
        publish=lambda attempt, repository: recipe.publish(
            attempt, request, artifacts, repository, calendar
        ),
        verify=lambda source: _verify_source(
            recipe, source, run, request, inputs, artifacts, research, calendar
        ),
    )


def inspect_study_analysis[RequestT: StudyRequest](
    run_id: UUID,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    lifecycle: ScenarioLifecycleRepository,
    *,
    recipe: StudyRecipe[RequestT],
    calendar: MarketCalendar,
) -> dict[str, Any]:
    run, events = LifecycleService(artifacts, lifecycle).inspect(run_id)
    config = require_fields(
        read_json(artifacts.read(run.configuration)),
        {
            "workflow",
            "workflow_version",
            "request",
            "snapshot",
            "calendar",
        },
    )
    if (
        config["workflow"] != recipe.policy.name
        or config["workflow_version"] != recipe.policy.version
        or run.policy != recipe.policy
    ):
        raise ValueError("unsupported study analysis configuration")
    request = recipe.parse_request(config["request"])
    source, result = None, None
    completed = run.state == "HUMAN_REVIEW_PENDING"
    if run.state == "CLOSED" and events and events[-1].command.actor_id == REVIEW_CLOSURE_ACTOR:
        # An authenticated review closure follows the completed study without altering its proof.
        events, completed = events[:-1], True
    if completed:
        retained = RetainedArtifacts(artifacts)
        if len(events) != 11 or events[-1].command.artifact is None:
            raise ValueError("study completed event sequence required")
        final_proof = artifacts.read(events[-1].command.artifact)
        if config["calendar"] != {"calendar_id": calendar.calendar_id, "digest": calendar.digest}:
            proof = read_json(final_proof)
            if not isinstance(proof, dict):
                raise ValueError("study result proof required")
            calendar = read_retained_calendar(retained, proof.get("calendar"))
        inputs = recipe.prepare(request, retained, research, calendar)
        if canonical_json(config) != study_configuration(
            recipe, request, inputs.snapshot, calendar
        ):
            raise ValueError("study snapshot or calendar differs from pinned input")
        source = study_proof_source(final_proof)
        result = _verify_source(recipe, source, run, request, inputs, artifacts, research, calendar)
        for event, stage in zip(events, STAGES[1:12], strict=True):
            proof = _proof(recipe, run, stage, inputs, source, retained)
            if event.command != study_stage_command(
                recipe.namespace, run, stage, proof, event.command.at, bool(inputs.blocked)
            ):
                raise ValueError("study stage proof differs from registered recipe")
    return {
        "run": run.to_dict(),
        "request": request.to_dict(),
        "source_run": source.to_dict() if source else None,
        "result": result,
        "analytical_state": result["analytical_state"] if result else None,
        "committed_evidence": [],
        "point_in_time_eligible": False,
        "verification_scope": recipe.verification_scope if result else "lifecycle_integrity_only",
    }
