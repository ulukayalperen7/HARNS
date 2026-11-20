"""Immutable durable command bindings and repository ports for study recovery."""

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Any, Protocol, Self
from uuid import UUID

from harns.application.catchup_requests import CatchUpRequest
from harns.application.disclosure_requests import DisclosureReactionRequest
from harns.application.fx_stock_requests import FxStockRequest
from harns.application.research import CompletedRun
from harns.application.snapshots import ArtifactRef, canonical_json
from harns.application.technical_requests import TechnicalRequest
from harns.application.verification import artifact_ref, read_json, require_fields, require_string
from harns.application.weekday_requests import WeekdayRequest
from harns.domain.reference import identifier


def operation_uuid(value: object) -> UUID:
    result = UUID(require_string(value))
    identifier(result)
    return result


def operation_instant(value: object) -> datetime:
    result = datetime.fromisoformat(require_string(value))
    if result.tzinfo is None or result.utcoffset() is None:
        raise ValueError("operation timestamp must be timezone aware")
    return result.astimezone(UTC)


def canonical_request(kind: str, value: object) -> str:
    if kind == "weekday":
        request = WeekdayRequest.from_dict(value).to_dict()
    elif kind == "technical":
        request = TechnicalRequest.from_dict(value).to_dict()
    elif kind == "catch-up":
        request = CatchUpRequest.from_dict(value).to_dict()
    elif kind == "disclosure-reaction":
        request = DisclosureReactionRequest.from_dict(value).to_dict()
    elif kind == "fx-stock":
        request = FxStockRequest.from_dict(value).to_dict()
    else:
        raise ValueError("unsupported durable study kind")
    encoded = canonical_json(request)
    if len(encoded) > 65536:
        raise ValueError("operation request exceeds 64 KiB")
    return encoded.decode()


def canonical_origin(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, dict) and "follow_up" in value:
        fields = require_fields(value, {"follow_up"})
        link = require_fields(fields["follow_up"], {"parent_run_id", "parent_review_id", "closure"})
        return canonical_json(
            {
                "follow_up": {
                    "parent_run_id": str(operation_uuid(link["parent_run_id"])),
                    "parent_review_id": str(operation_uuid(link["parent_review_id"])),
                    "closure": asdict(artifact_ref(link["closure"])),
                }
            }
        ).decode()
    fields = require_fields(value, {"conversation_id", "turn_id", "handoff_id"})
    return canonical_json({key: str(operation_uuid(item)) for key, item in fields.items()}).decode()


@dataclass(frozen=True)
class StudyOperation:
    operation_id: UUID
    submission_id: UUID
    attempt_id: UUID
    kind: str
    request_json: str
    origin_json: str | None
    configuration: ArtifactRef
    created_at: datetime

    def __post_init__(self) -> None:
        for identity in (self.operation_id, self.submission_id, self.attempt_id):
            identifier(identity)
        if not isinstance(self.request_json, str) or len(self.request_json.encode()) > 65536:
            raise ValueError("bounded operation request required")
        if canonical_request(self.kind, read_json(self.request_json.encode())) != self.request_json:
            raise ValueError("canonical operation request required")
        if self.origin_json is not None:
            if not isinstance(self.origin_json, str) or len(self.origin_json.encode()) > 65536:
                raise ValueError("bounded operation origin required")
            if canonical_origin(read_json(self.origin_json.encode())) != self.origin_json:
                raise ValueError("canonical operation origin required")
        if not isinstance(self.configuration, ArtifactRef):
            raise ValueError("operation configuration reference required")
        if artifact_ref(asdict(self.configuration)).size > 65536:
            raise ValueError("operation configuration exceeds 64 KiB")
        if (
            not isinstance(self.created_at, datetime)
            or self.created_at.tzinfo is None
            or self.created_at.utcoffset() is None
        ):
            raise ValueError("operation timestamp must be timezone aware")

    @property
    def binding(self) -> tuple[UUID, str, str, str | None]:
        return self.submission_id, self.kind, self.request_json, self.origin_json

    def to_dict(self) -> dict[str, Any]:
        return {
            "operation_id": str(self.operation_id),
            "submission_id": str(self.submission_id),
            "attempt_id": str(self.attempt_id),
            "kind": self.kind,
            "request": read_json(self.request_json.encode()),
            "origin": None if self.origin_json is None else read_json(self.origin_json.encode()),
            "configuration": asdict(self.configuration),
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, value: object) -> Self:
        fields = require_fields(
            value,
            {
                "operation_id",
                "submission_id",
                "attempt_id",
                "kind",
                "request",
                "origin",
                "configuration",
                "created_at",
            },
        )
        kind = require_string(fields["kind"])
        return cls(
            operation_uuid(fields["operation_id"]),
            operation_uuid(fields["submission_id"]),
            operation_uuid(fields["attempt_id"]),
            kind,
            canonical_request(kind, fields["request"]),
            canonical_origin(fields["origin"]),
            artifact_ref(fields["configuration"]),
            operation_instant(fields["created_at"]),
        )


@dataclass(frozen=True)
class OperationSignal:
    operation_id: UUID
    action: str
    at: datetime

    def __post_init__(self) -> None:
        identifier(self.operation_id)
        if self.action not in {"dispatch", "cancel"}:
            raise ValueError("invalid operation signal")
        if (
            not isinstance(self.at, datetime)
            or self.at.tzinfo is None
            or self.at.utcoffset() is None
        ):
            raise ValueError("operation timestamp must be timezone aware")

    def to_dict(self) -> dict[str, str]:
        return {
            "operation_id": str(self.operation_id),
            "action": self.action,
            "at": self.at.isoformat(),
        }

    @classmethod
    def from_dict(cls, value: object) -> Self:
        fields = require_fields(value, {"operation_id", "action", "at"})
        return cls(
            operation_uuid(fields["operation_id"]),
            require_string(fields["action"]),
            operation_instant(fields["at"]),
        )


@dataclass(frozen=True)
class OperationReceipt:
    operation: StudyOperation
    signal: OperationSignal | None

    def __post_init__(self) -> None:
        if not isinstance(self.operation, StudyOperation):
            raise ValueError("study operation required")
        if self.signal is not None and (
            not isinstance(self.signal, OperationSignal)
            or self.signal.operation_id != self.operation.operation_id
            or self.signal.at < self.operation.created_at
        ):
            raise ValueError("operation signal differs from its binding")


class OperationRepository(Protocol):
    def register(self, candidate: StudyOperation) -> StudyOperation: ...
    def find_submission(self, submission_id: UUID) -> StudyOperation | None: ...
    def get(self, operation_id: UUID) -> OperationReceipt: ...
    def list_page(self, offset: int, limit: int) -> tuple[OperationReceipt, ...]: ...
    def signal(self, operation_id: UUID, action: str, at: datetime) -> OperationReceipt: ...


class FinancialReceiptLookup(Protocol):
    def find_run_attempt(self, attempt_id: UUID) -> CompletedRun | None: ...
