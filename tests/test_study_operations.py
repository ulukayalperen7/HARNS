"""Durable command recovery across publication and acknowledgement boundaries."""

import json
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, replace
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest

from harns.analytics.catchup import CatchUpConfig
from harns.application import disclosure_research, study_operations
from harns.application.catchup_requests import CatchUpRequest
from harns.application.disclosure_analysis import inspect_disclosure_reaction_analysis
from harns.application.fx_stock_requests import FxStockRequest
from harns.application.lifecycle import LifecycleCommand, LifecycleService
from harns.application.operation_records import OperationReceipt, OperationSignal, StudyOperation
from harns.application.research import CompletedRun
from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.application.study_analysis import start_study_analysis
from harns.application.study_operations import StudyOperations
from harns.application.technical_requests import TechnicalRequest
from harns.application.weekday_analysis import RECIPE as WEEKDAY_RECIPE
from harns.application.weekday_requests import WeekdayRequest
from harns.data.bist_calendar import bist_calendar
from harns.data.kap import DisclosureEvidence
from harns.storage.sqlite_lifecycle import SQLiteLifecycleStore
from harns.storage.sqlite_operations import SQLiteOperationStore
from harns.storage.sqlite_research import SQLiteResearchStore
from tests.test_disclosure_research import inputs as disclosure_inputs
from tests.test_fx_stock_research import inputs as fx_inputs
from tests.test_research import inputs as catchup_inputs
from tests.test_scenario_recipes import RecipeMemory
from tests.test_technical_requests import config as technical_config
from tests.test_weekday_research import inputs


class MemoryOperations:
    def __init__(self) -> None:
        self.records: dict[UUID, StudyOperation] = {}
        self.signals: dict[UUID, OperationSignal] = {}

    def register(self, candidate: StudyOperation) -> StudyOperation:
        old = self.find_submission(candidate.submission_id)
        if old:
            if old.binding != candidate.binding:
                raise ValueError("submission conflict")
            return old
        self.records[candidate.operation_id] = candidate
        return candidate

    def find_submission(self, submission_id: UUID) -> StudyOperation | None:
        return next((r for r in self.records.values() if r.submission_id == submission_id), None)

    def get(self, operation_id: UUID) -> OperationReceipt:
        return OperationReceipt(self.records[operation_id], self.signals.get(operation_id))

    def list_page(self, offset: int, limit: int) -> tuple[OperationReceipt, ...]:
        return tuple(self.get(k) for k in reversed(self.records))[offset : offset + limit]

    def signal(self, operation_id: UUID, action: str, at: datetime) -> OperationReceipt:
        old = self.signals.get(operation_id)
        if old and old.action != action:
            raise ValueError("operation signal conflict")
        self.signals.setdefault(operation_id, OperationSignal(operation_id, action, at))
        return self.get(operation_id)


class Receipts:
    def __init__(self, research: Any) -> None:
        self.research = research

    def find_run_attempt(self, attempt_id: UUID) -> CompletedRun | None:
        return next((r for r in self.research.runs.values() if r.attempt_id == attempt_id), None)


