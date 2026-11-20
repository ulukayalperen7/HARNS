"""Trusted lifecycle control; actor attribution does not authenticate external callers."""

import re
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any, Protocol, Self
from uuid import UUID, uuid4

from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.application.verification import artifact_ref, read_json, require_fields, require_string
from harns.domain.reference import identifier

STAGES = (
    "CREATED",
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
    "CLOSED",
)
ASSESSMENTS = frozenset(
    {"SUPPORTED", "WEAKLY_SUPPORTED", "CONTRADICTED", "INCONCLUSIVE", "BLOCKED_BY_DATA_QUALITY"}
)
TERMINAL = frozenset({"FAILED", "CANCELLED", "CLOSED"})
MAX_ARTIFACT_BYTES = 16 * 1024 * 1024
REVIEW_CLOSURE_ACTOR = "macos-device-owner"


def _code(value: str) -> None:
    if not isinstance(value, str) or re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", value) is None:
        raise ValueError("bounded lifecycle identifier required")


def _instant(value: datetime) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("aware lifecycle timestamp required")
    return value.astimezone(UTC)


def _boolean(value: object) -> bool:
    if type(value) is not bool:
        raise ValueError("boolean lifecycle policy required")
    return value


def _revision(value: object) -> int:
    if type(value) is not int:
        raise ValueError("integer lifecycle revision required")
    return value


def _optional_string(value: object) -> str | None:
    return require_string(value) if value is not None else None


@dataclass(frozen=True)
class HarnessPolicy:
    name: str
    version: str
    require_history: bool
    require_ai: bool
    rules_version: str = "1"

    def __post_init__(self) -> None:
        _code(self.name)
        _code(self.version)
        if type(self.require_history) is not bool or type(self.require_ai) is not bool:
            raise ValueError("explicit boolean stage policies required")
        if self.rules_version != "1":
            raise ValueError("unsupported lifecycle transition rules version")

    @classmethod
    def from_dict(cls, value: object) -> Self:
        v = require_fields(
            value, {"name", "version", "require_history", "require_ai", "rules_version"}
        )
        return cls(
            require_string(v["name"]),
            require_string(v["version"]),
            _boolean(v["require_history"]),
            _boolean(v["require_ai"]),
            require_string(v["rules_version"]),
        )


@dataclass(frozen=True)
class HarnessRun:
    run_id: UUID
    creation_attempt: UUID
    configuration: ArtifactRef
    policy: HarnessPolicy
    created_at: datetime
    state: str = "CREATED"
    revision: int = 0
    assessment: str | None = None
    last_event_at: datetime | None = None

    def __post_init__(self) -> None:
        identifier(self.run_id)
        identifier(self.creation_attempt)
        artifact_ref(asdict(self.configuration))
        if not isinstance(self.policy, HarnessPolicy):
            raise ValueError("typed lifecycle policy required")
        object.__setattr__(self, "created_at", _instant(self.created_at))
        if self.last_event_at is not None:
            object.__setattr__(self, "last_event_at", _instant(self.last_event_at))
            if self.last_event_at < self.created_at:
                raise ValueError("last event precedes creation timestamp")
        if self.state not in {*STAGES, "FAILED", "CANCELLED"}:
            raise ValueError("unknown lifecycle state")
        if type(self.revision) is not int or not 0 <= self.revision <= len(STAGES):
            raise ValueError("bounded lifecycle revision required")
        if self.assessment is not None and self.assessment not in ASSESSMENTS:
            raise ValueError("unknown research assessment")

    def identity_dict(self) -> dict[str, Any]:
        return {
            "creation_attempt": str(self.creation_attempt),
            "configuration": asdict(self.configuration),
            "policy": asdict(self.policy),
            "created_at": self.created_at.isoformat(),
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "1",
            "run_id": str(self.run_id),
            **self.identity_dict(),
            "state": self.state,
            "revision": self.revision,
            "assessment": self.assessment,
            "last_event_at": self.last_event_at.isoformat() if self.last_event_at else None,
        }

    @classmethod
    def from_dict(cls, value: object) -> Self:
        v = require_fields(
            value,
            {
                "schema_version",
                "run_id",
                "creation_attempt",
                "configuration",
                "policy",
                "created_at",
                "state",
                "revision",
                "assessment",
                "last_event_at",
            },
        )
        if v["schema_version"] != "1":
            raise ValueError("unsupported lifecycle schema")
        return cls(
            UUID(require_string(v["run_id"])),
            UUID(require_string(v["creation_attempt"])),
            artifact_ref(v["configuration"]),
            HarnessPolicy.from_dict(v["policy"]),
            datetime.fromisoformat(require_string(v["created_at"])),
            require_string(v["state"]),
            _revision(v["revision"]),
            _optional_string(v["assessment"]),
            datetime.fromisoformat(require_string(v["last_event_at"]))
            if v["last_event_at"] is not None
            else None,
        )


