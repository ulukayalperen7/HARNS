"""Durable registration and explicit reconciliation of fixed study workflows."""

from collections.abc import Callable
from dataclasses import asdict
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID, uuid4, uuid5

from harns.application.lifecycle import TERMINAL, HarnessRun, LifecycleService
from harns.application.operation_records import (
    FinancialReceiptLookup,
    OperationReceipt,
    OperationRepository,
    StudyOperation,
    canonical_origin,
    canonical_request,
)
from harns.application.research import CompletedRun, ResearchRepository
from harns.application.scenario_recipes import ScenarioLifecycleRepository
from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.application.study_analysis import StudyRecipe, start_study_analysis, study_configuration
from harns.application.technical_analysis import RECIPE as TECHNICAL_RECIPE
from harns.application.verification import (
    RetainedArtifacts,
    artifact_ref,
    read_json,
    require_fields,
    require_string,
    retain_verified,
)
from harns.application.weekday_analysis import RECIPE as WEEKDAY_RECIPE
from harns.domain.calendar import MarketCalendar
from harns.domain.reference import identifier


def _recipe(kind: str) -> StudyRecipe[Any]:
    if kind == "weekday":
        return WEEKDAY_RECIPE
    if kind == "technical":
        return TECHNICAL_RECIPE
    raise ValueError("unsupported durable study kind")