def setup(
    tmp_path: Path,
    kind: str = "weekday",
) -> tuple[StudyOperations, MemoryOperations, Any, Any, RecipeMemory, dict[str, Any]]:
    if kind == "catch-up":
        artifacts, research, ids = catchup_inputs(tmp_path)
        request = CatchUpRequest(
            ids,
            CatchUpConfig(date(2026, 11, 1), date(2026, 11, 3), reference="selected_group"),
            descriptive=True,
        ).to_dict()
    elif kind == "disclosure-reaction":
        artifacts, research, ids, refs, config, assumptions = disclosure_inputs(tmp_path)
        request = {
            "snapshot_ids": list(map(str, ids)),
            "disclosure_refs": [asdict(ref) for ref in refs],
            "issuer_evidence": [],
            "parameters": {
                "as_of": config.as_of.isoformat(),
                "assumptions": assumptions.to_dict(),
                "compare_issuer_periods": False,
            },
            "descriptive": True,
        }
    elif kind == "fx-stock":
        artifacts, research, snapshot, macro, config = fx_inputs(tmp_path)
        request = FxStockRequest(snapshot.snapshot_id, macro, None, None, config, True).to_dict()
    else:
        artifacts, research, snapshot, config = inputs(tmp_path)
        request = (
            WeekdayRequest(snapshot.snapshot_id, config, True)
            if kind == "weekday"
            else TechnicalRequest(snapshot.snapshot_id, technical_config(), True)
        ).to_dict()
    operations = MemoryOperations()
    lifecycle = RecipeMemory()
    service = StudyOperations(
        operations, artifacts, research, lifecycle, Receipts(research), calendar=bist_calendar()
    )
    return service, operations, artifacts, research, lifecycle, request


@pytest.mark.parametrize("kind", ["weekday", "catch-up", "disclosure-reaction", "fx-stock"])
def test_registration_retry_lost_ack_and_cancel_before_dispatch_publish_no_study(
    tmp_path: Path, kind: str
) -> None:
    service, operations, _, research, lifecycle, request = setup(tmp_path, kind)
    submission = uuid4()
    origin = {"conversation_id": str(uuid4()), "turn_id": str(uuid4()), "handoff_id": str(uuid4())}
    record = service.register(submission, kind, request, origin)
    assert record.attempt_id != submission and record.operation_id != submission
    assert service.register(submission, kind, request, origin) == record
    assert service.inspect(record.operation_id)["status"] == "PREPARED"
    assert not research.runs and not lifecycle.runs
    with pytest.raises(ValueError, match="conflict"):
        service.register(submission, kind, request, {**origin, "turn_id": str(uuid4())})
    strict = {**request, "descriptive": False}
    if kind == "disclosure-reaction":
        strict["parameters"] = {**request["parameters"], "assumptions": None}
    if kind == "fx-stock":
        strict["parameters"] = {
            **request["parameters"],
            "assumed_full_close_time": None,
            "assumed_half_close_time": None,
        }
    with pytest.raises(ValueError, match="conflict"):
        service.register(submission, kind, strict, origin)
    service.cancel(record.operation_id)
    assert operations.get(record.operation_id).signal is not None
    assert service.inspect(record.operation_id)["status"] == "CANCELLED_BEFORE_DISPATCH"
    with pytest.raises(ValueError):
        service.execute(record.operation_id)
    assert not research.runs and not lifecycle.runs


def test_dispatch_crash_and_completion_before_response_reuse_server_attempt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service, _, _, research, lifecycle, request = setup(tmp_path)
    record = service.register(uuid4(), "weekday", request, None)
    start = start_study_analysis

    def crash(*args: Any, **kwargs: Any) -> Any:
        raise OSError("process lost before handler")

    monkeypatch.setattr(study_operations, "start_study_analysis", crash)
    with pytest.raises(OSError):
        service.execute(record.operation_id)
    pending = service.inspect(record.operation_id)
    assert pending["status"] == "NEEDS_RECONCILIATION" and pending["run"] is None
    assert not research.runs and not lifecycle.runs
    monkeypatch.setattr(study_operations, "start_study_analysis", start)
    run = service.execute(record.operation_id)
    assert run.creation_attempt == record.attempt_id
    before = lifecycle.history(run.run_id)
    assert service.execute(record.operation_id) == run
    assert lifecycle.history(run.run_id) == before and len(research.runs) == 1
    assert service.inspect(record.operation_id)["status"] == "RETAINED"
    with pytest.raises(ValueError):
        service.cancel(record.operation_id)


