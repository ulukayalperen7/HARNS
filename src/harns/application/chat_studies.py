"""One explicitly configured financial action per local conversation turn."""

from collections.abc import Callable
from copy import deepcopy
from datetime import date
from typing import Any
from uuid import UUID, uuid4

from harns.analytics.technical_events import TechnicalEventConfig
from harns.analytics.weekday import WeekdayConfig
from harns.application.chat_context import ChatSelection
from harns.application.local_chat import ChatCancellation
from harns.application.operation_records import StudyOperation
from harns.application.study_operations import StudyOperations
from harns.application.technical_requests import TechnicalRequest
from harns.application.verification import require_decimal, require_fields, require_string
from harns.application.weekday_requests import WeekdayRequest
from harns.domain.reference import identifier

_TECHNICAL_PRESET = "technical-catalog:1"
_PREREQUISITES = [
    "Select one retained price snapshot.",
    "Configure Analysis for this message with explicit start, split, cutoff and mode.",
    "Weekday analysis also requires explicit per-side transaction cost in basis points.",
]


def _identity(value: object) -> str:
    identity = UUID(require_string(value))
    identifier(identity)
    return str(identity)


def _parse(
    value: object, selection: ChatSelection | None
) -> tuple[str, dict[str, Any], dict[str, str]]:
    if not isinstance(value, dict) or value.get("kind") not in {"weekday", "technical"}:
        raise ValueError("Configure a weekday or technical study for this message.")
    kind = value["kind"]
    fields = {"kind", "snapshot_id", "start", "split", "as_of", "descriptive", "origin"}
    document = require_fields(
        value, fields | ({"per_side_cost_bps"} if kind == "weekday" else {"preset"})
    )
    snapshot_id = _identity(document["snapshot_id"])
    if selection is None or selection.snapshot_ids != (snapshot_id,):
        raise ValueError("The study must use the single selected source for this turn.")
    origin = require_fields(document["origin"], {"conversation_id", "turn_id"})
    bound_origin = {key: _identity(origin[key]) for key in ("conversation_id", "turn_id")}
    bound_origin["handoff_id"] = str(uuid4())
    start, split, as_of = (
        date.fromisoformat(require_string(document[key])) for key in ("start", "split", "as_of")
    )
    mode = document["descriptive"]
    if type(mode) is not bool:
        raise ValueError("Explicit study mode required.")
    if kind == "weekday":
        request = WeekdayRequest(
            UUID(snapshot_id),
            WeekdayConfig(start, split, as_of, require_decimal(document["per_side_cost_bps"])),
            mode,
        ).to_dict()
    else:
        if document["preset"] != _TECHNICAL_PRESET:
            raise ValueError("Unsupported technical preset.")
        request = TechnicalRequest(
            UUID(snapshot_id), TechnicalEventConfig(start, split, as_of), mode
        ).to_dict()
    return kind, request, bound_origin


class ChatStudies:
    """Create isolated server-owned study scopes; no client stream identity grants authority."""

    def __init__(
        self,
        operations: StudyOperations,
        evidence: Callable[[str], dict[str, Any]] | None = None,
    ) -> None:
        self.operations, self.evidence = operations, evidence

    def __call__(
        self,
        value: object,
        selection: ChatSelection | None,
        cancellation: ChatCancellation,
        emit: Callable[[dict[str, object]], None] | None,
    ) -> "ChatStudyTurn":
        return ChatStudyTurn(self, value, selection, cancellation, emit)


class ChatStudyTurn:
    def __init__(
        self,
        owner: ChatStudies,
        value: object,
        selection: ChatSelection | None,
        cancellation: ChatCancellation,
        emit: Callable[[dict[str, object]], None] | None,
    ) -> None:
        self._owner, self._cancellation, self._emit = owner, cancellation, emit
        self._submission = uuid4()
        self._operation: StudyOperation | None = None
        self._kind: str | None
        self._request: dict[str, Any] | None
        self._origin: dict[str, str] | None
        self._kind, self._request, self._origin = (
            (None, None, None) if value is None else _parse(deepcopy(value), selection)
        )
        self.tools: list[dict[str, Any]] = []
        self.context: dict[str, object] = {
            "available": False,
            "prerequisites": list(_PREREQUISITES),
        }
        if self._kind is not None:
            name = "analyze_" + self._kind
            self.tools = [
                {
                    "type": "function",
                    "function": {
                        "name": name,
                        "description": "Run the user's pinned "
                        + self._kind
                        + " study for this message. No settings may be changed. "
                        "Repeated calls reuse one operation. Strict blocks stay blocked; "
                        "descriptive results remain conditional. Returns a durable "
                        "operation and saved run, not approved advice.",
                        "parameters": {
                            "type": "object",
                            "properties": {},
                            "additionalProperties": False,
                        },
                    },
                }
            ]
            self.context = {
                "available": True,
                "action": name,
                "request": deepcopy(self._request),
                "preset": _TECHNICAL_PRESET if self._kind == "technical" else "weekday-pattern:1",
                "prerequisites": [
                    "Source bounds, quality, cutoff and fixed workflow checks apply at dispatch."
                ],
            }

    def _view(self, *, uncertain: bool = False) -> dict[str, Any]:
        operation = self._operation
        assert operation is not None
        try:
            view = self._owner.operations.inspect(operation.operation_id)
        except Exception:
            view = {
                "operation": operation.to_dict(),
                "status": "UNVERIFIED",
                "signal": None,
                "run": None,
                "financial_receipt": None,
                "error": {
                    "code": "uncertain_operation",
                    "message": "Check this saved operation in History; "
                    "its outcome could not be resolved.",
                },
            }
        view["report"] = None
        if (
            uncertain
            and view["error"] is None
            and view["status"] not in {"RETAINED", "CANCELLED_BEFORE_DISPATCH"}
        ):
            view["error"] = {
                "code": "uncertain_operation",
                "message": "Reconcile this same saved operation in History; "
                "do not create a replacement request.",
            }
        if self._emit is not None:
            self._emit({"type": "operation", "operation": deepcopy(view)})
        return view

    def dispatch(self, name: str, arguments: dict[str, object]) -> dict[str, Any]:
        if self._kind is None or name != "analyze_" + self._kind or arguments:
            raise ValueError("The call does not match this turn's configured study.")
        self._cancellation._check()
        try:
            if self._operation is None:
                self._operation = self._owner.operations.register(
                    self._submission, self._kind, self._request, self._origin
                )
            self._view()
            self._owner.operations.execute(
                self._operation.operation_id, dispatch_guard=self._cancellation.dispatch
            )
        except Exception:
            if self._operation is None:
                self._operation = self._owner.operations.operations.find_submission(
                    self._submission
                )
            if self._operation is None:
                return {
                    "error": {
                        "code": "study_not_registered",
                        "message": "The configured study could not be registered or resolved. "
                        "Check source bounds, dates, mode and History before retrying.",
                    }
                }
            if self._cancellation.cancelled:
                receipt = self._owner.operations.operations.get(self._operation.operation_id)
                if receipt.signal is None:
                    self._owner.operations.cancel(self._operation.operation_id)
            return self._view(uncertain=True)
        view = self._view()
        if (
            view["status"] == "RETAINED"
            and view["run"] is not None
            and self._owner.evidence is not None
        ):
            try:
                view["evidence"] = self._owner.evidence(view["run"]["run_id"])
            except Exception:
                view["evidence"] = {
                    "error": "Inspect the saved run for its evidence; "
                    "no explanation has been verified."
                }
        return view
