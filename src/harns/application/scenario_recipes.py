"""Registered retained-study review paths, independent of models and client transports."""

from dataclasses import asdict, dataclass, replace
from datetime import UTC, date, datetime
from hashlib import sha256
from typing import Any, Protocol, Self
from uuid import UUID, uuid5

from harns.application.lifecycle import (
    TERMINAL,
    HarnessPolicy,
    HarnessRun,
    LifecycleCommand,
    LifecycleEvent,
    LifecycleRepository,
    LifecycleService,
)
from harns.application.research import CompletedRun, ResearchRepository
from harns.application.scenario_sources import read_scenario_source, reproduce_scenario_source
from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.application.verification import (
    RetainedArtifacts,
    artifact_ref,
    read_json,
    require_fields,
    require_string,
    retain_verified,
)
from harns.application.workflows import StepReceipt, ToolOutcome, WorkflowController, WorkflowStep
from harns.domain.calendar import MarketCalendar
from harns.domain.reference import calendar_date, identifier, instant

SCENARIOS = frozenset(
    {"catch-up", "weekday", "technical-events", "disclosure-reaction", "fx-stock"}
)
DAILY_SCENARIOS = frozenset({"catch-up", "weekday", "technical-events"})
POLICY_NAME = "retained_scenario_review"
TOOLS = (
    "reproduce_scenario_source",
    "check_scenario_quality",
    "admit_scenario_analysis",
    "admit_historical_results",
    "assemble_scenario_candidates",
    "review_scenario_risk",
)


@dataclass(frozen=True)
class ScenarioRequest:
    kind: str
    source_run_id: UUID
    as_of: date | datetime
    descriptive: bool = False

    def __post_init__(self) -> None:
        if self.kind not in SCENARIOS:
            raise ValueError("unsupported scenario recipe")
        identifier(self.source_run_id)
        if type(self.descriptive) is not bool:
            raise ValueError("explicit recipe mode required")
        if self.kind in DAILY_SCENARIOS:
            calendar_date(self.as_of)
        else:
            if not isinstance(self.as_of, datetime):
                raise ValueError("instant scenario cutoff required")
            instant(self.as_of)
            object.__setattr__(self, "as_of", self.as_of.astimezone(UTC))

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "source_run_id": str(self.source_run_id),
            "as_of": self.as_of.isoformat(),
            "descriptive": self.descriptive,
        }

    @classmethod
    def from_dict(cls, value: object) -> Self:
        p = require_fields(value, {"kind", "source_run_id", "as_of", "descriptive"})
        kind, raw = require_string(p["kind"]), require_string(p["as_of"])
        cutoff = date.fromisoformat(raw) if kind in DAILY_SCENARIOS else datetime.fromisoformat(raw)
        mode = p["descriptive"]
        if type(mode) is not bool:
            raise ValueError("explicit recipe mode required")
        return cls(kind, UUID(require_string(p["source_run_id"])), cutoff, mode)


class ScenarioLifecycleRepository(LifecycleRepository, Protocol):
    def find_creation(self, attempt_id: UUID) -> HarnessRun | None: ...


def _policy(request: ScenarioRequest) -> HarnessPolicy:
    return HarnessPolicy(POLICY_NAME, "1", request.kind != "fx-stock", False)


def _configuration(request: ScenarioRequest, source: CompletedRun) -> bytes:
    return canonical_json(
        {
            "workflow": POLICY_NAME,
            "workflow_version": "1",
            "request": request.to_dict(),
            "source_run": source.to_dict(),
        }
    )


def _initial_proof(
    request: ScenarioRequest, source: CompletedRun, artifacts: ArtifactStore
) -> ArtifactRef:
    return retain_verified(
        canonical_json(
            {
                "recipe": POLICY_NAME,
                "recipe_version": "1",
                "source_run": source.to_dict(),
                "request": request.to_dict(),
                "approval_scope": "registered_retained_review_not_source_approval",
            }
        ),
        artifacts,
    )


def _diagnostic_proof(
    source: CompletedRun, quality: ArtifactRef, artifacts: ArtifactStore
) -> ArtifactRef:
    return retain_verified(
        canonical_json(
            {
                "recipe": POLICY_NAME,
                "recipe_version": "1",
                "quality": asdict(quality),
                "source_run": source.to_dict(),
                "candidate_references": [],
                "committed_evidence": [],
                "scope": "quality_diagnostic_only",
            }
        ),
        artifacts,
    )