@pytest.mark.parametrize("terminal", [False, True])
@pytest.mark.parametrize(
    "kind", ["weekday", "technical", "catch-up", "disclosure-reaction", "fx-stock"]
)
def test_financial_publication_without_ack_is_visible_even_after_terminal_cancellation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, terminal: bool, kind: str
) -> None:
    service, _, artifacts, research, lifecycle, request = setup(tmp_path, kind)
    record = service.register(uuid4(), kind, request, None)
    append = lifecycle.append

    def lose_ack(event: Any) -> Any:
        if event.command.target == "ANALYSIS_EXECUTED":
            raise OSError("ack lost after financial commit")
        return append(event)

    monkeypatch.setattr(lifecycle, "append", lose_ack)
    with pytest.raises(OSError):
        service.execute(record.operation_id)
    assert len(research.runs) == 1
    committed = next(iter(research.runs.values()))
    run = lifecycle.find_creation(record.attempt_id)
    assert run is not None
    monkeypatch.setattr(lifecycle, "append", append)
    if terminal:
        LifecycleService(artifacts, lifecycle).advance(
            run.run_id,
            LifecycleCommand(
                uuid4(),
                run.revision,
                "CANCELLED",
                "human",
                "independent-stop",
                datetime.now(UTC),
                None,
            ),
        )
    status = service.inspect(record.operation_id)
    assert status["financial_receipt"] == committed.to_dict()
    assert status["status"] == ("RETAINED" if terminal else "NEEDS_RECONCILIATION")
    resumed = service.execute(record.operation_id)
    assert resumed.state == ("CANCELLED" if terminal else "HUMAN_REVIEW_PENDING")
    assert tuple(research.runs.values()) == (committed,)


@pytest.mark.parametrize("kind", ["weekday", "catch-up"])
def test_calendar_mismatch_blocks_dispatch_and_corrupt_configuration_stays_explicit(
    tmp_path: Path, kind: str
) -> None:
    service, operations, artifacts, research, lifecycle, request = setup(tmp_path, kind)
    record = service.register(uuid4(), kind, request, None)
    other = StudyOperations(
        operations,
        artifacts,
        research,
        lifecycle,
        Receipts(research),
        calendar=replace(bist_calendar(), calendar_id="changed-calendar"),
    )
    with pytest.raises(ValueError, match="configuration"):
        other.execute(record.operation_id)
    assert operations.get(record.operation_id).signal is None
    (tmp_path / record.configuration.key).unlink()
    status = service.inspect(record.operation_id)
    assert status["status"] == "UNVERIFIED" and status["operation"]["operation_id"] == str(
        record.operation_id
    )


def test_old_calendar_operation_resumes_with_its_registered_edition(tmp_path: Path) -> None:
    service, operations, artifacts, research, lifecycle, request = setup(tmp_path)
    previous = bist_calendar().predecessor
    assert previous is not None
    archived = StudyOperations(
        operations, artifacts, research, lifecycle, Receipts(research), calendar=previous
    )
    admission = archived.register(uuid4(), "weekday", request, None)
    run = service.execute(admission.operation_id)
    assert run.state == "HUMAN_REVIEW_PENDING"
    configuration = json.loads(artifacts.read(run.configuration))
    assert configuration["calendar"]["digest"] == previous.digest
    assert service.inspect(admission.operation_id)["status"] == "RETAINED"


def test_paged_discovery_does_not_execute_and_rejects_invalid_limits(tmp_path: Path) -> None:
    service, _, _, research, lifecycle, request = setup(tmp_path)
    for _ in range(3):
        service.register(uuid4(), "weekday", request, None)
    page = service.list_page(0, 2)
    assert len(page["operations"]) == 2 and page["next_offset"] == 2
    assert len(service.list_page(2, 2)["operations"]) == 1
    assert not research.runs and not lifecycle.runs
    for offset, limit in ((-1, 2), (False, 2), (0, 0), (0, 51)):
        with pytest.raises(ValueError):
            service.list_page(offset, limit)


