"""Durable operation identity and canonical binding boundaries."""

from dataclasses import replace
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest

from harns.application.operation_records import OperationSignal, StudyOperation
from harns.application.snapshots import ArtifactRef, canonical_json


def operation() -> StudyOperation:
    return StudyOperation(
        uuid4(),
        uuid4(),
        uuid4(),
        "weekday",
        canonical_json(
            {
                "snapshot_id": str(uuid4()),
                "parameters": {
                    "start": "2026-01-05",
                    "split": "2026-01-12",
                    "as_of": "2026-01-23",
                    "per_side_cost_bps": "0",
                },
                "descriptive": True,
            }
        ).decode(),
        canonical_json(
            {"conversation_id": str(uuid4()), "turn_id": str(uuid4()), "handoff_id": str(uuid4())}
        ).decode(),
        ArtifactRef("a" * 64, "a" * 64, 64),
        datetime.now(UTC),
    )


def test_operation_round_trip_and_retry_binding_exclude_server_generated_identity() -> None:
    record = operation()
    assert StudyOperation.from_dict(record.to_dict()) == record
    retried = replace(
        record, operation_id=uuid4(), attempt_id=uuid4(), created_at=datetime.now(UTC)
    )
    assert record.binding == retried.binding
    assert replace(record, origin_json=None).binding != record.binding


@pytest.mark.parametrize(
    "change",
    [
        {"operation_id": UUID(int=0)},
        {"submission_id": UUID(int=0)},
        {"created_at": datetime(2026, 1, 1)},
        {"kind": "shell"},
        {"request_json": "{}"},
        {"request_json": "x" * 65537},
        {"origin_json": '{"role":"approver"}'},
    ],
)
def test_operation_rejects_untrusted_or_unbounded_bindings(change: dict[str, object]) -> None:
    with pytest.raises((ValueError, TypeError)):
        replace(operation(), **change)  # type: ignore[arg-type]


def test_signal_is_strict_and_round_trips() -> None:
    signal = OperationSignal(uuid4(), "dispatch", datetime.now(UTC))
    assert OperationSignal.from_dict(signal.to_dict()) == signal
    for action in ("stop_running", "shell", ""):
        with pytest.raises(ValueError):
            replace(signal, action=action)