def _final_proof(
    source: CompletedRun, transcript: ArtifactRef, artifacts: ArtifactStore
) -> ArtifactRef:
    return retain_verified(
        canonical_json(
            {
                "recipe": POLICY_NAME,
                "recipe_version": "1",
                "transcript": asdict(transcript),
                "source_run": source.to_dict(),
                "committed_evidence": [],
                "point_in_time_eligible": False,
            }
        ),
        artifacts,
    )


def _check_recipe_events(
    run: HarnessRun,
    events: tuple[LifecycleEvent, ...],
    request: ScenarioRequest,
    source: CompletedRun,
    receipts: tuple[StepReceipt, ...],
    status: str,
    transcript: ArtifactRef | None,
    artifacts: ArtifactStore,
) -> None:
    initial = _initial_proof(request, source, artifacts)
    plan: list[tuple[str, ArtifactRef, str | None, str | None]] = [
        ("QUESTION_VALIDATED", initial, None, None),
        ("PLAN_APPROVED", initial, None, None),
    ]
    stages = {
        "reproduce_scenario_source": "DATA_ACQUIRED",
        "check_scenario_quality": "DATA_QUALITY_CHECKED",
        "admit_scenario_analysis": "ANALYSIS_EXECUTED",
        "admit_historical_results": "HISTORICAL_EVALUATION_EXECUTED",
        "assemble_scenario_candidates": "EVIDENCE_ASSEMBLED",
        "review_scenario_risk": "RISK_REVIEWED",
    }
    blocked = status == "BLOCKED"
    for receipt in receipts:
        assert receipt.artifact is not None
        assessment = (
            "BLOCKED_BY_DATA_QUALITY"
            if receipt.gate == "blocked"
            else "INCONCLUSIVE"
            if receipt.tool == "review_scenario_risk"
            else None
        )
        plan.append((stages[receipt.tool], receipt.artifact, None, assessment))
        if receipt.gate == "blocked":
            diagnostic = _diagnostic_proof(source, receipt.artifact, artifacts)
            for target in (
                "ANALYSIS_EXECUTED",
                "HISTORICAL_EVALUATION_EXECUTED",
                "EVIDENCE_ASSEMBLED",
                "RISK_REVIEWED",
            ):
                plan.append(
                    (
                        target,
                        diagnostic,
                        "quality_block"
                        if target in {"ANALYSIS_EXECUTED", "HISTORICAL_EVALUATION_EXECUTED"}
                        else None,
                        None,
                    )
                )
        elif receipt.tool == "admit_scenario_analysis" and request.kind == "fx-stock":
            plan.append(
                ("HISTORICAL_EVALUATION_EXECUTED", receipt.artifact, "policy_omits_stage", None)
            )
    if transcript is not None:
        final = _final_proof(source, transcript, artifacts)
        for target in ("AI_EXPLANATION_GENERATED", "CLAIMS_VERIFIED", "HUMAN_REVIEW_PENDING"):
            plan.append(
                (
                    target,
                    final,
                    ("quality_block" if blocked else "policy_omits_stage")
                    if target != "HUMAN_REVIEW_PENDING"
                    else None,
                    None,
                )
            )
    if len(events) != len(plan):
        raise ValueError("scenario recipe event count differs")
    for revision, (event, (target, proof, skip, assessment)) in enumerate(
        zip(events, plan, strict=True)
    ):
        expected = LifecycleCommand(
            uuid5(run.run_id, "retained-scenario-review:1:" + target),
            revision,
            target,
            "policy" if target == "PLAN_APPROVED" else "harness",
            POLICY_NAME,
            event.command.at,
            proof,
            skip,
            assessment,
        )
        if event.command != expected:
            raise ValueError("scenario recipe command differs from its verified tool receipt")