@pytest.mark.parametrize("kind", ["weekday", "technical"])
def test_actual_sqlite_reopen_preserves_registration_and_completion(
    tmp_path: Path, kind: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    artifacts, _, snapshot, config = inputs(tmp_path / "artifacts")
    path = tmp_path / "harns.sqlite"
    research = SQLiteResearchStore(path)
    research.migrate()
    research.publish(snapshot)

    def reopen() -> StudyOperations:
        repository = SQLiteResearchStore(path)
        return StudyOperations(
            SQLiteOperationStore(path),
            artifacts,
            repository,
            SQLiteLifecycleStore(path),
            repository,
            calendar=bist_calendar(),
        )

    request = (
        WeekdayRequest(snapshot.snapshot_id, config, True)
        if kind == "weekday"
        else TechnicalRequest(snapshot.snapshot_id, technical_config(), True)
    ).to_dict()
    original = reopen().register(uuid4(), kind, request, None)
    reopened = reopen()
    prepared = reopened.list_page(0, 50)["operations"]
    assert prepared[0]["status"] == "PREPARED"
    assert prepared[0]["operation"] == original.to_dict()
    assert reopened.lifecycle.find_creation(original.attempt_id) is None
    result = reopened.execute(original.operation_id)
    before = reopened.lifecycle.history(result.run_id)
    final = reopen()
    assert final.execute(original.operation_id) == result
    assert final.lifecycle.history(result.run_id) == before
    retained = final.inspect(original.operation_id)
    assert retained["status"] == "RETAINED"
    assert retained["run"]["run_id"] == str(result.run_id)
    assert retained["financial_receipt"] is not None
    # Listing may read the pinned envelope, but never the source data or financial report.
    financial_ref = retained["financial_receipt"]["report"]
    (tmp_path / "artifacts" / financial_ref["key"]).unlink()
    with monkeypatch.context() as patch:

        def read_envelope(ref: ArtifactRef) -> bytes:
            assert ref == original.configuration
            return read(ref)

        read: Callable[[ArtifactRef], bytes] = artifacts.read
        patch.setattr(artifacts, "read", read_envelope)
        listed = final.list_page(0, 50)["operations"]
    assert listed == [{**retained, "metadata_only": True}]
    assert final.inspect(original.operation_id)["status"] == "UNVERIFIED"


def test_concurrent_durable_dispatch_publishes_one_result(tmp_path: Path) -> None:
    artifacts, _, snapshot, config = inputs(tmp_path / "artifacts")
    path = tmp_path / "harns.sqlite"
    research = SQLiteResearchStore(path)
    research.migrate()
    research.publish(snapshot)
    operations = SQLiteOperationStore(path)
    lifecycle = SQLiteLifecycleStore(path)
    service = StudyOperations(
        operations, artifacts, research, lifecycle, research, calendar=bist_calendar()
    )
    registered = service.register(
        uuid4(), "weekday", WeekdayRequest(snapshot.snapshot_id, config, True).to_dict(), None
    )
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: service.execute(registered.operation_id), range(4)))
    assert all(result == results[0] for result in results)
    assert len(lifecycle.history(results[0].run_id)[1]) == 11
    assert service.inspect(registered.operation_id)["financial_receipt"] is not None


