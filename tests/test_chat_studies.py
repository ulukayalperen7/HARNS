"""Configured chat actions share durable financial authority and Stop arbitration."""

from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest

from harns.application.chat_context import validate_selection
from harns.application.chat_studies import ChatStudies
from harns.application.local_chat import ChatCancellation
from tests.test_study_operations import setup


def scope(request: dict[str, Any], kind: str = "weekday") -> dict[str, Any]:
    result = {
        "kind": kind,
        "snapshot_id": request["snapshot_id"],
        **{k: request["parameters"][k] for k in ("start", "split", "as_of")},
        "descriptive": request["descriptive"],
        "origin": {"conversation_id": str(uuid4()), "turn_id": str(uuid4())},
    }
    if kind == "weekday":
        result["per_side_cost_bps"] = request["parameters"]["per_side_cost_bps"]
    else:
        result["preset"] = "technical-catalog:1"
    return result


def test_one_turn_repeated_calls_publish_one_operation_and_keep_distinct_receipts(
    tmp_path: Path,
) -> None:
    service, operations, _, research, _, request = setup(tmp_path)
    events: list[dict[str, Any]] = []
    payload = scope(request)
    selection = validate_selection({"snapshot_ids": [request["snapshot_id"]], "run_ids": []})
    action = ChatStudies(service)(payload, selection, ChatCancellation(), events.append)
    assert [t["function"]["name"] for t in action.tools] == ["analyze_weekday"]
    result = action.dispatch("analyze_weekday", {})
    repeated = action.dispatch("analyze_weekday", {})
    assert result["operation"] == repeated["operation"]
    assert result["run"] == repeated["run"]
    assert len(operations.records) == len(research.runs) == 1
    assert result["status"] == "RETAINED" and result["report"] is None
    assert result["operation"]["submission_id"] != result["operation"]["attempt_id"]
    assert result["run"]["run_id"] != result["financial_receipt"]["run_id"]
    assert result["operation"]["origin"]["turn_id"] == payload["origin"]["turn_id"]
    assert events[0]["operation"]["status"] == "PREPARED"
    assert events[-1]["operation"]["status"] == "RETAINED"


@pytest.mark.parametrize("changed", ["source", "extra", "mode", "dates", "origin", "cost"])
def test_scope_rejects_missing_or_unselected_or_forged_settings_before_registration(
    tmp_path: Path, changed: str
) -> None:
    service, operations, _, _, _, request = setup(tmp_path)
    payload = scope(request)
    if changed == "source":
        payload["snapshot_id"] = str(uuid4())
    elif changed == "extra":
        payload["attempt_id"] = str(uuid4())
    elif changed == "mode":
        payload["descriptive"] = "true"
    elif changed == "dates":
        payload.pop("split")
    elif changed == "origin":
        payload["origin"]["role"] = "human"
    else:
        payload["per_side_cost_bps"] = "NaN"
    selection = validate_selection({"snapshot_ids": [request["snapshot_id"]], "run_ids": []})
    with pytest.raises(ValueError):
        ChatStudies(service)(payload, selection, ChatCancellation(), None)
    assert not operations.records


def test_no_scope_has_truthful_prerequisites_and_no_calculation_tools(tmp_path: Path) -> None:
    service, operations, _, _, _, _ = setup(tmp_path)
    action = ChatStudies(service)(None, None, ChatCancellation(), None)
    assert action.tools == []
    assert action.context["available"] is False
    with pytest.raises(ValueError):
        action.dispatch("analyze_weekday", {})
    assert not operations.records


def test_model_cannot_change_pinned_scope_or_call_other_kind(tmp_path: Path) -> None:
    service, operations, _, _, _, request = setup(tmp_path)
    payload = scope(request)
    selection = validate_selection({"snapshot_ids": [request["snapshot_id"]], "run_ids": []})
    action = ChatStudies(service)(payload, selection, ChatCancellation(), None)
    with pytest.raises(ValueError):
        action.dispatch("analyze_weekday", {"descriptive": True})
    with pytest.raises(ValueError):
        action.dispatch("analyze_technical", {})
    assert not operations.records
    payload["descriptive"] = False
    payload["origin"]["turn_id"] = str(uuid4())
    assert action.dispatch("analyze_weekday", {})["operation"]["request"]["descriptive"] is True


