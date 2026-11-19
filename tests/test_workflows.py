"""Ordered execution must reject bypasses before trusted adapters run."""

from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from harns.application.snapshots import ArtifactRef
from harns.application.workflows import StepReceipt, ToolOutcome, WorkflowController, WorkflowStep
from harns.storage.artifacts import LocalArtifacts


def controller(store: LocalArtifacts) -> WorkflowController:
    def first(payload: bytes, prior: tuple[StepReceipt, ...]) -> ToolOutcome:
        assert payload == b'{"a":1,"b":2}' and prior == ()
        return ToolOutcome(store.put(b"first calculation"), "pass", "calculated")

    def second(payload: bytes, prior: tuple[StepReceipt, ...]) -> ToolOutcome:
        assert prior[0].artifact is not None
        assert store.read(prior[0].artifact) == b"first calculation"
        return ToolOutcome(store.put(b"second calculation"), "pass", "calculated")

    return WorkflowController(
        (WorkflowStep("first", "1", b'{"b":2,"a":1}'), WorkflowStep("second", "1", b"{}")),
        {"first": first, "second": second},
        store,
    )


@pytest.mark.parametrize(
    "tool,parameters", [("second", b"{}"), ("shell", b"{}"), ("first", b'{"a":9,"b":2}')]
)
def test_bypass_rejected_without_advancing(tmp_path: Path, tool: str, parameters: bytes) -> None:
    run = controller(LocalArtifacts(tmp_path))
    with pytest.raises(ValueError):
        run.execute(tool, parameters)
    assert run.status == "READY" and run.receipts == ()
    run.execute("first", b'{"a":1,"b":2}')
    run.execute("second", b"{}")
    assert run.status == "COMPLETED"