def _check_failure(
    run: HarnessRun,
    events: tuple[LifecycleEvent, ...],
    final: object,
    transcript: object,
    request: ScenarioRequest,
    source: CompletedRun,
    artifacts: ArtifactStore,
) -> None:
    failure = require_fields(
        final,
        {"recipe", "recipe_version", "transcript", "failed_tool", "error_category", "source_run"},
    )
    if (
        failure["recipe"] != POLICY_NAME
        or failure["recipe_version"] != "1"
        or failure["source_run"] != source.to_dict()
    ):
        raise ValueError("recipe failure source binding differs")
    body = require_fields(
        transcript,
        {
            "schema_version",
            "workflow",
            "workflow_version",
            "status",
            "steps",
            "receipts",
            "unexecuted_tools",
            "verification_scope",
            "durable_research_run",
        },
    )
    names = [n for n in TOOLS if n != "admit_historical_results" or request.kind != "fx-stock"]
    parameters = _configuration(request, source)
    if (
        body["schema_version"] != "1"
        or body["workflow"] != "controlled_sequential_tools"
        or body["workflow_version"] != "1"
        or body["status"] != "FAILED"
        or body["steps"]
        != [{"tool": n, "version": "1", "parameters": read_json(parameters)} for n in names]
        or body["durable_research_run"] is not False
        or body["verification_scope"] != "execution_order_and_artifact_integrity_not_domain_truth"
    ):
        raise ValueError("recipe failure plan binding differs")
    raw = body["receipts"]
    if not isinstance(raw, list) or not 1 <= len(raw) <= len(names):
        raise ValueError("recipe failure receipts required")
    receipts = []
    for index, value in enumerate(raw):
        item = require_fields(
            value,
            {
                "tool",
                "version",
                "parameters_digest",
                "artifact",
                "gate",
                "reason",
                "error_category",
            },
        )
        if (
            item["tool"] != names[index]
            or item["version"] != "1"
            or item["parameters_digest"] != sha256(parameters).hexdigest()
        ):
            raise ValueError("recipe failure receipt binding differs")
        if index == len(raw) - 1:
            if (
                item["gate"] != "failed"
                or item["artifact"] is not None
                or item["reason"] != "tool_execution_failed"
                or not isinstance(item["error_category"], str)
                or item["error_category"] not in {"ValueError", "OSError", "Exception"}
                or failure["failed_tool"] != item["tool"]
                or failure["error_category"] != item["error_category"]
            ):
                raise ValueError("recipe failed receipt differs")
            continue
        ref = artifact_ref(item["artifact"])
        if ref.size > 262144 or item["gate"] != "pass" or item["error_category"] is not None:
            raise ValueError("recipe prior receipt differs")
        retain_verified(artifacts.read(ref), RetainedArtifacts(artifacts))
        receipts.append(
            StepReceipt(
                names[index],
                "1",
                sha256(parameters).hexdigest(),
                ref,
                "pass",
                require_string(item["reason"]),
            )
        )
    if body["unexecuted_tools"] != names[len(raw) :]:
        raise ValueError("recipe failure unexecuted tools differ")
    _check_recipe_events(
        run,
        events[:-1],
        request,
        source,
        tuple(receipts),
        "FAILED",
        None,
        RetainedArtifacts(artifacts),
    )


def _open(
    attempt: UUID,
    request: ScenarioRequest,
    source: CompletedRun,
    artifacts: ArtifactStore,
    repository: ScenarioLifecycleRepository,
) -> HarnessRun:
    identifier(attempt)
    configuration = retain_verified(_configuration(request, source), artifacts)
    policy = _policy(request)
    prior = repository.find_creation(attempt)
    if prior is not None:
        if prior.configuration != configuration or prior.policy != policy:
            raise ValueError("scenario creation attempt conflict")
        return prior
    try:
        return LifecycleService(artifacts, repository).create(
            attempt, configuration, policy, at=datetime.now(UTC)
        )
    except ValueError:
        prior = repository.find_creation(attempt)
        if prior is None or prior.configuration != configuration or prior.policy != policy:
            raise
        return prior


