"""Lifecycle guards must hold independently of a model or transport."""

import importlib.util
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from harns.storage.artifacts import LocalArtifacts

NOW = datetime(2026, 11, 19, 20, tzinfo=UTC)


class MemoryLifecycle:
    def __init__(self) -> None:
        self.runs: dict[Any, Any] = {}
        self.events: dict[Any, Any] = {}

    def create(self, run: Any) -> Any:
        for existing in self.runs.values():
            if existing.creation_attempt == run.creation_attempt:
                if existing.identity_dict() != run.identity_dict():
                    raise ValueError("creation conflict")
                return existing
        self.runs[run.run_id] = run
        return run

    def get(self, run_id: Any) -> Any:
        return self.runs[run_id]

    def find_event(self, attempt_id: Any) -> Any:
        return self.events.get(attempt_id)

    def append(self, event: Any) -> Any:
        from harns.application.lifecycle import check_event

        existing = self.find_event(event.command.attempt_id)
        if existing is not None:
            if existing != event:
                raise ValueError("attempt conflict")
            return existing
        if self.get(event.before.run_id) != event.before:
            raise ValueError("revision conflict")
        check_event(event)
        self.events[event.command.attempt_id] = event
        self.runs[event.after.run_id] = event.after
        return event

    def history(self, run_id: Any) -> Any:
        return self.get(run_id), tuple(
            sorted(
                (e for e in self.events.values() if e.before.run_id == run_id),
                key=lambda e: e.after.revision,
            )
        )


def setup(tmp_path: Path) -> tuple[Any, MemoryLifecycle, LocalArtifacts, Any]:
    assert importlib.util.find_spec("harns.application.lifecycle") is not None
    from harns.application.lifecycle import HarnessPolicy, LifecycleService

    store, repo = LocalArtifacts(tmp_path), MemoryLifecycle()
    service = LifecycleService(store, repo)
    run = service.create(
        uuid4(),
        store.put(b'{"question":"authored"}'),
        HarnessPolicy("diagnostic", "1", False, False),
        at=NOW,
    )
    return service, repo, store, run


def command(run: Any, store: LocalArtifacts, target: str, **kwargs: Any) -> Any:
    from harns.application.lifecycle import LifecycleCommand

    return LifecycleCommand(
        uuid4(),
        run.revision,
        target,
        "human" if target == "PLAN_APPROVED" else "harness",
        "test-actor",
        NOW,
        store.put(b"verified diagnostic"),
        **kwargs,
    )


def test_cannot_jump_or_self_approve_and_conflicting_retry_is_rejected(tmp_path: Path) -> None:
    from dataclasses import replace

    service, _, store, run = setup(tmp_path)
    with pytest.raises(ValueError, match="order"):
        service.advance(run.run_id, command(run, store, "ANALYSIS_EXECUTED"))
    first = command(run, store, "QUESTION_VALIDATED")
    event = service.advance(run.run_id, first)
    with pytest.raises(ValueError, match="approval"):
        service.advance(
            run.run_id, replace(command(event.after, store, "PLAN_APPROVED"), actor_role="harness")
        )
    approved = service.advance(run.run_id, command(event.after, store, "PLAN_APPROVED"))
    assert service.advance(run.run_id, first) == event
    assert service.repository.get(run.run_id) == approved.after
    with pytest.raises(ValueError, match="attempt"):
        service.advance(run.run_id, replace(first, actor_id="different"))


def test_optional_stages_are_explicit_skips_and_review_cannot_self_close(tmp_path: Path) -> None:
    service, repo, store, run = setup(tmp_path)
    for target in (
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
    ):
        optional = target in {
            "HISTORICAL_EVALUATION_EXECUTED",
            "AI_EXPLANATION_GENERATED",
            "CLAIMS_VERIFIED",
        }
        kwargs: dict[str, Any] = {"skip_reason": "policy_omits_stage"} if optional else {}
        if target == "RISK_REVIEWED":
            kwargs["assessment"] = "INCONCLUSIVE"
        if optional:
            with pytest.raises(ValueError, match="skip"):
                service.advance(run.run_id, command(run, store, target))
        event = service.advance(run.run_id, command(run, store, target, **kwargs))
        run = event.after
    assert run.assessment == "INCONCLUSIVE" and run.state == "HUMAN_REVIEW_PENDING"
    history = service.history(run.run_id)
    assert len(history) == run.revision == 11
    assert sum(e.command.skip_reason is not None for e in history) == 3
    with pytest.raises(ValueError, match="review"):
        service.advance(run.run_id, command(run, store, "CLOSED"))
    assert repo.get(run.run_id) == run