class StudyOperations:
    def __init__(
        self,
        operations: OperationRepository,
        artifacts: ArtifactStore,
        research: ResearchRepository,
        lifecycle: ScenarioLifecycleRepository,
        receipts: FinancialReceiptLookup,
        *,
        calendar: MarketCalendar,
    ) -> None:
        self.operations, self.artifacts = operations, artifacts
        self.research, self.lifecycle, self.receipts = research, lifecycle, receipts
        self.calendar = calendar

    def _read(self, ref: ArtifactRef, limit: int) -> bytes:
        bounded = artifact_ref(asdict(ref))
        if bounded.size > limit:
            raise ValueError("operation artifact size limit")
        payload = self.artifacts.read(bounded)
        if retain_verified(payload, RetainedArtifacts(self.artifacts)) != bounded:
            raise ValueError("operation artifact integrity mismatch")
        return payload

    def register(
        self, submission_id: UUID, kind: str, request: object, origin: object
    ) -> StudyOperation:
        identifier(submission_id)
        request_json, origin_json = canonical_request(kind, request), canonical_origin(origin)
        retained = self.operations.find_submission(submission_id)
        if retained is not None:
            if retained.binding != (submission_id, kind, request_json, origin_json):
                raise ValueError("operation submission conflict")
            return retained
        recipe = _recipe(kind)
        parsed = recipe.parse_request(read_json(request_json.encode()))
        snapshot = self.research.get_snapshot(parsed.snapshot_id)
        if snapshot.prices is None:
            raise ValueError("rejected sources cannot originate a study")
        if len(snapshot.details_json.encode()) > 65536:
            raise ValueError("source metadata size limit")
        details = read_json(snapshot.details_json.encode())
        if not isinstance(details, dict):
            raise ValueError("source metadata object required")
        start = date.fromisoformat(require_string(details["start"]))
        end = date.fromisoformat(require_string(details["end_exclusive"]))
        if not start <= parsed.config.start < parsed.config.split <= parsed.config.as_of < end:
            raise ValueError("study dates must remain within retained source bounds")
        inputs = recipe.prepare(parsed, self.artifacts, self.research, self.calendar)
        config = retain_verified(
            canonical_json(
                {
                    "namespace": recipe.namespace,
                    "study": read_json(
                        study_configuration(recipe, parsed, inputs.snapshot, self.calendar)
                    ),
                }
            ),
            self.artifacts,
        )
        return self.operations.register(
            StudyOperation(
                uuid4(),
                submission_id,
                uuid4(),
                kind,
                request_json,
                origin_json,
                config,
                datetime.now(UTC),
            )
        )

    def _pinned(
        self, operation: StudyOperation, *, current: bool = False
    ) -> tuple[dict[str, Any], str]:
        envelope = require_fields(
            read_json(self._read(operation.configuration, 65536)), {"namespace", "study"}
        )
        namespace = require_string(envelope["namespace"])
        if not namespace or len(namespace) > 128:
            raise ValueError("operation namespace required")
        config = require_fields(
            envelope["study"],
            {
                "workflow",
                "workflow_version",
                "request",
                "snapshot",
                "calendar",
            },
        )
        recipe = _recipe(operation.kind)
        if config["workflow"] != recipe.policy.name:
            raise ValueError("operation workflow differs from pinned kind")
        if canonical_json(config["request"]).decode() != operation.request_json:
            raise ValueError("operation configuration request differs")
        request = recipe.parse_request(read_json(operation.request_json.encode()))
        snapshot = self.research.get_snapshot(request.snapshot_id)
        if canonical_json(config["snapshot"]) != canonical_json(snapshot.to_dict()):
            raise ValueError("operation snapshot differs from pinned configuration")
        self._read(snapshot.capture, 16 * 1024 * 1024)
        if snapshot.prices is not None:
            self._read(snapshot.prices, 16 * 1024 * 1024)
        if current:
            expected = study_configuration(recipe, request, snapshot, self.calendar)
            if canonical_json(config) != expected or namespace != recipe.namespace:
                raise ValueError("operation configuration requires its pinned recipe and calendar")
        return config, namespace

    def cancel(self, operation_id: UUID) -> OperationReceipt:
        receipt = self.operations.get(operation_id)
        return self.operations.signal(
            operation_id, "cancel", max(datetime.now(UTC), receipt.operation.created_at)
        )

    def execute(
        self,
        operation_id: UUID,
        *,
        dispatch_guard: Callable[[Callable[[], OperationReceipt]], OperationReceipt] | None = None,
    ) -> HarnessRun:
        receipt = self.operations.get(operation_id)
        if receipt.signal is not None and receipt.signal.action == "cancel":
            raise ValueError("operation was cancelled before dispatch")
        operation = receipt.operation
        self._pinned(operation, current=True)

        def dispatch() -> OperationReceipt:
            return self.operations.signal(
                operation_id, "dispatch", max(datetime.now(UTC), operation.created_at)
            )

        if dispatch_guard is None:
            dispatch()
        else:
            dispatch_guard(dispatch)
        existing = self.lifecycle.find_creation(operation.attempt_id)
        if existing is not None and existing.state in TERMINAL:
            if self.inspect(operation_id)["status"] == "UNVERIFIED":
                raise ValueError("retained operation could not be verified")
            return self.lifecycle.get(existing.run_id)
        recipe = _recipe(operation.kind)
        request = recipe.parse_request(read_json(operation.request_json.encode()))
        return start_study_analysis(
            operation.attempt_id,
            request,
            self.artifacts,
            self.research,
            self.lifecycle,
            recipe=recipe,
            calendar=self.calendar,
        )

    def _verify_financial(
        self, operation: StudyOperation, run: HarnessRun, namespace: str, receipt: CompletedRun
    ) -> None:
        attempt = uuid5(run.run_id, namespace + ":financial")
        request = _recipe(operation.kind).parse_request(read_json(operation.request_json.encode()))
        if receipt.attempt_id != attempt or receipt.snapshot_ids != (request.snapshot_id,):
            raise ValueError("financial receipt differs from operation")
        report = read_json(self._read(receipt.report, 16 * 1024 * 1024))
        if not isinstance(report, dict):
            raise ValueError("financial receipt report required")
        if (
            report.get("parameters") != request.to_dict()["parameters"]
            or report.get("snapshot_ids") != [str(request.snapshot_id)]
            or report.get("mode")
            != ("descriptive_latest_vintage" if request.descriptive else "strict")
            or report.get("workflow")
            != {
                "weekday": "weekday_pattern_event_study",
                "technical": "technical_event_catalog_study",
            }[operation.kind]
        ):
            raise ValueError("financial receipt request differs from operation")

    def inspect(self, operation_id: UUID) -> dict[str, Any]:
        identifier(operation_id)
        receipt = self.operations.get(operation_id)
        operation = receipt.operation
        result: dict[str, Any] = {
            "operation": operation.to_dict(),
            "signal": None if receipt.signal is None else receipt.signal.to_dict(),
            "status": "PREPARED",
            "run": None,
            "financial_receipt": None,
            "error": None,
        }
        try:
            run = self.lifecycle.find_creation(operation.attempt_id)
            if run is not None:
                result["run"] = run.to_dict()
            config, namespace = self._pinned(operation)
            if run is not None:
                run, _ = LifecycleService(self.artifacts, self.lifecycle).inspect(run.run_id)
                result["run"] = run.to_dict()
                if (
                    run.creation_attempt != operation.attempt_id
                    or self._read(run.configuration, 65536) != canonical_json(config)
                    or run.policy.name != config["workflow"]
                    or run.policy.version != config["workflow_version"]
                    or receipt.signal is None
                    or receipt.signal.action != "dispatch"
                ):
                    raise ValueError("lifecycle differs from operation binding")
                financial = self.receipts.find_run_attempt(
                    uuid5(run.run_id, namespace + ":financial")
                )
                result["financial_receipt"] = None if financial is None else financial.to_dict()
                if financial is not None:
                    self._verify_financial(operation, run, namespace, financial)
                if run.state == "HUMAN_REVIEW_PENDING" and financial is None:
                    raise ValueError("completed operation lacks its financial receipt")
                result["status"] = (
                    "RETAINED"
                    if run.state in TERMINAL | {"HUMAN_REVIEW_PENDING"}
                    else "NEEDS_RECONCILIATION"
                )
            elif receipt.signal is not None:
                result["status"] = (
                    "CANCELLED_BEFORE_DISPATCH"
                    if receipt.signal.action == "cancel"
                    else "NEEDS_RECONCILIATION"
                )
        except Exception:
            result["status"] = "UNVERIFIED"
            result["error"] = {
                "code": "unverified_operation",
                "message": "The retained operation or evidence could not be verified. "
                "Its identity is preserved; no work was restarted.",
            }
        return result

    def list_page(self, offset: int, limit: int) -> dict[str, Any]:
        if (
            type(offset) is not int
            or not 0 <= offset <= 2147483647
            or type(limit) is not int
            or not 1 <= limit <= 50
        ):
            raise ValueError("bounded operation page required")
        rows = self.operations.list_page(offset, limit + 1)
        return {
            "operations": [self.inspect(row.operation.operation_id) for row in rows[:limit]],
            "next_offset": offset + limit if len(rows) > limit else None,
        }