def _controller(
    request: ScenarioRequest,
    source: CompletedRun,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    calendar: MarketCalendar,
) -> WorkflowController:
    parameters = _configuration(request, source)
    names = tuple(
        name for name in TOOLS if name != "admit_historical_results" or request.kind != "fx-stock"
    )
    verified: dict[str, Any] = {}

    def result(
        tool: str,
        fields: dict[str, Any],
        gate: str = "pass",
        reason: str = "source_reference_admitted",
    ) -> ToolOutcome:
        value = {
            "schema_version": "1",
            "recipe_version": "1",
            "tool": tool,
            "source_run_id": str(source.run_id),
            "source_report": asdict(source.report),
            "point_in_time_eligible": False,
            "committed_evidence": [],
            **fields,
        }
        return ToolOutcome(retain_verified(canonical_json(value), artifacts), gate, reason)

    def reproduce(payload: bytes, prior: tuple[StepReceipt, ...]) -> ToolOutcome:
        fresh, report = reproduce_scenario_source(
            request.kind,
            request.source_run_id,
            request.as_of,
            request.descriptive,
            artifacts,
            research,
            calendar=calendar,
        )
        if fresh != source:
            raise ValueError("recipe source changed during reproduction")
        verified.update(report)
        return result(
            names[0],
            {
                "workflow": report["workflow"],
                "workflow_version": report["workflow_version"],
                "calculation_version": report["calculation_version"],
                "mode": report["mode"],
                "as_of": report["parameters"]["as_of"],
                "source_reproduced": True,
            },
        )

    def quality(payload: bytes, prior: tuple[StepReceipt, ...]) -> ToolOutcome:
        blocked = verified["blocked_reasons"]
        if not isinstance(blocked, list) or any(not isinstance(v, str) for v in blocked):
            raise ValueError("source quality reasons required")
        if blocked:
            if (
                verified["assessment"] != "BLOCKED_BY_DATA_QUALITY"
                or verified["analytical_state"] != "ANALYSIS_UNSAFE"
                or verified["measurements"] is not None
            ):
                raise ValueError("source blocked assessment differs")
        elif (
            verified["assessment"] != "INCONCLUSIVE"
            or verified["analytical_state"] != "INVESTIGATE"
            or not isinstance(verified["measurements"], dict)
        ):
            raise ValueError("source descriptive assessment differs")
        return result(
            names[1],
            {
                "blocked_reasons": blocked,
                "mode": verified["mode"],
                "source_assessment": verified["assessment"],
                "analytical_state": verified["analytical_state"],
            },
            "blocked" if blocked else "pass",
            "source_quality_blocked" if blocked else "descriptive_source_only",
        )

    def analysis(payload: bytes, prior: tuple[StepReceipt, ...]) -> ToolOutcome:
        return result(
            "admit_scenario_analysis",
            {
                "measurement_pointer": "/measurements",
                "scope": "retained_measurements_not_new_analysis_or_signal",
            },
        )

    def historical(payload: bytes, prior: tuple[StepReceipt, ...]) -> ToolOutcome:
        return result(
            "admit_historical_results",
            {
                "measurement_pointer": "/measurements",
                "evaluation_kind": "retained_event_study_not_executable_strategy_backtest",
            },
        )

    def candidates(payload: bytes, prior: tuple[StepReceipt, ...]) -> ToolOutcome:
        return result(
            "assemble_scenario_candidates",
            {
                "candidate_references": [
                    {"report": asdict(source.report), "pointer": "/measurements"}
                ],
                "receipt_references": [asdict(r.artifact) for r in prior if r.artifact is not None],
            },
        )

    def risk(payload: bytes, prior: tuple[StepReceipt, ...]) -> ToolOutcome:
        return result(
            "review_scenario_risk",
            {
                "assessment": "INCONCLUSIVE",
                "analytical_state": "INVESTIGATE",
                "warnings": [
                    "source_eligibility_not_upgraded",
                    "candidate_references_are_not_committed_evidence",
                    "no_full_question_adjudication_or_model_explanation",
                ],
            },
            "inconclusive",
            "descriptive_evidence_only",
        )

    handlers = dict(
        zip(TOOLS, (reproduce, quality, analysis, historical, candidates, risk), strict=True)
    )
    return WorkflowController(
        tuple(WorkflowStep(name, "1", parameters) for name in names),
        {name: handlers[name] for name in names},
        artifacts,
    )


def _advance(
    service: LifecycleService,
    run: HarnessRun,
    target: str,
    proof: ArtifactRef,
    *,
    skip: str | None = None,
    assessment: str | None = None,
) -> bool:
    current = service.repository.get(run.run_id)
    if current.state in TERMINAL:
        return False
    if current.state == "HUMAN_REVIEW_PENDING" and target == "FAILED":
        return False
    attempt = uuid5(run.run_id, "retained-scenario-review:1:" + target)
    prior = service.repository.find_event(attempt)
    revision = (
        "QUESTION_VALIDATED",
        "PLAN_APPROVED",
        "DATA_ACQUIRED",
        "DATA_QUALITY_CHECKED",
        "ANALYSIS_EXECUTED",
        "HISTORICAL_EVALUATION_EXECUTED",
        "EVIDENCE_ASSEMBLED",
        "RISK_REVIEWED",
        "AI_EXPLANATION_GENERATED",
        "CLAIMS_VERIFIED",
        "HUMAN_REVIEW_PENDING",
    )
    expected = current.revision if target == "FAILED" else revision.index(target)
    command = LifecycleCommand(
        attempt,
        expected,
        target,
        "policy" if target == "PLAN_APPROVED" else "harness",
        POLICY_NAME,
        prior.command.at
        if prior
        else max(datetime.now(UTC), current.last_event_at or current.created_at),
        proof,
        skip,
        assessment,
    )
    try:
        service.advance(run.run_id, command)
    except ValueError:
        retained = service.repository.find_event(attempt)
        if retained is not None and replace(command, at=retained.command.at) == retained.command:
            service.advance(run.run_id, retained.command)
        elif service.repository.get(run.run_id).state in TERMINAL or (
            target == "FAILED"
            and service.repository.get(run.run_id).state == "HUMAN_REVIEW_PENDING"
        ):
            return False
        else:
            raise
    return True