@dataclass(frozen=True)
class LifecycleCommand:
    attempt_id: UUID
    expected_revision: int
    target: str
    actor_role: str
    actor_id: str
    at: datetime
    artifact: ArtifactRef | None
    skip_reason: str | None = None
    assessment: str | None = None

    def __post_init__(self) -> None:
        identifier(self.attempt_id)
        if type(self.expected_revision) is not int or not 0 <= self.expected_revision < len(STAGES):
            raise ValueError("bounded expected revision required")
        if self.target not in {*STAGES, "FAILED", "CANCELLED"}:
            raise ValueError("unknown target lifecycle state")
        if self.actor_role not in {"harness", "human", "policy"}:
            raise ValueError("untrusted lifecycle actor role")
        _code(self.actor_id)
        object.__setattr__(self, "at", _instant(self.at))
        if self.artifact is not None:
            artifact_ref(asdict(self.artifact))
        if self.skip_reason is not None:
            _code(self.skip_reason)
        if self.assessment is not None and self.assessment not in ASSESSMENTS:
            raise ValueError("unknown research assessment")

    def to_dict(self) -> dict[str, Any]:
        return {**asdict(self), "attempt_id": str(self.attempt_id), "at": self.at.isoformat()}

    @classmethod
    def from_dict(cls, value: object) -> Self:
        v = require_fields(
            value,
            {
                "attempt_id",
                "expected_revision",
                "target",
                "actor_role",
                "actor_id",
                "at",
                "artifact",
                "skip_reason",
                "assessment",
            },
        )
        return cls(
            UUID(require_string(v["attempt_id"])),
            _revision(v["expected_revision"]),
            require_string(v["target"]),
            require_string(v["actor_role"]),
            require_string(v["actor_id"]),
            datetime.fromisoformat(require_string(v["at"])),
            artifact_ref(v["artifact"]) if v["artifact"] is not None else None,
            _optional_string(v["skip_reason"]),
            _optional_string(v["assessment"]),
        )


