"""Unit tests for typed research plans, DAG dependencies, completeness and invariants."""

from typing import Any
from uuid import uuid4

import pytest

from harns.application.model_routing import RoutingRejected, scope_digest
from harns.application.research_plan import (
    PlannedStudy,
    ResearchPlan,
    deterministic_execution_id,
    is_grant_sufficiently_specified,
    parse_model_plan,
    validate_scope_dependencies,
)
from harns.application.snapshots import canonical_json


def _reply(value: object) -> bytes:
    return canonical_json({"text": canonical_json(value).decode(), "finish_reason": "stop"})


def _sample_scope(*, with_options: bool = False, with_deps: bool = False) -> dict[str, Any]:
    grants: list[dict[str, Any]] = [
        {
            "name": "start_technical",
            "request": {
                "snapshot_id": str(uuid4()),
                "descriptive": True,
                "parameters": {"as_of": "2026-01-16"},
            },
        },
        {
            "name": "start_weekday",
            "request": {
                "snapshot_id": str(uuid4()),
                "descriptive": True,
                "parameters": {"as_of": "2026-01-16"},
            },
        },
        {
            "name": "start_fx_stock",
            "request": {
                "snapshot_id": str(uuid4()),
                "descriptive": True,
                "parameters": {"as_of": "2026-01-16"},
            },
        },
    ]
    if with_options:
        grants[1]["parameter_options"] = {"per_side_cost_bps": ["0", "12"]}
    if with_deps:
        grants[1]["depends_on"] = [0]
        grants[2]["depends_on"] = [1]
    return {
        "as_of": "2026-01-16",
        "purpose": "event_study",
        "descriptive": True,
        "grants": grants,
        "required_grants": [0, 1],
    }


def test_parse_model_plan_validates_structure_and_dag() -> None:
    attempt = str(uuid4())
    valid = _reply(
        {
            "plan": [
                {"name": "start_technical", "arguments": {"attempt_id": attempt, "request": {}}},
                {
                    "name": "start_weekday",
                    "arguments": {"attempt_id": attempt, "request": {}},
                    "depends_on": [0],
                },
            ]
        }
    )
    parsed = parse_model_plan(valid)
    assert parsed is not None
    assert len(parsed) == 2
    assert parsed[0]["depends_on"] == ()
    assert parsed[1]["depends_on"] == (0,)
    assert parse_model_plan(_reply({"name": "start_technical", "arguments": {}})) is None
    assert parse_model_plan(_reply({"finish": True})) is None

    for bad, pattern in (
        ({"plan": []}, "malformed_plan"),
        ({"plan": [{"name": "a", "arguments": {}}] * 4}, "malformed_plan"),
        ({"plan": [{"name": "a", "arguments": {}, "extra": 1}]}, "malformed_plan"),
        (
            {"plan": [{"name": "a", "arguments": {}, "depends_on": [0]}]},
            "invalid_plan_dependencies",
        ),
        (
            {"plan": [{"name": "a", "arguments": {}, "depends_on": [2]}]},
            "invalid_plan_dependencies",
        ),
        (
            {
                "plan": [
                    {"name": "a", "arguments": {}, "depends_on": [1]},
                    {"name": "b", "arguments": {}, "depends_on": [0]},
                ]
            },
            "cyclic_plan_dependencies",
        ),
    ):
        with pytest.raises(RoutingRejected, match=pattern):
            parse_model_plan(_reply(bad))


def test_scope_dependency_validation_rejects_cycles_and_invalid_indices() -> None:
    scope = _sample_scope(with_deps=True)
    assert validate_scope_dependencies(scope["grants"]) == {0: (), 1: (0,), 2: (1,)}

    scope["grants"][0]["depends_on"] = [2]
    with pytest.raises(RoutingRejected, match="cyclic_plan_dependencies"):
        validate_scope_dependencies(scope["grants"])

    scope["grants"][0]["depends_on"] = [0]
    with pytest.raises(RoutingRejected, match="invalid_plan_dependencies"):
        validate_scope_dependencies(scope["grants"])