def test_stop_after_registration_before_dispatch_cancels_prepared_identity(tmp_path: Path) -> None:
    service, operations, _, research, lifecycle, request = setup(tmp_path)
    token = ChatCancellation()
    events: list[dict[str, Any]] = []

    def emit(event: dict[str, Any]) -> None:
        events.append(event)
        if event["operation"]["status"] == "PREPARED":
            token.cancel()

    action = ChatStudies(service)(
        scope(request),
        validate_selection({"snapshot_ids": [request["snapshot_id"]], "run_ids": []}),
        token,
        emit,
    )
    result = action.dispatch("analyze_weekday", {})
    assert result["status"] == "CANCELLED_BEFORE_DISPATCH"
    assert len(operations.records) == 1 and not research.runs and not lifecycle.runs
    assert events[-1]["operation"]["status"] == "CANCELLED_BEFORE_DISPATCH"


def test_stop_before_action_creates_no_operation(tmp_path: Path) -> None:
    service, operations, _, _, _, request = setup(tmp_path)
    token = ChatCancellation()
    action = ChatStudies(service)(
        scope(request),
        validate_selection({"snapshot_ids": [request["snapshot_id"]], "run_ids": []}),
        token,
        None,
    )
    token.cancel()
    with pytest.raises(ValueError):
        action.dispatch("analyze_weekday", {})
    assert not operations.records


def test_technical_preset_is_expanded_and_unknown_preset_is_rejected(tmp_path: Path) -> None:
    service, operations, _, _, _, request = setup(tmp_path, "technical")
    payload = scope(request, "technical")
    selection = validate_selection({"snapshot_ids": [request["snapshot_id"]], "run_ids": []})
    payload["preset"] = "arbitrary"
    with pytest.raises(ValueError):
        ChatStudies(service)(payload, selection, ChatCancellation(), None)
    assert not operations.records
    payload["preset"] = "technical-catalog:1"
    action = ChatStudies(service)(payload, selection, ChatCancellation(), None)
    result = action.dispatch("analyze_technical", {})
    assert result["operation"]["request"]["parameters"]["horizons"] == [1, 3, 5, 10]
    assert result["operation"]["request"]["parameters"]["indicators"]["bb_period"] == 20
    assert result["run"]["state"] == "HUMAN_REVIEW_PENDING"


def test_publication_without_ack_retains_identity_for_reconciliation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service, _, _, research, lifecycle, request = setup(tmp_path)
    append = lifecycle.append

    def lose_ack(event: Any) -> Any:
        if event.command.target == "ANALYSIS_EXECUTED":
            raise OSError("private fault")
        return append(event)

    monkeypatch.setattr(lifecycle, "append", lose_ack)
    action = ChatStudies(service)(
        scope(request),
        validate_selection({"snapshot_ids": [request["snapshot_id"]], "run_ids": []}),
        ChatCancellation(),
        None,
    )
    result = action.dispatch("analyze_weekday", {})
    assert result["status"] == "NEEDS_RECONCILIATION"
    assert result["financial_receipt"] is not None and len(research.runs) == 1
    assert "private fault" not in str(result)
    monkeypatch.setattr(lifecycle, "append", append)
    repeated = action.dispatch("analyze_weekday", {})
    assert repeated["operation"] == result["operation"]
    assert repeated["status"] == "RETAINED" and len(research.runs) == 1
    assert service.inspect(UUID(result["operation"]["operation_id"]))["status"] == "RETAINED"


def test_strict_source_block_stays_blocked_without_descriptive_retry(tmp_path: Path) -> None:
    service, operations, _, research, _, request = setup(tmp_path)
    payload = scope(request)
    payload["descriptive"] = False
    action = ChatStudies(service)(
        payload,
        validate_selection({"snapshot_ids": [request["snapshot_id"]], "run_ids": []}),
        ChatCancellation(),
        None,
    )
    result = action.dispatch("analyze_weekday", {})
    assert result["status"] == "RETAINED"
    assert result["run"]["assessment"] == "BLOCKED_BY_DATA_QUALITY"
    assert result["operation"]["request"]["descriptive"] is False
    assert len(operations.records) == len(research.runs) == 1


def test_stop_after_durable_dispatch_preserves_financial_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from harns.application import study_operations
    from harns.application.study_analysis import start_study_analysis

    service, operations, _, research, _, request = setup(tmp_path)
    token = ChatCancellation()

    def stopped(*args: Any, **kwargs: Any) -> Any:
        assert next(iter(operations.signals.values())).action == "dispatch"
        token.cancel()
        return start_study_analysis(*args, **kwargs)

    monkeypatch.setattr(study_operations, "start_study_analysis", stopped)
    action = ChatStudies(service)(
        scope(request),
        validate_selection({"snapshot_ids": [request["snapshot_id"]], "run_ids": []}),
        token,
        None,
    )
    result = action.dispatch("analyze_weekday", {})
    assert token.cancelled and result["status"] == "RETAINED" and len(research.runs) == 1
    assert result["signal"]["action"] == "dispatch"
    with pytest.raises(ValueError):
        action.dispatch("analyze_weekday", {})
    assert len(operations.records) == 1
