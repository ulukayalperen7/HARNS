"""Durable registration and explicit reconciliation of fixed study workflows."""

from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID, uuid4, uuid5

from harns.application import catchup_analysis, disclosure_analysis, fx_stock_analysis
from harns.application.catchup_requests import CatchUpRequest, prepare_catchup
from harns.application.disclosure_requests import (
    DisclosureReactionInput,
    DisclosureReactionRequest,
    prepare_disclosure_reaction,
)
from harns.application.fx_stock_requests import (
    FxStockAnalysisInput,
    FxStockRequest,
    prepare_fx_stock_analysis,
)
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


@dataclass(frozen=True)
class _PinnedStudy:
    configuration: dict[str, Any]
    namespace: str
    calendar: MarketCalendar
    disclosure: tuple[DisclosureReactionRequest, DisclosureReactionInput, MarketCalendar] | None = (
        None
    )
    fx_stock: tuple[FxStockRequest, FxStockAnalysisInput, MarketCalendar] | None = None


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
        self._verify_followup(kind, request_json, origin_json)
        namespace, study = self._configuration(kind, read_json(request_json.encode()))
        config = retain_verified(
            canonical_json({"namespace": namespace, "study": read_json(study)}),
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

    def register_followup(
        self, submission_id: UUID, parent_run_id: UUID, parent_review_id: UUID, request: object
    ) -> StudyOperation:
        """Originate an explicit changed FX request from the parent's closing review."""
        parent, events = LifecycleService(self.artifacts, self.lifecycle).inspect(parent_run_id)
        if parent.state != "CLOSED" or not events or events[-1].command.artifact is None:
            raise ValueError("follow-up requires an authenticated closed parent")
        return self.register(
            submission_id,
            "fx-stock",
            request,
            {
                "follow_up": {
                    "parent_run_id": str(parent_run_id),
                    "parent_review_id": str(parent_review_id),
                    "closure": asdict(events[-1].command.artifact),
                }
            },
        )

    def verify_execution_binding(
        self,
        submission_id: UUID,
        kind: str,
        request: object,
        operation_id: UUID,
        run_id: UUID,
        creation_attempt: UUID,
    ) -> None:
        """Bind a durable MCP response to the registered submission and dispatched run."""
        operation = self.operations.find_submission(submission_id)
        if (
            operation is None
            or operation.binding != (submission_id, kind, canonical_request(kind, request), None)
            or operation.operation_id != operation_id
            or operation.attempt_id != creation_attempt
        ):
            raise ValueError("operation execution binding mismatch")
        receipt = self.operations.get(operation_id)
        run = self.lifecycle.find_creation(creation_attempt)
        if (
            receipt.operation != operation
            or receipt.signal is None
            or receipt.signal.action != "dispatch"
            or run is None
            or run.run_id != run_id
            or run.creation_attempt != creation_attempt
        ):
            raise ValueError("operation execution binding mismatch")

    def _verify_followup(self, kind: str, request_json: str, origin_json: str | None) -> None:
        origin = None if origin_json is None else read_json(origin_json.encode())
        if not isinstance(origin, dict) or "follow_up" not in origin:
            return
        if kind != "fx-stock":
            raise ValueError("linked follow-up supports only the registered FX-stock policy")
        link = origin["follow_up"]
        parent, events = LifecycleService(self.artifacts, self.lifecycle).inspect(
            UUID(link["parent_run_id"])
        )
        if parent.state != "CLOSED" or not events:
            raise ValueError("follow-up requires an authenticated closed parent")
        closing = events[-1].command
        closure = artifact_ref(link["closure"])
        if closing.artifact != closure or str(closing.attempt_id) != link["parent_review_id"]:
            raise ValueError("follow-up parent closing review differs")
        receipt = require_fields(
            read_json(self._read(closure, 65536)), {"schema_version", "closing_review"}
        )
        review = receipt["closing_review"]
        if not isinstance(review, dict) or review["disposition"] != "REQUEST_MORE_ANALYSIS":
            raise ValueError("follow-up requires REQUEST_MORE_ANALYSIS at closure")
        config = read_json(self._read(parent.configuration, 65536))
        parent_request, _, _ = fx_stock_analysis.read_fx_stock_configuration(
            config, self.artifacts, self.research
        )
        if canonical_request("fx-stock", parent_request.to_dict()) == request_json:
            raise ValueError("follow-up requires explicitly changed financial inputs")

    def _configuration(self, kind: str, request: object) -> tuple[str, bytes]:
        if kind == "catch-up":
            parsed_catchup = CatchUpRequest.from_dict(request)
            inputs_catchup = prepare_catchup(
                parsed_catchup, self.artifacts, self.research, calendar=self.calendar
            )
            return catchup_analysis.NAMESPACE, catchup_analysis.catchup_configuration(
                parsed_catchup, inputs_catchup, self.calendar
            )
        if kind == "disclosure-reaction":
            disclosure = DisclosureReactionRequest.from_dict(request)
            inputs_disclosure = prepare_disclosure_reaction(
                disclosure, self.artifacts, self.research, calendar=self.calendar
            )
            return (
                disclosure_analysis.NAMESPACE,
                disclosure_analysis.disclosure_reaction_configuration(
                    disclosure, inputs_disclosure, self.calendar
                ),
            )
        if kind == "fx-stock":
            fx_request = FxStockRequest.from_dict(request)
            fx_inputs = prepare_fx_stock_analysis(
                fx_request, self.artifacts, self.research, calendar=self.calendar
            )
            return fx_stock_analysis.NAMESPACE, fx_stock_analysis.fx_stock_configuration(
                fx_request, fx_inputs, self.calendar
            )
        recipe = _recipe(kind)
        parsed = recipe.parse_request(request)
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
        return recipe.namespace, study_configuration(recipe, parsed, inputs.snapshot, self.calendar)

    def _pinned(self, operation: StudyOperation, *, current: bool = False) -> _PinnedStudy:
        self._verify_followup(operation.kind, operation.request_json, operation.origin_json)
        envelope = require_fields(
            read_json(self._read(operation.configuration, 65536)), {"namespace", "study"}
        )
        namespace = require_string(envelope["namespace"])
        if not namespace or len(namespace) > 128:
            raise ValueError("operation namespace required")
        multiple_sources = operation.kind in {"catch-up", "disclosure-reaction"}
        config = require_fields(
            envelope["study"],
            {
                "workflow",
                "workflow_version",
                "request",
                "snapshots" if multiple_sources else "snapshot",
                "calendar",
            },
        )
        if canonical_json(config["request"]).decode() != operation.request_json:
            raise ValueError("operation configuration request differs")
        prepared_disclosure = None
        prepared_fx = None
        if operation.kind == "catch-up":
            if namespace != catchup_analysis.NAMESPACE:
                raise ValueError("operation namespace differs from the pinned catch-up recipe")
            _, _, pinned_calendar = catchup_analysis.read_catchup_configuration(
                config, self.artifacts, self.research
            )
        elif operation.kind == "disclosure-reaction":
            if namespace != disclosure_analysis.NAMESPACE:
                raise ValueError("operation namespace differs from the pinned disclosure recipe")
            prepared_disclosure = disclosure_analysis.read_disclosure_reaction_configuration(
                config, self.artifacts, self.research
            )
            pinned_calendar = prepared_disclosure[2]
        elif operation.kind == "fx-stock":
            if namespace != fx_stock_analysis.NAMESPACE:
                raise ValueError("operation namespace differs from the pinned FX recipe")
            prepared_fx = fx_stock_analysis.read_fx_stock_configuration(
                config, self.artifacts, self.research
            )
            pinned_calendar = prepared_fx[2]
        else:
            recipe = _recipe(operation.kind)
            if config["workflow"] != recipe.policy.name:
                raise ValueError("operation workflow differs from pinned kind")
            request = recipe.parse_request(config["request"])
            snapshot = self.research.get_snapshot(request.snapshot_id)
            if canonical_json(config["snapshot"]) != canonical_json(snapshot.to_dict()):
                raise ValueError("operation snapshot differs from pinned configuration")
            self._read(snapshot.capture, 16 * 1024 * 1024)
            if snapshot.prices is not None:
                self._read(snapshot.prices, 16 * 1024 * 1024)
            selected = self.calendar
            if current:
                selected = selected.recorded_version(config["calendar"])
                expected = study_configuration(recipe, request, snapshot, selected)
                if canonical_json(config) != expected or namespace != recipe.namespace:
                    raise ValueError(
                        "operation configuration requires its pinned recipe and calendar"
                    )
            return _PinnedStudy(config, namespace, selected)
        if current:
            self.calendar.recorded_version(
                {
                    "calendar_id": pinned_calendar.calendar_id,
                    "digest": pinned_calendar.digest,
                }
            )
        return _PinnedStudy(config, namespace, pinned_calendar, prepared_disclosure, prepared_fx)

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
        pinned = self._pinned(operation, current=True)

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
        if pinned.disclosure is not None:
            disclosure, inputs, calendar = pinned.disclosure
            return disclosure_analysis.start_prepared_disclosure_reaction_analysis(
                operation.attempt_id,
                disclosure,
                inputs,
                self.artifacts,
                self.research,
                self.lifecycle,
                calendar=calendar,
            )
        if pinned.fx_stock is not None:
            fx_request, fx_inputs, calendar = pinned.fx_stock
            return fx_stock_analysis.start_prepared_fx_stock_analysis(
                operation.attempt_id,
                fx_request,
                fx_inputs,
                self.artifacts,
                self.research,
                self.lifecycle,
                calendar=calendar,
            )
        request = read_json(operation.request_json.encode())
        if operation.kind == "catch-up":
            return catchup_analysis.start_catchup_analysis(
                operation.attempt_id,
                CatchUpRequest.from_dict(request),
                self.artifacts,
                self.research,
                self.lifecycle,
                calendar=pinned.calendar,
            )
        recipe = _recipe(operation.kind)
        return start_study_analysis(
            operation.attempt_id,
            recipe.parse_request(request),
            self.artifacts,
            self.research,
            self.lifecycle,
            recipe=recipe,
            calendar=pinned.calendar,
        )

    def _verify_financial(
        self,
        operation: StudyOperation,
        run: HarnessRun,
        pinned: _PinnedStudy,
        receipt: CompletedRun,
    ) -> None:
        attempt = uuid5(run.run_id, pinned.namespace + ":financial")
        if receipt.attempt_id != attempt:
            raise ValueError("financial receipt differs from operation")
        payload = self._read(receipt.report, 16 * 1024 * 1024)
        report = read_json(payload)
        if not isinstance(report, dict) or report.get("snapshot_ids") != list(
            map(str, receipt.snapshot_ids)
        ):
            raise ValueError("financial receipt report differs from operation")
        if pinned.disclosure is not None:
            disclosure_analysis.validate_disclosure_reaction_report(*pinned.disclosure, report)
            return
        if pinned.fx_stock is not None:
            if payload != canonical_json(report):
                raise ValueError("FX financial receipt JSON differs from its canonical bytes")
            fx_stock_analysis.validate_fx_stock_report(*pinned.fx_stock, report)
            return
        config = pinned.configuration
        if operation.kind == "catch-up":
            catchup = CatchUpRequest.from_dict(config["request"])
            snapshot_ids = catchup.snapshot_ids
            descriptive = catchup.descriptive
            parameters = catchup.report_parameters()
            workflow = "sector_catchup_price_event_study"
        else:
            request = _recipe(operation.kind).parse_request(config["request"])
            snapshot_ids = (request.snapshot_id,)
            descriptive = request.descriptive
            parameters = request.to_dict()["parameters"]
            workflow = {
                "weekday": "weekday_pattern_event_study",
                "technical": "technical_event_catalog_study",
            }[operation.kind]
        if (
            report.get("parameters") != parameters
            or receipt.snapshot_ids != snapshot_ids
            or report.get("mode") != ("descriptive_latest_vintage" if descriptive else "strict")
            or report.get("workflow") != workflow
            or operation.kind == "catch-up"
            and report.get("calendar") != config["calendar"]
        ):
            raise ValueError("financial receipt request differs from operation")

    def inspect(self, operation_id: UUID) -> dict[str, Any]:
        identifier(operation_id)
        return self._view(self.operations.get(operation_id), verify=True)

    def _view(self, receipt: OperationReceipt, *, verify: bool) -> dict[str, Any]:
        operation = receipt.operation
        result: dict[str, Any] = {
            "operation": operation.to_dict(),
            "signal": None if receipt.signal is None else receipt.signal.to_dict(),
            "status": "PREPARED",
            "run": None,
            "financial_receipt": None,
            "error": None,
        }
        if not verify:
            result["metadata_only"] = True
        try:
            run = self.lifecycle.find_creation(operation.attempt_id)
            if run is not None:
                result["run"] = run.to_dict()
            pinned = self._pinned(operation) if verify else None
            if run is not None:
                if pinned is not None:
                    run, _ = LifecycleService(self.artifacts, self.lifecycle).inspect(run.run_id)
                    result["run"] = run.to_dict()
                    config = pinned.configuration
                    if (
                        self._read(run.configuration, 65536) != canonical_json(config)
                        or run.policy.name != config["workflow"]
                        or run.policy.version != config["workflow_version"]
                    ):
                        raise ValueError("lifecycle configuration differs from operation binding")
                    namespace = pinned.namespace
                else:
                    # The small registration envelope pins the financial attempt namespace.
                    envelope = require_fields(
                        read_json(self._read(operation.configuration, 65536)),
                        {"namespace", "study"},
                    )
                    namespace = require_string(envelope["namespace"])
                if (
                    run.creation_attempt != operation.attempt_id
                    or receipt.signal is None
                    or receipt.signal.action != "dispatch"
                ):
                    raise ValueError("lifecycle differs from operation binding")
                financial = self.receipts.find_run_attempt(
                    uuid5(run.run_id, namespace + ":financial")
                )
                result["financial_receipt"] = None if financial is None else financial.to_dict()
                if financial is not None and pinned is not None:
                    self._verify_financial(operation, run, pinned, financial)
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
            "operations": [self._view(row, verify=False) for row in rows[:limit]],
            "next_offset": offset + limit if len(rows) > limit else None,
        }