def test_matching_retry_reuses_receipt_without_handler_side_effect(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    values = iter([b"one", b"two"])

    def handler(payload: bytes, prior: tuple[StepReceipt, ...]) -> ToolOutcome:
        return ToolOutcome(store.put(next(values)), "pass", "calculated")

    run = WorkflowController(
        (WorkflowStep("calculate", "1", b"{}"),), {"calculate": handler}, store
    )
    original = run.execute("calculate", b"{ }")
    assert run.execute("calculate", b"{}") == original
    assert next(values) == b"two"
    assert len(run.receipts) == 1
    with pytest.raises(ValueError):
        run.execute("calculate", b'{"changed":true}')
    with pytest.raises(FrozenInstanceError):
        original.reason = "forged"  # type: ignore[misc]


@pytest.mark.parametrize("gate,status", [("blocked", "BLOCKED"), ("inconclusive", "INCONCLUSIVE")])
def test_gate_stops_dependent_work(tmp_path: Path, gate: str, status: str) -> None:
    store = LocalArtifacts(tmp_path)

    def blocked(payload: bytes, prior: tuple[StepReceipt, ...]) -> ToolOutcome:
        return ToolOutcome(store.put(b"quality diagnostic"), gate, "quality_gate")

    def forbidden(payload: bytes, prior: tuple[StepReceipt, ...]) -> ToolOutcome:
        pytest.fail("dependent handler must not run")

    run = WorkflowController(
        (WorkflowStep("quality", "1", b"{}"), WorkflowStep("analysis", "1", b"{}")),
        {"quality": blocked, "analysis": forbidden},
        store,
    )
    receipt = run.execute("quality", b"{}")
    assert run.status == status and receipt.gate == gate
    with pytest.raises(ValueError):
        run.execute("analysis", b"{}")
    assert run.execute("quality", b"{}") == receipt


def test_failure_preserves_outputs_and_sanitizes_exception(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)

    def fail(payload: bytes, prior: tuple[StepReceipt, ...]) -> ToolOutcome:
        raise ValueError("private source /secret/path token=secret")

    run = WorkflowController(
        (WorkflowStep("calculate", "1", b"{}"), WorkflowStep("fail", "1", b"{}")),
        {"calculate": lambda p, r: ToolOutcome(store.put(b"valid"), "pass", "ok"), "fail": fail},
        store,
    )
    first = run.execute("calculate", b"{}")
    failed = run.execute("fail", b"{}")
    assert run.status == "FAILED" and run.receipts[0] == first
    assert failed.artifact is None and failed.error_category == "ValueError"
    transcript = store.read(run.publish())
    assert b"secret" not in transcript and b"private" not in transcript
    with pytest.raises(ValueError):
        run.execute("fail", b"{}")


def test_cancel_keeps_completed_artifact_and_prevents_further_work(tmp_path: Path) -> None:
    run = controller(LocalArtifacts(tmp_path))
    run.execute("first", b'{"a":1,"b":2}')
    run.cancel()
    run.cancel()
    assert run.status == "CANCELLED" and len(run.receipts) == 1
    with pytest.raises(ValueError):
        run.execute("second", b"{}")


@pytest.mark.parametrize(
    "parameters", [b"[]", b'{"a":1,"a":2}', b'{"a":NaN}', b'{"a":"' + b"x" * 65536 + b'"}']
)
def test_invalid_or_oversize_parameter_objects_rejected(parameters: bytes) -> None:
    with pytest.raises(ValueError):
        WorkflowStep("calculate", "1", parameters)


def test_registry_is_copied_and_steps_cannot_repeat(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    handlers = {"calculate": lambda p, r: ToolOutcome(store.put(b"one"), "pass", "ok")}
    step = WorkflowStep("calculate", "1", b"{}")
    run = WorkflowController((step,), handlers, store)
    handlers.clear()
    receipt = run.execute("calculate", b"{}")
    assert receipt.artifact is not None
    assert store.read(receipt.artifact) == b"one"
    with pytest.raises(ValueError):
        WorkflowController((step, step), {}, store)
    with pytest.raises(ValueError):
        WorkflowController((step,), {}, store)


@pytest.mark.parametrize("kind", ["oversize", "digest", "gate", "reason"])
def test_invalid_handler_outcome_fails_closed(tmp_path: Path, kind: str) -> None:
    store = LocalArtifacts(tmp_path)

    def handler(payload: bytes, prior: tuple[StepReceipt, ...]) -> ToolOutcome:
        ref = store.put(b"valid")
        if kind == "oversize":
            ref = ArtifactRef("a" * 64, "a" * 64, 262145)
        if kind == "digest":
            ref = ArtifactRef(ref.key, "a" * 64, ref.size)
        return ToolOutcome(
            ref,
            "approved" if kind == "gate" else "pass",
            "private secret" if kind == "reason" else "ok",
        )

    run = WorkflowController((WorkflowStep("check", "1", b"{}"),), {"check": handler}, store)
    result = run.execute("check", b"{}")
    assert run.status == "FAILED" and result.artifact is None
    assert b"private secret" not in store.read(run.publish())


def test_reentry_is_rejected_before_advancing(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)

    def recursive(payload: bytes, prior: tuple[StepReceipt, ...]) -> ToolOutcome:
        with pytest.raises(ValueError):
            run.execute("check", b"{}")
        with pytest.raises(ValueError):
            run.cancel()
        with pytest.raises(ValueError):
            run.publish()
        return ToolOutcome(store.put(b"checked"), "pass", "ok")

    run = WorkflowController((WorkflowStep("check", "1", b"{}"),), {"check": recursive}, store)
    run.execute("check", b"{}")
    assert run.status == "COMPLETED" and len(run.receipts) == 1


def test_transcript_is_repeatable_and_records_pending_steps(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    run = controller(store)
    with pytest.raises(ValueError):
        run.publish()
    run.execute("first", b'{"a":1,"b":2}')
    run.cancel()
    ref = run.publish()
    assert run.publish() == ref
    assert b'"unexecuted_tools":["second"]' in store.read(ref)