def next_run(current: HarnessRun, command: LifecycleCommand) -> HarnessRun:
    if current.state in TERMINAL:
        raise ValueError("lifecycle is terminal")
    if current.revision != command.expected_revision:
        raise ValueError("lifecycle revision conflict")
    if command.at < (current.last_event_at or current.created_at):
        raise ValueError("event timestamp precedes recorded lifecycle time")
    target = command.target
    if target in {"FAILED", "CANCELLED"}:
        if (
            command.actor_role not in {"harness", "human"}
            or command.skip_reason is not None
            or command.assessment is not None
        ):
            raise ValueError("invalid terminal lifecycle command")
        return replace(
            current, state=target, revision=current.revision + 1, last_event_at=command.at
        )
    if target == "CLOSED":
        if (
            current.state != "HUMAN_REVIEW_PENDING"
            or current.assessment != "INCONCLUSIVE"
            or command.actor_role != "human"
            or command.actor_id != REVIEW_CLOSURE_ACTOR
            or command.artifact is None
            or command.skip_reason is not None
            or command.assessment is not None
        ):
            raise ValueError("authenticated human review closure requires a pending study")
        return replace(
            current, state=target, revision=current.revision + 1, last_event_at=command.at
        )
    if target != STAGES[STAGES.index(current.state) + 1]:
        raise ValueError("lifecycle stage order differs")
    if target == "PLAN_APPROVED":
        if command.actor_role not in {"human", "policy"}:
            raise ValueError("plan approval requires human or recorded policy attribution")
    elif command.actor_role != "harness":
        raise ValueError("stage completion requires harness attribution")
    if command.artifact is None:
        raise ValueError("stage artifact required")
    blocked = current.assessment == "BLOCKED_BY_DATA_QUALITY"
    omitted = (
        target == "HISTORICAL_EVALUATION_EXECUTED" and not current.policy.require_history
    ) or (
        target in {"AI_EXPLANATION_GENERATED", "CLAIMS_VERIFIED"} and not current.policy.require_ai
    )
    blocked_stage = blocked and target in {
        "ANALYSIS_EXECUTED",
        "HISTORICAL_EVALUATION_EXECUTED",
        "AI_EXPLANATION_GENERATED",
        "CLAIMS_VERIFIED",
    }
    if (command.skip_reason is not None) != (omitted or blocked_stage):
        raise ValueError("stage skip must match pinned policy or data block")
    expected_reason = "quality_block" if blocked_stage else "policy_omits_stage"
    if command.skip_reason is not None and command.skip_reason != expected_reason:
        raise ValueError("stage skip reason differs from its cause")
    assessment = current.assessment
    if command.assessment is not None:
        if (
            target == "DATA_QUALITY_CHECKED"
            and command.assessment == "BLOCKED_BY_DATA_QUALITY"
            or target == "RISK_REVIEWED"
            and (assessment is None or assessment == command.assessment)
        ):
            assessment = command.assessment
        else:
            raise ValueError("assessment assignment or upgrade forbidden")
    if target == "RISK_REVIEWED" and assessment is None:
        raise ValueError("risk review requires recorded research assessment")
    return replace(
        current,
        state=target,
        revision=current.revision + 1,
        assessment=assessment,
        last_event_at=command.at,
    )


@dataclass(frozen=True)
class LifecycleEvent:
    command: LifecycleCommand
    before: HarnessRun
    after: HarnessRun

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "1",
            "command": self.command.to_dict(),
            "before": self.before.to_dict(),
            "after": self.after.to_dict(),
        }

    @classmethod
    def from_dict(cls, value: object) -> Self:
        v = require_fields(value, {"schema_version", "command", "before", "after"})
        if v["schema_version"] != "1":
            raise ValueError("unsupported lifecycle event schema")
        result = cls(
            LifecycleCommand.from_dict(v["command"]),
            HarnessRun.from_dict(v["before"]),
            HarnessRun.from_dict(v["after"]),
        )
        check_event(result)
        return result


def check_event(event: LifecycleEvent) -> None:
    if next_run(event.before, event.command) != event.after:
        raise ValueError("lifecycle event does not reproduce")


def closure_receipt(review: object) -> bytes:
    return canonical_json({"schema_version": "1", "closing_review": review})


def check_closure_review(event: LifecycleEvent, value: object) -> None:
    review = require_fields(
        value,
        {
            "review_id",
            "run_id",
            "attempt_id",
            "previous_review_id",
            "disposition",
            "note",
            "reviewer",
            "at",
            "interpretation_result_digest",
        },
    )
    command = event.command
    proof = closure_receipt(review)
    if (
        command.target != "CLOSED"
        or command.artifact is None
        or review["run_id"] != str(event.before.run_id)
        or review["review_id"] != str(command.attempt_id)
        or _instant(datetime.fromisoformat(require_string(review["at"]))) > command.at
        or len(proof) != command.artifact.size
        or sha256(proof).hexdigest() != command.artifact.digest
    ):
        raise ValueError("closure receipt differs from the retained review")