def test_plan_completion_adds_only_sufficiently_specified_authorized_studies() -> None:
    attempt = uuid4()
    scope = _sample_scope(with_deps=True)
    scope["required_grants"] = [0, 1, 2]
    plan = ResearchPlan(
        attempt_id=str(attempt),
        scope_sha256=scope_digest(scope),
        required_grants=(0, 1, 2),
        permitted_grants=(0, 1, 2),
    )
    first = PlannedStudy(
        study_id="grant-0",
        grant_index=0,
        tool=scope["grants"][0]["name"],
        request=scope["grants"][0]["request"],
        origin="model_proposal",
    )
    plan.add_study(first)
    exec_id = deterministic_execution_id(attempt, first.tool, first.request)
    plan.mark_running(first.study_id, exec_id)
    plan.mark_completed(first.study_id, str(uuid4()), "a" * 64)

    added, underspecified = plan.complete_from_scope(scope)
    assert [s.grant_index for s in added] == [1, 2]
    assert underspecified == []
    assert [s.depends_on for s in added] == [("grant-0",), ("grant-1",)]

    # Execution order respects dependencies strictly.
    nxt = plan.next_runnable()
    assert nxt is not None and nxt.study_id == "grant-1"
    plan.mark_running("grant-1", deterministic_execution_id(attempt, nxt.tool, nxt.request))
    plan.mark_completed("grant-1", str(uuid4()), "b" * 64)

    last = plan.next_runnable()
    assert last is not None and last.study_id == "grant-2"
    plan.mark_running("grant-2", deterministic_execution_id(attempt, last.tool, last.request))
    plan.mark_completed("grant-2", str(uuid4()), "c" * 64)

    assert plan.next_runnable() is None
    plan.verify_completion_invariants()
    summary = plan.orchestration_summary()
    assert summary["plan_assisted"] is True
    assert summary["model_proposed_studies"] == 1
    assert summary["orchestration_completed_studies"] == 2
    assert summary["completed_count"] == 3


def test_plan_never_fabricates_parameters_for_underspecified_grants() -> None:
    scope = _sample_scope(with_options=True)
    assert is_grant_sufficiently_specified(scope["grants"][0]) is True
    assert is_grant_sufficiently_specified(scope["grants"][1]) is False

    plan = ResearchPlan(
        attempt_id=str(uuid4()),
        scope_sha256=scope_digest(scope),
        required_grants=(0, 1),
        permitted_grants=(0, 1),
    )
    added, underspecified = plan.complete_from_scope(scope)
    assert added == []
    assert underspecified == [1]
    assert plan.studies == []


def test_dependency_failure_and_withholding_cascade_deterministically() -> None:
    attempt = uuid4()
    scope = _sample_scope(with_deps=True)
    scope["required_grants"] = [0, 1, 2]
    plan = ResearchPlan(
        attempt_id=str(attempt),
        scope_sha256=scope_digest(scope),
        required_grants=(0, 1, 2),
        permitted_grants=(0, 1, 2),
    )
    plan.complete_from_scope(scope)
    first = plan.next_runnable()
    assert first is not None and first.study_id == "grant-0"
    plan.mark_running(
        first.study_id, deterministic_execution_id(attempt, first.tool, first.request)
    )
    plan.mark_withheld(
        first.study_id,
        "study_quality_or_lifecycle_blocked",
        ("point_in_time_eligibility_unverified",),
    )
    assert plan.next_runnable() is None
    statuses = {s.study_id: (s.status, s.reason) for s in plan.studies}
    assert statuses == {
        "grant-0": ("withheld", "study_quality_or_lifecycle_blocked"),
        "grant-1": ("failed", "dependency_withheld"),
        "grant-2": ("failed", "dependency_failed"),
    }
    with pytest.raises(RoutingRejected, match="required_studies_missing"):
        plan.verify_completion_invariants()


def test_duplicate_and_unauthorized_study_guards() -> None:
    attempt = uuid4()
    scope = _sample_scope()
    plan = ResearchPlan(
        attempt_id=str(attempt),
        scope_sha256=scope_digest(scope),
        required_grants=(0, 1),
        permitted_grants=(0, 1),
    )
    unauthorized = PlannedStudy(
        study_id="grant-2",
        grant_index=2,
        tool=scope["grants"][2]["name"],
        request=scope["grants"][2]["request"],
        origin="model_proposal",
    )
    with pytest.raises(RoutingRejected, match="question_grant_mismatch"):
        plan.add_study(unauthorized)

    study = PlannedStudy(
        study_id="grant-0",
        grant_index=0,
        tool=scope["grants"][0]["name"],
        request=scope["grants"][0]["request"],
        origin="model_proposal",
    )
    plan.add_study(study)
    with pytest.raises(RoutingRejected, match="ambiguous_or_repeated_grant"):
        plan.add_study(study)

    exec_id = deterministic_execution_id(attempt, study.tool, study.request)
    plan.mark_running("grant-0", exec_id)
    with pytest.raises(RoutingRejected, match="duplicate_study_execution"):
        plan.mark_running("grant-0", exec_id)