def review_scenario(
    attempt_id: UUID,
    request: ScenarioRequest,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    lifecycle: ScenarioLifecycleRepository,
    *,
    calendar: MarketCalendar,
) -> HarnessRun:
    source, _ = read_scenario_source(
        request.kind,
        request.source_run_id,
        request.as_of,
        request.descriptive,
        artifacts,
        research,
        calendar=calendar,
    )
    run = _open(attempt_id, request, source, artifacts, lifecycle)
    service = LifecycleService(artifacts, lifecycle)
    current, _ = service.inspect(run.run_id)
    if current.state in TERMINAL or current.state == "HUMAN_REVIEW_PENDING":
        inspect_scenario_review(run.run_id, artifacts, research, lifecycle, calendar=calendar)
        return current
    proof = _initial_proof(request, source, artifacts)
    for stage in ("QUESTION_VALIDATED", "PLAN_APPROVED"):
        if not _advance(service, run, stage, proof):
            return lifecycle.get(run.run_id)
    control = _controller(request, source, artifacts, research, calendar)
    stage_for = {
        "reproduce_scenario_source": "DATA_ACQUIRED",
        "check_scenario_quality": "DATA_QUALITY_CHECKED",
        "admit_scenario_analysis": "ANALYSIS_EXECUTED",
        "admit_historical_results": "HISTORICAL_EVALUATION_EXECUTED",
        "assemble_scenario_candidates": "EVIDENCE_ASSEMBLED",
        "review_scenario_risk": "RISK_REVIEWED",
    }
    names = tuple(n for n in TOOLS if n != "admit_historical_results" or request.kind != "fx-stock")
    for name in names:
        if lifecycle.get(run.run_id).state in TERMINAL:
            return lifecycle.get(run.run_id)
        receipt = control.execute(name, _configuration(request, source))
        if receipt.gate == "failed":
            committed = lifecycle.find_event(
                uuid5(run.run_id, "retained-scenario-review:1:" + stage_for[name])
            )
            if committed is not None:
                return lifecycle.get(run.run_id)
            transcript = control.publish()
            failure = retain_verified(
                canonical_json(
                    {
                        "recipe": POLICY_NAME,
                        "recipe_version": "1",
                        "transcript": asdict(transcript),
                        "failed_tool": name,
                        "error_category": receipt.error_category,
                        "source_run": source.to_dict(),
                    }
                ),
                artifacts,
            )
            _advance(service, run, "FAILED", failure)
            return lifecycle.get(run.run_id)
        assert receipt.artifact is not None
        blocked = receipt.gate == "blocked"
        if not _advance(
            service,
            run,
            stage_for[name],
            receipt.artifact,
            assessment="BLOCKED_BY_DATA_QUALITY"
            if blocked
            else "INCONCLUSIVE"
            if name == "review_scenario_risk"
            else None,
        ):
            return lifecycle.get(run.run_id)
        if blocked:
            diagnostic = _diagnostic_proof(source, receipt.artifact, artifacts)
            for target in (
                "ANALYSIS_EXECUTED",
                "HISTORICAL_EVALUATION_EXECUTED",
                "EVIDENCE_ASSEMBLED",
                "RISK_REVIEWED",
            ):
                if not _advance(
                    service,
                    run,
                    target,
                    diagnostic,
                    skip="quality_block"
                    if target in {"ANALYSIS_EXECUTED", "HISTORICAL_EVALUATION_EXECUTED"}
                    else None,
                ):
                    return lifecycle.get(run.run_id)
            break
        if (
            name == "admit_scenario_analysis"
            and request.kind == "fx-stock"
            and not _advance(
                service,
                run,
                "HISTORICAL_EVALUATION_EXECUTED",
                receipt.artifact,
                skip="policy_omits_stage",
            )
        ):
            return lifecycle.get(run.run_id)
    transcript = control.publish()
    final_proof = _final_proof(source, transcript, artifacts)
    blocked = lifecycle.get(run.run_id).assessment == "BLOCKED_BY_DATA_QUALITY"
    for target in ("AI_EXPLANATION_GENERATED", "CLAIMS_VERIFIED", "HUMAN_REVIEW_PENDING"):
        if not _advance(
            service,
            run,
            target,
            final_proof,
            skip=("quality_block" if blocked else "policy_omits_stage")
            if target != "HUMAN_REVIEW_PENDING"
            else None,
        ):
            break
    return lifecycle.get(run.run_id)