def test_quality_block_requires_skips_and_cannot_be_upgraded(tmp_path: Path) -> None:
    service, _, store, run = setup(tmp_path)
    for target in ("QUESTION_VALIDATED", "PLAN_APPROVED", "DATA_ACQUIRED", "DATA_QUALITY_CHECKED"):
        args = {"assessment": "BLOCKED_BY_DATA_QUALITY"} if target == "DATA_QUALITY_CHECKED" else {}
        run = service.advance(run.run_id, command(run, store, target, **args)).after
    with pytest.raises(ValueError, match="skip"):
        service.advance(run.run_id, command(run, store, "ANALYSIS_EXECUTED"))
    for target in ("ANALYSIS_EXECUTED", "HISTORICAL_EVALUATION_EXECUTED"):
        run = service.advance(
            run.run_id, command(run, store, target, skip_reason="quality_block")
        ).after
    run = service.advance(run.run_id, command(run, store, "EVIDENCE_ASSEMBLED")).after
    with pytest.raises(ValueError, match="assessment"):
        service.advance(run.run_id, command(run, store, "RISK_REVIEWED", assessment="SUPPORTED"))
    assert (
        service.advance(run.run_id, command(run, store, "RISK_REVIEWED")).after.assessment
        == "BLOCKED_BY_DATA_QUALITY"
    )


@pytest.mark.parametrize("target", ["FAILED", "CANCELLED"])
def test_terminal_operation_keeps_prior_history(tmp_path: Path, target: str) -> None:
    service, _, store, run = setup(tmp_path)
    run = service.advance(run.run_id, command(run, store, "QUESTION_VALIDATED")).after
    event = service.advance(run.run_id, command(run, store, target))
    assert event.after.assessment is None
    assert len(service.history(run.run_id)) == 2
    with pytest.raises(ValueError, match="terminal"):
        service.advance(run.run_id, command(event.after, store, "PLAN_APPROVED"))


def test_artifacts_verified_on_retry_and_history_and_attempts_cannot_cross_runs(
    tmp_path: Path,
) -> None:
    from harns.application.lifecycle import HarnessPolicy

    service, _, store, run = setup(tmp_path)
    first = command(run, store, "QUESTION_VALIDATED")
    service.advance(run.run_id, first)
    second = service.create(
        uuid4(), run.configuration, HarnessPolicy("diagnostic", "1", False, False), at=NOW
    )
    with pytest.raises(ValueError, match="attempt"):
        service.advance(second.run_id, first)
    assert first.artifact is not None
    (store.root / first.artifact.key).write_bytes(b"corrupted")
    with pytest.raises(ValueError):
        service.advance(run.run_id, first)
    with pytest.raises(ValueError):
        service.history(run.run_id)


@pytest.mark.parametrize("role", ["model", "agent", "shell"])
def test_untrusted_role_is_not_a_transition_authority(tmp_path: Path, role: str) -> None:
    from dataclasses import replace

    service, _, store, run = setup(tmp_path)
    with pytest.raises(ValueError):
        service.advance(
            run.run_id, replace(command(run, store, "QUESTION_VALIDATED"), actor_role=role)
        )


def test_mandatory_stages_cannot_be_skipped(tmp_path: Path) -> None:
    from harns.application.lifecycle import HarnessPolicy

    service, _, store, _ = setup(tmp_path)
    run = service.create(
        uuid4(),
        store.put(b'{"question":"required-history-ai"}'),
        HarnessPolicy("full", "1", True, True),
        at=NOW,
    )
    for target in (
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
    ):
        with pytest.raises(ValueError, match="skip"):
            service.advance(run.run_id, command(run, store, target, skip_reason="convenient"))
        args = {"assessment": "INCONCLUSIVE"} if target == "RISK_REVIEWED" else {}
        run = service.advance(run.run_id, command(run, store, target, **args)).after
    assert run.state == "CLAIMS_VERIFIED"


def test_run_and_event_serialization_preserve_audit_fields(tmp_path: Path) -> None:
    from harns.application.lifecycle import HarnessRun, LifecycleCommand, LifecycleEvent

    service, _, store, run = setup(tmp_path)
    event = service.advance(run.run_id, command(run, store, "QUESTION_VALIDATED"))
    assert HarnessRun.from_dict(event.after.to_dict()) == event.after
    assert LifecycleEvent.from_dict(event.to_dict()) == event
    assert LifecycleCommand.from_dict(event.command.to_dict()) == event.command
    invalid = event.command.to_dict()
    invalid["expected_revision"] = False
    with pytest.raises(ValueError):
        LifecycleCommand.from_dict(invalid)


def test_creation_retry_does_not_reset_progress_or_accept_changed_policy(tmp_path: Path) -> None:
    from dataclasses import replace

    service, _, store, run = setup(tmp_path)
    advanced = service.advance(run.run_id, command(run, store, "QUESTION_VALIDATED")).after
    assert service.create(run.creation_attempt, run.configuration, run.policy, at=NOW) == advanced
    with pytest.raises(ValueError, match="creation"):
        service.create(
            run.creation_attempt, run.configuration, replace(run.policy, require_ai=True), at=NOW
        )


