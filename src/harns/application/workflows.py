"""Pinned in-process tool order; trusted adapters own domain-specific gate semantics."""

import re
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass
from hashlib import sha256

from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.application.verification import artifact_ref, read_json, retain_verified

MAX_PARAMETERS_BYTES = 65536
MAX_OUTPUT_BYTES = 262144


def _identifier(value: str) -> None:
    if not isinstance(value, str) or re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", value) is None:
        raise ValueError("bounded ASCII identifier required")


def _parameters(payload: bytes) -> bytes:
    if not isinstance(payload, bytes) or not 1 <= len(payload) <= MAX_PARAMETERS_BYTES:
        raise ValueError("workflow parameter size limit")
    value = read_json(payload)
    if not isinstance(value, dict):
        raise ValueError("workflow parameters require a JSON object")
    normalized = canonical_json(value)
    if len(normalized) > MAX_PARAMETERS_BYTES:
        raise ValueError("workflow parameter size limit")
    return normalized


@dataclass(frozen=True)
class WorkflowStep:
    tool: str
    version: str
    parameters: bytes

    def __post_init__(self) -> None:
        _identifier(self.tool)
        _identifier(self.version)
        object.__setattr__(self, "parameters", _parameters(self.parameters))


@dataclass(frozen=True)
class ToolOutcome:
    artifact: ArtifactRef
    gate: str
    reason: str


@dataclass(frozen=True)
class StepReceipt:
    tool: str
    version: str
    parameters_digest: str
    artifact: ArtifactRef | None
    gate: str
    reason: str
    error_category: str | None = None


ToolHandler = Callable[[bytes, tuple[StepReceipt, ...]], ToolOutcome]


class WorkflowController:
    """Single-threaded execution control, not a durable ResearchRun or approval authority."""

    def __init__(
        self,
        steps: tuple[WorkflowStep, ...],
        handlers: Mapping[str, ToolHandler],
        artifacts: ArtifactStore,
    ) -> None:
        if (
            not isinstance(steps, tuple)
            or not 1 <= len(steps) <= 32
            or any(not isinstance(step, WorkflowStep) for step in steps)
            or len({step.tool for step in steps}) != len(steps)
            or set(handlers) != {step.tool for step in steps}
            or any(not callable(handler) for handler in handlers.values())
        ):
            raise ValueError("fixed unique steps and exact trusted handler registry required")
        self._steps = steps
        self._handlers = dict(handlers)
        self._artifacts = artifacts
        self._receipts: tuple[StepReceipt, ...] = ()
        self._status = "READY"
        self._running = False

    @property
    def receipts(self) -> tuple[StepReceipt, ...]:
        return self._receipts

    @property
    def status(self) -> str:
        return self._status

    def _check_artifact(self, ref: ArtifactRef) -> None:
        artifact_ref(asdict(ref))
        if ref.size > MAX_OUTPUT_BYTES:
            raise ValueError("workflow output size limit")
        payload = self._artifacts.read(ref)
        if len(payload) != ref.size or sha256(payload).hexdigest() != ref.digest:
            raise ValueError("workflow output integrity mismatch")

    def execute(self, tool: str, parameters: bytes) -> StepReceipt:
        if self._running:
            raise ValueError("workflow callback reentry forbidden")
        normalized = _parameters(parameters)
        for step, receipt in zip(self._steps, self._receipts, strict=False):
            if step.tool == tool and step.parameters == normalized and receipt.gate != "failed":
                assert receipt.artifact is not None
                self._check_artifact(receipt.artifact)
                return receipt
        if self._status not in {"READY", "RUNNING"}:
            raise ValueError("workflow is terminal")
        step = self._steps[len(self._receipts)]
        if tool != step.tool or normalized != step.parameters:
            raise ValueError("tool order or pinned parameters differ")
        digest = sha256(normalized).hexdigest()
        self._running = True
        try:
            outcome = self._handlers[tool](step.parameters, self._receipts)
            if not isinstance(outcome, ToolOutcome) or outcome.gate not in {
                "pass",
                "blocked",
                "inconclusive",
            }:
                raise ValueError("unsupported tool gate")
            _identifier(outcome.reason)
            self._check_artifact(outcome.artifact)
            receipt = StepReceipt(
                tool, step.version, digest, outcome.artifact, outcome.gate, outcome.reason
            )
            self._status = {"blocked": "BLOCKED", "inconclusive": "INCONCLUSIVE"}.get(
                outcome.gate,
                "COMPLETED" if len(self._receipts) + 1 == len(self._steps) else "RUNNING",
            )
        except Exception as error:
            category = (
                "ValueError"
                if isinstance(error, ValueError)
                else "OSError"
                if isinstance(error, OSError)
                else "Exception"
            )
            receipt = StepReceipt(
                tool, step.version, digest, None, "failed", "tool_execution_failed", category
            )
            self._status = "FAILED"
        finally:
            self._running = False
        self._receipts += (receipt,)
        return receipt

    def cancel(self) -> None:
        if self._running:
            raise ValueError("workflow callback reentry forbidden")
        if self._status == "CANCELLED":
            return
        if self._status not in {"READY", "RUNNING"}:
            raise ValueError("workflow is terminal")
        self._status = "CANCELLED"

    def publish(self) -> ArtifactRef:
        if self._running or self._status in {"READY", "RUNNING"}:
            raise ValueError("only terminal workflow transcripts may be published")
        for receipt in self._receipts:
            if receipt.artifact is not None:
                self._check_artifact(receipt.artifact)
        document = {
            "schema_version": "1",
            "workflow": "controlled_sequential_tools",
            "workflow_version": "1",
            "status": self._status,
            "steps": [
                {
                    "tool": step.tool,
                    "version": step.version,
                    "parameters": read_json(step.parameters),
                }
                for step in self._steps
            ],
            "receipts": [asdict(receipt) for receipt in self._receipts],
            "unexecuted_tools": [step.tool for step in self._steps[len(self._receipts) :]],
            "verification_scope": "execution_order_and_artifact_integrity_not_domain_truth",
            "durable_research_run": False,
        }
        return retain_verified(canonical_json(document), self._artifacts)