def inspect_scenario_review(
    run_id: UUID,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    lifecycle: ScenarioLifecycleRepository,
    *,
    calendar: MarketCalendar,
) -> dict[str, Any]:
    service = LifecycleService(artifacts, lifecycle)
    run, events = service.inspect(run_id)
    config = require_fields(
        read_json(artifacts.read(run.configuration)),
        {"workflow", "workflow_version", "request", "source_run"},
    )
    if config["workflow"] != POLICY_NAME or config["workflow_version"] != "1":
        raise ValueError("unsupported scenario recipe configuration")
    request = ScenarioRequest.from_dict(config["request"])
    if run.policy != _policy(request):
        raise ValueError("scenario recipe policy differs")
    source_value = require_fields(
        config["source_run"], {"run_id", "attempt_id", "snapshot_ids", "report"}
    )
    artifact_ref(source_value["report"])
    source = CompletedRun.from_dict(source_value)
    if source.run_id != request.source_run_id:
        raise ValueError("scenario source identity differs")
    if canonical_json(config) != _configuration(request, source):
        raise ValueError("scenario recipe configuration is not canonical")
    transcript = None
    own_failure = (
        bool(events)
        and events[-1].command.actor_id == POLICY_NAME
        and events[-1].command.actor_role == "harness"
        and events[-1].command.attempt_id == uuid5(run.run_id, "retained-scenario-review:1:FAILED")
    )
    if run.state == "HUMAN_REVIEW_PENDING" or (run.state == "FAILED" and own_failure):
        proof = events[-1].command.artifact
        if proof is None:
            raise ValueError("recipe terminal proof required")
        final = read_json(artifacts.read(proof))
        final = require_fields(
            final,
            {
                "recipe",
                "recipe_version",
                "transcript",
                "failed_tool",
                "error_category",
                "source_run",
            }
            if run.state == "FAILED"
            else {
                "recipe",
                "recipe_version",
                "transcript",
                "source_run",
                "committed_evidence",
                "point_in_time_eligible",
            },
        )
        ref = artifact_ref(final["transcript"])
        if ref.size > 4 * 1024 * 1024:
            raise ValueError("scenario transcript size limit")
        payload = artifacts.read(ref)
        if retain_verified(payload, RetainedArtifacts(artifacts)) != ref:
            raise ValueError("scenario transcript integrity mismatch")
        transcript = read_json(payload)
        if run.state == "HUMAN_REVIEW_PENDING":
            control = _controller(request, source, RetainedArtifacts(artifacts), research, calendar)
            for step in TOOLS:
                if step == "admit_historical_results" and request.kind == "fx-stock":
                    continue
                if control.status not in {"READY", "RUNNING"}:
                    break
                control.execute(step, _configuration(request, source))
            if control.publish() != ref:
                raise ValueError("scenario transcript differs from retained source reproduction")
            _check_recipe_events(
                run,
                events,
                request,
                source,
                control.receipts,
                control.status,
                ref,
                RetainedArtifacts(artifacts),
            )
        else:
            _check_failure(run, events, final, transcript, request, source, artifacts)
    return {
        "run": run.to_dict(),
        "source_run": source.to_dict(),
        "transcript": transcript,
        "committed_evidence": [],
        "point_in_time_eligible": False,
        "analytical_state": None
        if run.state != "HUMAN_REVIEW_PENDING"
        else "ANALYSIS_UNSAFE"
        if run.assessment == "BLOCKED_BY_DATA_QUALITY"
        else "INVESTIGATE"
        if run.assessment == "INCONCLUSIVE"
        else None,
        "verification_scope": "retained_scenario_reproduction_and_lifecycle_not_source_approval"
        if run.state == "HUMAN_REVIEW_PENDING"
        else "lifecycle_and_diagnostic_integrity_only",
    }