class LifecycleRepository(Protocol):
    def create(self, run: HarnessRun) -> HarnessRun: ...
    def get(self, run_id: UUID) -> HarnessRun: ...
    def find_event(self, attempt_id: UUID) -> LifecycleEvent | None: ...
    def append(self, event: LifecycleEvent) -> LifecycleEvent: ...
    def history(self, run_id: UUID) -> tuple[HarnessRun, tuple[LifecycleEvent, ...]]: ...


class LifecycleService:
    def __init__(self, artifacts: ArtifactStore, repository: LifecycleRepository) -> None:
        self.artifacts, self.repository = artifacts, repository

    def _verify(self, ref: ArtifactRef, *, configuration: bool = False) -> None:
        artifact_ref(asdict(ref))
        limit = 65536 if configuration else MAX_ARTIFACT_BYTES
        if ref.size > limit:
            raise ValueError("lifecycle artifact size limit")
        payload = self.artifacts.read(ref)
        if len(payload) != ref.size or sha256(payload).hexdigest() != ref.digest:
            raise ValueError("lifecycle artifact integrity mismatch")
        if configuration and not isinstance(read_json(payload), dict):
            raise ValueError("lifecycle configuration requires JSON object")

    def create(
        self, attempt_id: UUID, configuration: ArtifactRef, policy: HarnessPolicy, *, at: datetime
    ) -> HarnessRun:
        self._verify(configuration, configuration=True)
        return self.repository.create(HarnessRun(uuid4(), attempt_id, configuration, policy, at))

    def advance(self, run_id: UUID, command: LifecycleCommand) -> LifecycleEvent:
        identifier(run_id)
        if not isinstance(command, LifecycleCommand):
            raise ValueError("typed lifecycle command required")
        if command.target == "CLOSED":
            raise ValueError("human review closure adapter required")
        existing = self.repository.find_event(command.attempt_id)
        if existing is not None:
            return self._retry(run_id, command, existing)
        current = self.repository.get(run_id)
        if current.run_id != run_id:
            raise ValueError("lifecycle run identity mismatch")
        self._verify(current.configuration, configuration=True)
        if command.artifact is not None:
            self._verify(command.artifact)
        try:
            return self.repository.append(
                LifecycleEvent(command, current, next_run(current, command))
            )
        except ValueError:
            retained = self.repository.find_event(command.attempt_id)
            if retained is None:
                raise
            return self._retry(run_id, command, retained)

    def _retry(
        self, run_id: UUID, command: LifecycleCommand, event: LifecycleEvent
    ) -> LifecycleEvent:
        if event.before.run_id != run_id or event.command != command:
            raise ValueError("lifecycle attempt conflict")
        check_event(event)
        self._verify(event.before.configuration, configuration=True)
        if event.command.artifact is not None:
            self._verify(event.command.artifact)
        return event

    def inspect(self, run_id: UUID) -> tuple[HarnessRun, tuple[LifecycleEvent, ...]]:
        identifier(run_id)
        current, events = self.repository.history(run_id)
        if current.run_id != run_id:
            raise ValueError("lifecycle run identity mismatch")
        self._verify(current.configuration, configuration=True)
        expected = replace(
            current, state="CREATED", revision=0, assessment=None, last_event_at=None
        )
        for event in events:
            if event.before != expected:
                raise ValueError("lifecycle event chain mismatch")
            check_event(event)
            if event.command.artifact is not None:
                self._verify(event.command.artifact)
            if event.command.target == "CLOSED":
                assert event.command.artifact is not None
                receipt = require_fields(
                    read_json(self.artifacts.read(event.command.artifact)),
                    {"schema_version", "closing_review"},
                )
                if receipt["schema_version"] != "1":
                    raise ValueError("unsupported review closure receipt")
                check_closure_review(event, receipt["closing_review"])
            expected = event.after
        if expected != current:
            raise ValueError("lifecycle header and history differ")
        return current, events

    def history(self, run_id: UUID) -> tuple[LifecycleEvent, ...]:
        return self.inspect(run_id)[1]