@pytest.mark.parametrize("split", [None, "2026-11-02"])
def test_actual_sqlite_catchup_reopens_and_preserves_ordered_input_binding(
    tmp_path: Path, split: str | None
) -> None:
    _, _, artifacts, fixtures, _, request = setup(tmp_path / "artifacts", "catch-up")
    request["parameters"]["split"] = split
    path = tmp_path / "harns.sqlite"
    research = SQLiteResearchStore(path)
    research.migrate()
    for identity in request["snapshot_ids"]:
        research.publish(fixtures.get_snapshot(UUID(identity)))

    def reopen() -> StudyOperations:
        repository = SQLiteResearchStore(path)
        return StudyOperations(
            SQLiteOperationStore(path),
            artifacts,
            repository,
            SQLiteLifecycleStore(path),
            repository,
            calendar=bist_calendar(),
        )

    submission = uuid4()
    operation = reopen().register(submission, "catch-up", request, None)
    service = reopen()
    assert service.register(submission, "catch-up", request, None) == operation
    assert service.inspect(operation.operation_id)["status"] == "PREPARED"
    with pytest.raises(ValueError, match="conflict"):
        service.register(
            submission, "catch-up", {**request, "snapshot_ids": request["snapshot_ids"][::-1]}, None
        )
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(lambda _: service.execute(operation.operation_id), range(3)))
    run = results[0]
    assert all(result == run for result in results)
    assert run.state == "HUMAN_REVIEW_PENDING"
    assert run.creation_attempt == operation.attempt_id
    before = service.lifecycle.history(run.run_id)
    retained = reopen()
    assert retained.execute(operation.operation_id) == run
    assert retained.lifecycle.history(run.run_id) == before
    status = retained.inspect(operation.operation_id)
    assert status["status"] == "RETAINED"
    assert status["financial_receipt"]["snapshot_ids"] == request["snapshot_ids"]