def test_corrupt_configuration_cannot_advance_and_header_tampering_is_detected(
    tmp_path: Path,
) -> None:
    from dataclasses import replace

    service, repo, store, run = setup(tmp_path)
    repo.runs[run.run_id] = replace(run, revision=1)
    with pytest.raises(ValueError, match="header"):
        service.history(run.run_id)
    repo.runs[run.run_id] = run
    (store.root / run.configuration.key).write_bytes(b"corrupted")
    with pytest.raises(ValueError):
        service.advance(run.run_id, command(run, store, "QUESTION_VALIDATED"))
    assert repo.events == {}


def test_event_timestamps_cannot_move_backwards(tmp_path: Path) -> None:
    from dataclasses import replace
    from datetime import timedelta

    service, _, store, run = setup(tmp_path)
    run = service.advance(
        run.run_id,
        replace(command(run, store, "QUESTION_VALIDATED"), at=NOW + timedelta(seconds=10)),
    ).after
    with pytest.raises(ValueError, match="time"):
        service.advance(run.run_id, command(run, store, "PLAN_APPROVED"))


def test_identical_request_committed_between_attempt_lookup_and_header_read(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service, repo, store, run = setup(tmp_path)
    request = command(run, store, "QUESTION_VALIDATED")
    get = repo.get
    interleave = True

    def racing_get(identity: Any) -> Any:
        nonlocal interleave
        if interleave:
            interleave = False
            service.advance(identity, request)
        return get(identity)

    monkeypatch.setattr(repo, "get", racing_get)
    event = service.advance(run.run_id, request)
    assert event == repo.events[request.attempt_id]
    assert len(repo.events) == 1 and repo.runs[run.run_id].revision == 1


def test_data_block_overrides_required_history_and_ai_with_explicit_reasons(tmp_path: Path) -> None:
    from harns.application.lifecycle import HarnessPolicy

    service, _, store, _ = setup(tmp_path)
    run = service.create(
        uuid4(),
        store.put(b'{"question":"blocked-full-policy"}'),
        HarnessPolicy("full", "1", True, True),
        at=NOW,
    )
    for target in ("QUESTION_VALIDATED", "PLAN_APPROVED", "DATA_ACQUIRED", "DATA_QUALITY_CHECKED"):
        args = {"assessment": "BLOCKED_BY_DATA_QUALITY"} if target == "DATA_QUALITY_CHECKED" else {}
        run = service.advance(run.run_id, command(run, store, target, **args)).after
    for target in (
        "ANALYSIS_EXECUTED",
        "HISTORICAL_EVALUATION_EXECUTED",
        "EVIDENCE_ASSEMBLED",
        "RISK_REVIEWED",
        "AI_EXPLANATION_GENERATED",
        "CLAIMS_VERIFIED",
    ):
        blocked_stage = target in {
            "ANALYSIS_EXECUTED",
            "HISTORICAL_EVALUATION_EXECUTED",
            "AI_EXPLANATION_GENERATED",
            "CLAIMS_VERIFIED",
        }
        if blocked_stage:
            with pytest.raises(ValueError, match="skip"):
                service.advance(run.run_id, command(run, store, target))
            with pytest.raises(ValueError, match="reason"):
                service.advance(
                    run.run_id, command(run, store, target, skip_reason="policy_omits_stage")
                )
        args = {"skip_reason": "quality_block"} if blocked_stage else {}
        run = service.advance(run.run_id, command(run, store, target, **args)).after
    assert run.assessment == "BLOCKED_BY_DATA_QUALITY"


def test_risk_can_discover_a_data_block_without_rewriting_completed_analysis(
    tmp_path: Path,
) -> None:
    from harns.application.lifecycle import HarnessPolicy

    service, _, store, _ = setup(tmp_path)
    run = service.create(
        uuid4(),
        store.put(b'{"question":"late-data-block"}'),
        HarnessPolicy("full", "1", True, True),
        at=NOW,
    )
    for target in (
        "QUESTION_VALIDATED",
        "PLAN_APPROVED",
        "DATA_ACQUIRED",
        "DATA_QUALITY_CHECKED",
        "ANALYSIS_EXECUTED",
        "HISTORICAL_EVALUATION_EXECUTED",
        "EVIDENCE_ASSEMBLED",
    ):
        run = service.advance(run.run_id, command(run, store, target)).after
    prior = service.history(run.run_id)
    run = service.advance(
        run.run_id, command(run, store, "RISK_REVIEWED", assessment="BLOCKED_BY_DATA_QUALITY")
    ).after
    assert service.history(run.run_id)[: len(prior)] == prior
    for target in ("AI_EXPLANATION_GENERATED", "CLAIMS_VERIFIED"):
        run = service.advance(
            run.run_id, command(run, store, target, skip_reason="quality_block")
        ).after
    assert run.assessment == "BLOCKED_BY_DATA_QUALITY"


def test_unknown_transition_rules_are_not_silently_replayed(tmp_path: Path) -> None:
    from harns.application.lifecycle import HarnessRun

    _, _, _, run = setup(tmp_path)
    serialized = run.to_dict()
    assert serialized["policy"]["rules_version"] == "1"
    serialized["policy"]["rules_version"] = "unsupported"
    with pytest.raises(ValueError, match="rules"):
        HarnessRun.from_dict(serialized)
