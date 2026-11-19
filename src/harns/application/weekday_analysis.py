"""Originate a weekday study through a pinned, resumable local harness recipe."""

from dataclasses import asdict, replace
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid5

from harns.application.lifecycle import (
    STAGES,
    TERMINAL,
    HarnessPolicy,
    HarnessRun,
    LifecycleCommand,
    LifecycleService,
)
from harns.application.price_research import PriceResearchInput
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
from harns.application.weekday_requests import WeekdayRequest, prepare_weekday
from harns.application.weekday_research import run_weekday
from harns.domain.calendar import MarketCalendar
from harns.domain.reference import identifier

POLICY = HarnessPolicy("weekday_analysis", "1", True, False)


def _attempt(run: HarnessRun, step: str) -> UUID:
    return uuid5(run.run_id, "weekday-analysis:1:" + step)


def _configuration(
    request: WeekdayRequest, snapshot: SnapshotManifest, calendar: MarketCalendar
) -> bytes:
    return canonical_json(
        {
            "workflow": POLICY.name,
            "workflow_version": POLICY.version,
            "request": request.to_dict(),
            "snapshot": snapshot.to_dict(),
            "calendar": {"calendar_id": calendar.calendar_id, "digest": calendar.digest},
        }
    )


def _proof(
    run: HarnessRun,
    stage: str,
    inputs: PriceResearchInput,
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
    if stage == "PLAN_APPROVED":
        body["approval_scope"] = "registered_weekday_template_not_source_approval"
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
            raise ValueError("published weekday result required")
        body["source_run"] = source.to_dict()
        body["measurement_pointer"] = None if inputs.blocked else "/measurements"
        body["evaluation_kind"] = "weekday_event_study_not_trading_backtest"
    if STAGES.index(stage) >= STAGES.index("EVIDENCE_ASSEMBLED"):
        body["committed_evidence"] = []
        body["point_in_time_eligible"] = False
        body["scope"] = "deterministic_study_not_full_question_adjudication"
    return retain_verified(canonical_json(body), artifacts)


def _command(
    run: HarnessRun, stage: str, proof: ArtifactRef, at: datetime, blocked: bool
) -> LifecycleCommand:
    return LifecycleCommand(
        _attempt(run, stage),
        STAGES.index(stage) - 1,
        stage,
        "policy" if stage == "PLAN_APPROVED" else "harness",
        POLICY.name,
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
    service: LifecycleService, run: HarnessRun, stage: str, proof: ArtifactRef, blocked: bool
) -> bool:
    current = service.repository.get(run.run_id)
    if current.state in TERMINAL:
        return False
    prior = service.repository.find_event(_attempt(run, stage))
    command = _command(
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
        research: ResearchRepository,
        lifecycle: ScenarioLifecycleRepository,
        run: HarnessRun,
        snapshot: SnapshotManifest,
    ) -> None:
        self.research, self.lifecycle, self.run, self.snapshot = research, lifecycle, run, snapshot

    def get_snapshot(self, identity: UUID) -> SnapshotManifest:
        snapshot = self.research.get_snapshot(identity)
        if snapshot != self.snapshot:
            raise ValueError("weekday snapshot differs from pinned input")
        return snapshot

    def get_run(self, identity: UUID) -> CompletedRun:
        return self.research.get_run(identity)

    def publish(self, manifest: SnapshotManifest) -> SnapshotManifest:
        raise ValueError("weekday analysis cannot publish snapshots")

    def save_run(self, record: CompletedRun) -> CompletedRun:
        if record.attempt_id != _attempt(self.run, "financial") or record.snapshot_ids != (
            self.snapshot.snapshot_id,
        ):
            raise ValueError("weekday publication identity differs")
        if self.lifecycle.get(self.run.run_id).state in TERMINAL:
            raise _CancelledPublication
        return self.research.save_run(record)


def _source(value: object) -> CompletedRun:
    fields = require_fields(value, {"run_id", "attempt_id", "snapshot_ids", "report"})
    return CompletedRun.from_dict(fields)


def _proof_source(payload: bytes) -> CompletedRun:
    body = read_json(payload)
    if not isinstance(body, dict) or "source_run" not in body:
        raise ValueError("weekday result proof required")
    return _source(body["source_run"])


def _verify_source(
    source: CompletedRun,
    run: HarnessRun,
    request: WeekdayRequest,
    inputs: PriceResearchInput,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    calendar: MarketCalendar,
) -> dict[str, Any]:
    if source.attempt_id != _attempt(run, "financial") or source.snapshot_ids != (
        request.snapshot_id,
    ):
        raise ValueError("weekday result identity differs")
    actual, result = reproduce_scenario_source(
        "weekday",
        source.run_id,
        request.config.as_of,
        request.descriptive,
        RetainedArtifacts(artifacts),
        research,
        calendar=calendar,
    )
    if actual != source or result["parameters"] != request.to_dict()["parameters"]:
        raise ValueError("weekday result differs from pinned request")
    if result["blocked_reasons"] != list(inputs.blocked):
        raise ValueError("weekday quality differs from pinned preparation")
    return result


def start_weekday_analysis(
    attempt_id: UUID,
    request: WeekdayRequest,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    lifecycle: ScenarioLifecycleRepository,
    *,
    calendar: MarketCalendar,
) -> HarnessRun:
    identifier(attempt_id)
    inputs = prepare_weekday(request, artifacts, research, calendar=calendar)
    configuration = retain_verified(_configuration(request, inputs.snapshot, calendar), artifacts)
    run = lifecycle.find_creation(attempt_id)
    if run is None:
        try:
            run = LifecycleService(artifacts, lifecycle).create(
                attempt_id, configuration, POLICY, at=datetime.now(UTC)
            )
        except ValueError:
            run = lifecycle.find_creation(attempt_id)
            if run is None:
                raise
    if run.configuration != configuration or run.policy != POLICY:
        raise ValueError("weekday analysis attempt conflict")
    service = LifecycleService(artifacts, lifecycle)
    run, _ = service.inspect(run.run_id)
    if run.state in TERMINAL or run.state == "HUMAN_REVIEW_PENDING":
        inspect_weekday_analysis(run.run_id, artifacts, research, lifecycle, calendar=calendar)
        return run
    blocked = bool(inputs.blocked)
    for stage in STAGES[1:5]:
        if not _advance(service, run, stage, _proof(run, stage, inputs, None, artifacts), blocked):
            return lifecycle.get(run.run_id)
    acknowledged = lifecycle.find_event(_attempt(run, "ANALYSIS_EXECUTED"))
    if acknowledged is not None:
        assert acknowledged.command.artifact is not None
        source = _proof_source(artifacts.read(acknowledged.command.artifact))
    else:
        if lifecycle.get(run.run_id).state in TERMINAL:
            return lifecycle.get(run.run_id)
        try:
            source = run_weekday(
                _attempt(run, "financial"),
                request.snapshot_id,
                request.config,
                artifacts,
                _Publication(research, lifecycle, run, inputs.snapshot),
                calendar=calendar,
                descriptive=request.descriptive,
            )
        except _CancelledPublication:
            return lifecycle.get(run.run_id)
    _verify_source(source, run, request, inputs, artifacts, research, calendar)
    for stage in STAGES[5:12]:
        if not _advance(
            service, run, stage, _proof(run, stage, inputs, source, artifacts), blocked
        ):
            break
    return lifecycle.get(run.run_id)


def inspect_weekday_analysis(
    run_id: UUID,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    lifecycle: ScenarioLifecycleRepository,
    *,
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
        config["workflow"] != POLICY.name
        or config["workflow_version"] != POLICY.version
        or run.policy != POLICY
    ):
        raise ValueError("unsupported weekday analysis configuration")
    request = WeekdayRequest.from_dict(config["request"])
    source, result = None, None
    if run.state == "HUMAN_REVIEW_PENDING":
        retained = RetainedArtifacts(artifacts)
        inputs = prepare_weekday(request, retained, research, calendar=calendar)
        if canonical_json(config) != _configuration(request, inputs.snapshot, calendar):
            raise ValueError("weekday snapshot or calendar differs from pinned input")
        if len(events) != 11 or events[-1].command.artifact is None:
            raise ValueError("weekday completed event sequence required")
        source = _proof_source(artifacts.read(events[-1].command.artifact))
        result = _verify_source(source, run, request, inputs, artifacts, research, calendar)
        for event, stage in zip(events, STAGES[1:12], strict=True):
            proof = _proof(run, stage, inputs, source, retained)
            if event.command != _command(run, stage, proof, event.command.at, bool(inputs.blocked)):
                raise ValueError("weekday stage proof differs from registered recipe")
    return {
        "run": run.to_dict(),
        "request": request.to_dict(),
        "source_run": source.to_dict() if source else None,
        "result": result,
        "analytical_state": result["analytical_state"] if result else None,
        "committed_evidence": [],
        "point_in_time_eligible": False,
        "verification_scope": "reproduced_weekday_and_lifecycle_not_source_approval"
        if result
        else "lifecycle_integrity_only",
    }