def test_catchup_wrong_financial_sources_keep_known_identity(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service, _, _, research, _, request = setup(tmp_path, "catch-up")
    operation = service.register(uuid4(), "catch-up", request, None)
    run = service.execute(operation.operation_id)
    financial = next(iter(research.runs.values()))
    wrong = replace(financial, snapshot_ids=financial.snapshot_ids[::-1])
    monkeypatch.setattr(service.receipts, "find_run_attempt", lambda _: wrong)
    result = service.inspect(operation.operation_id)
    assert result["status"] == "UNVERIFIED"
    assert result["run"]["run_id"] == str(run.run_id)
    assert result["financial_receipt"] == wrong.to_dict()


def test_actual_sqlite_disclosure_reopens_and_binds_the_filing_refs(tmp_path: Path) -> None:
    _, _, artifacts, fixtures, _, request = setup(tmp_path / "artifacts", "disclosure-reaction")
    path = tmp_path / "harns.sqlite"
    research = SQLiteResearchStore(path)
    research.migrate()
    for identity in request["snapshot_ids"]:
        research.publish(fixtures.get_snapshot(UUID(identity)))

    def reopen() -> StudyOperations:
        repository = SQLiteResearchStore(path)
        return StudyOperations(
            SQLiteOperationStore(path),
            artifacts,
            repository,
            SQLiteLifecycleStore(path),
            repository,
            calendar=bist_calendar(),
        )

    submission = uuid4()
    operation = reopen().register(submission, "disclosure-reaction", request, None)
    service = reopen()
    assert service.register(submission, "disclosure-reaction", request, None) == operation
    prepared = service.inspect(operation.operation_id)
    assert prepared["status"] == "PREPARED"
    assert prepared["run"] is None and prepared["financial_receipt"] is None
    with pytest.raises(ValueError, match="conflict"):
        changed = {**request, "disclosure_refs": [{"key": "a" * 64, "digest": "a" * 64, "size": 1}]}
        service.register(submission, "disclosure-reaction", changed, None)
    run = service.execute(operation.operation_id)
    assert run.state == "HUMAN_REVIEW_PENDING"
    assert run.creation_attempt == operation.attempt_id
    before = service.lifecycle.history(run.run_id)
    retained = reopen()
    assert retained.execute(operation.operation_id) == run
    assert retained.lifecycle.history(run.run_id) == before
    status = retained.inspect(operation.operation_id)
    assert status["status"] == "RETAINED"
    assert status["financial_receipt"]["snapshot_ids"] == request["snapshot_ids"]


def test_disclosure_receipt_with_different_filing_ref_is_unverified(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service, _, artifacts, research, _, request = setup(tmp_path, "disclosure-reaction")
    operation = service.register(uuid4(), "disclosure-reaction", request, None)
    run = service.execute(operation.operation_id)
    financial = next(iter(research.runs.values()))
    report = json.loads(artifacts.read(financial.report))
    report["disclosures"][0]["evidence"] = {"key": "a" * 64, "digest": "a" * 64, "size": 1}
    wrong = replace(financial, report=artifacts.put(canonical_json(report)))
    monkeypatch.setattr(service.receipts, "find_run_attempt", lambda _: wrong)
    result = service.inspect(operation.operation_id)
    assert result["status"] == "UNVERIFIED"
    assert result["run"]["run_id"] == str(run.run_id)
    assert result["financial_receipt"] == wrong.to_dict()


def test_disclosure_dispatch_and_replay_each_prepare_filings_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service, _, artifacts, research, lifecycle, request = setup(tmp_path, "disclosure-reaction")
    operation = service.register(uuid4(), "disclosure-reaction", request, None)
    reads: list[str] = []
    read = disclosure_research.read_disclosure_evidence

    def count(ref: ArtifactRef, store: ArtifactStore) -> tuple[DisclosureEvidence, ArtifactRef]:
        reads.append(ref.digest)
        return read(ref, store)

    monkeypatch.setattr(disclosure_research, "read_disclosure_evidence", count)
    expected = [ref["digest"] for ref in request["disclosure_refs"]]
    run = service.execute(operation.operation_id)
    assert reads == expected
    reads.clear()
    assert service.execute(operation.operation_id) == run
    assert reads == expected
    reads.clear()
    view = inspect_disclosure_reaction_analysis(
        run.run_id, artifacts, research, lifecycle, calendar=bist_calendar()
    )
    assert reads == expected
    assert view["verification_scope"] == "reproduced_disclosure_reaction_and_lifecycle"


@pytest.mark.parametrize("kind", ["weekday", "technical"])
@pytest.mark.parametrize("changed", ["rejected", "start", "as_of"])
def test_registration_enforces_source_admission_before_saving_an_operation(
    tmp_path: Path, kind: str, changed: str
) -> None:
    service, operations, _, research, lifecycle, request = setup(tmp_path, kind)
    if changed == "rejected":
        snapshot = research.get_snapshot(UUID(request["snapshot_id"]))
        research.records[snapshot.snapshot_id] = replace(snapshot, prices=None, row_count=0)
    else:
        request["parameters"][changed] = "2026-01-01" if changed == "start" else "2026-01-24"
    with pytest.raises(ValueError):
        service.register(uuid4(), kind, request, None)
    assert not operations.records and not lifecycle.runs and not research.runs


def test_recipe_upgrade_cannot_dispatch_a_prepared_operation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service, operations, _, _, _, request = setup(tmp_path)
    operation = service.register(uuid4(), "weekday", request, None)
    recipe = WEEKDAY_RECIPE
    monkeypatch.setattr(
        study_operations,
        "WEEKDAY_RECIPE",
        replace(recipe, policy=replace(recipe.policy, version="2")),
    )
    with pytest.raises(ValueError, match="configuration"):
        service.execute(operation.operation_id)
    assert operations.get(operation.operation_id).signal is None


def test_unverified_receipt_preserves_known_run_and_financial_identity(tmp_path: Path) -> None:
    service, _, _, research, _, request = setup(tmp_path)
    operation = service.register(uuid4(), "weekday", request, None)
    run = service.execute(operation.operation_id)
    financial = next(iter(research.runs.values()))
    (tmp_path / financial.report.key).unlink()
    status = service.inspect(operation.operation_id)
    assert status["status"] == "UNVERIFIED"
    assert status["run"]["run_id"] == str(run.run_id)
    assert status["financial_receipt"] == financial.to_dict()
    assert "no work was restarted" in status["error"]["message"]
