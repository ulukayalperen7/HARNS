"""Typed, deterministic research plans and lifecycle tracking for multi-study orchestration."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any, Literal
from uuid import UUID, uuid5

from harns.application.model_routing import MAX_STUDIES, RoutingRejected, proposal_json
from harns.application.snapshots import canonical_json

PLAN_VERSION = "research-plan/1"

StudyStatus = Literal["pending", "running", "completed", "failed", "withheld"]
StudyOrigin = Literal["model_plan", "model_proposal", "scope_completion"]

TERMINAL_STATUSES: frozenset[str] = frozenset({"completed", "failed", "withheld"})
WITHHELD_REASONS: frozenset[str] = frozenset(
    {"study_quality_or_lifecycle_blocked", "historical_eligibility_unverified"}
)


def _utc_now() -> str:
    return datetime.now(UTC).isoformat()


def deterministic_execution_id(attempt: UUID, tool: str, request: dict[str, Any]) -> UUID:
    """Bind one deterministic execution UUID to the attempt, tool and canonical request."""
    return uuid5(attempt, canonical_json([tool, request]).decode())


def is_grant_sufficiently_specified(grant: dict[str, Any]) -> bool:
    """True when an authorized grant carries a complete pinned request with no model choices."""
    return "parameter_options" not in grant and not grant.get("flexible_window")


def validate_scope_dependencies(grants: list[dict[str, Any]]) -> dict[int, tuple[int, ...]]:
    """Validate optional grant-level dependency indices and ensure they form a DAG."""
    deps: dict[int, tuple[int, ...]] = {}
    count = len(grants)
    for index, grant in enumerate(grants):
        if "depends_on" not in grant:
            deps[index] = ()
            continue
        raw = grant["depends_on"]
        if (
            not isinstance(raw, list)
            or any(type(item) is not int or not 0 <= item < count or item == index for item in raw)
            or len(set(raw)) != len(raw)
        ):
            raise RoutingRejected("invalid_plan_dependencies")
        deps[index] = tuple(raw)
    _check_acyclic(deps)
    return deps


def _check_acyclic(graph: dict[Any, tuple[Any, ...]]) -> None:
    in_degree = {node: 0 for node in graph}
    dependents: dict[Any, list[Any]] = {node: [] for node in graph}
    for node, parents in graph.items():
        for parent in parents:
            if parent not in graph:
                raise RoutingRejected("invalid_plan_dependencies")
            in_degree[node] += 1
            dependents[parent].append(node)
    ready = [node for node, degree in in_degree.items() if degree == 0]
    visited = 0
    while ready:
        current = ready.pop(0)
        visited += 1
        for child in dependents[current]:
            in_degree[child] -= 1
            if in_degree[child] == 0:
                ready.append(child)
    if visited != len(graph):
        raise RoutingRejected("cyclic_plan_dependencies")


def parse_model_plan(raw: bytes) -> list[dict[str, Any]] | None:
    """Parse an explicit structured multi-study plan proposal, or return None for single actions."""
    proposal = proposal_json(raw)
    if not isinstance(proposal, dict) or set(proposal) != {"plan"}:
        return None
    items = proposal["plan"]
    if not isinstance(items, list) or not 1 <= len(items) <= MAX_STUDIES:
        raise RoutingRejected("malformed_plan")
    parsed: list[dict[str, Any]] = []
    graph: dict[int, tuple[int, ...]] = {}
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise RoutingRejected("malformed_plan")
        keys = set(item)
        if not {"name", "arguments"} <= keys or not keys <= {"name", "arguments", "depends_on"}:
            raise RoutingRejected("malformed_plan")
        deps_raw = item.get("depends_on", [])
        if (
            not isinstance(deps_raw, list)
            or any(
                type(dep) is not int or not 0 <= dep < len(items) or dep == index
                for dep in deps_raw
            )
            or len(set(deps_raw)) != len(deps_raw)
        ):
            raise RoutingRejected("invalid_plan_dependencies")
        graph[index] = tuple(deps_raw)
        parsed.append(
            {
                "name": item["name"],
                "arguments": item["arguments"],
                "depends_on": tuple(deps_raw),
            }
        )
    _check_acyclic(graph)
    return parsed


@dataclass
class PlannedStudy:
    """One authorized study step tracked through its deterministic execution lifecycle."""

    study_id: str
    grant_index: int
    tool: str
    request: dict[str, Any]
    origin: StudyOrigin
    depends_on: tuple[str, ...] = ()
    status: StudyStatus = "pending"
    execution_id: str | None = None
    study_run_id: str | None = None
    evidence_sha256: str | None = None
    reason: str | None = None
    data_limits: tuple[str, ...] = ()
    started_at: str | None = None
    finished_at: str | None = None

    @property
    def request_sha256(self) -> str:
        return sha256(canonical_json(self.request)).hexdigest()

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "study_id": self.study_id,
            "grant_index": self.grant_index,
            "tool": self.tool,
            "request_sha256": self.request_sha256,
            "origin": self.origin,
            "depends_on": list(self.depends_on),
            "status": self.status,
            "execution_id": self.execution_id,
            "study_run_id": self.study_run_id,
            "evidence_sha256": self.evidence_sha256,
            "reason": self.reason,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
        }
        if self.data_limits:
            payload["data_limits"] = list(self.data_limits)
        return payload


@dataclass
class ResearchPlan:
    """Controller-owned execution plan enforcing authorization, DAG order and completion."""

    attempt_id: str
    scope_sha256: str
    required_grants: tuple[int, ...]
    permitted_grants: tuple[int, ...]
    studies: list[PlannedStudy] = field(default_factory=list)
    premature_finish_count: int = 0
    events: list[dict[str, Any]] = field(default_factory=list)
    _by_id: dict[str, PlannedStudy] = field(default_factory=dict, init=False, repr=False)
    _grant_indices: set[int] = field(default_factory=set, init=False, repr=False)
    _execution_ids: set[str] = field(default_factory=set, init=False, repr=False)

    def __post_init__(self) -> None:
        if not set(self.required_grants) <= set(self.permitted_grants):
            raise RoutingRejected("invalid_question_binding")
        for study in list(self.studies):
            self._register(study)
        self.validate_dag()

    def _register(self, study: PlannedStudy) -> None:
        if study.grant_index not in self.permitted_grants:
            raise RoutingRejected("question_grant_mismatch")
        if study.grant_index in self._grant_indices:
            raise RoutingRejected("ambiguous_or_repeated_grant")
        if study.study_id in self._by_id:
            raise RoutingRejected("duplicate_study_id")
        if study.execution_id is not None and study.execution_id in self._execution_ids:
            raise RoutingRejected("duplicate_study_execution")
        self._by_id[study.study_id] = study
        self._grant_indices.add(study.grant_index)
        if study.execution_id is not None:
            self._execution_ids.add(study.execution_id)

    def add_study(self, study: PlannedStudy, *, validate_deps: bool = True) -> None:
        if len(self.studies) >= MAX_STUDIES:
            raise RoutingRejected("study_budget_exhausted")
        self._register(study)
        self.studies.append(study)
        self.events.append(
            {
                "event": "study_added",
                "study_id": study.study_id,
                "grant_index": study.grant_index,
                "tool": study.tool,
                "origin": study.origin,
                "depends_on": list(study.depends_on),
                "at": _utc_now(),
            }
        )
        if validate_deps:
            self.validate_dag()

    def validate_dag(self) -> None:
        if len(self.studies) > MAX_STUDIES:
            raise RoutingRejected("study_budget_exhausted")
        graph = {study.study_id: study.depends_on for study in self.studies}
        _check_acyclic(graph)

    def study_for_grant(self, grant_index: int) -> PlannedStudy | None:
        return next((study for study in self.studies if study.grant_index == grant_index), None)

    def completed_grants(self) -> set[int]:
        return {study.grant_index for study in self.studies if study.status == "completed"}

    def missing_required_grants(self) -> list[int]:
        return [index for index in self.required_grants if index not in self._grant_indices]

    def has_incomplete_required(self) -> bool:
        return not set(self.required_grants) <= self.completed_grants()

    def record_premature_finish(self, *, intercepted: bool) -> None:
        self.premature_finish_count += 1
        self.events.append(
            {
                "event": "premature_finish",
                "intercepted": intercepted,
                "completed_grants": sorted(self.completed_grants()),
                "required_grants": list(self.required_grants),
                "at": _utc_now(),
            }
        )

    def complete_from_scope(self, scope: dict[str, Any]) -> tuple[list[PlannedStudy], list[int]]:
        """Append missing authorized, sufficiently-specified required studies."""
        grants = scope["grants"]
        scope_deps = validate_scope_dependencies(grants)
        missing = self.missing_required_grants()
        if not missing:
            return [], []
        # Include any transitive scope-declared dependencies of missing required grants,
        # strictly within permitted_grants and sufficiently-specified pinned inputs.
        closure: list[int] = []
        visiting: list[int] = list(missing)
        while visiting:
            idx = visiting.pop(0)
            if idx in self._grant_indices or idx in closure:
                continue
            for dep in scope_deps.get(idx, ()):
                if dep not in self.permitted_grants:
                    raise RoutingRejected("invalid_plan_dependencies")
                if dep not in self._grant_indices and dep not in closure:
                    visiting.insert(0, dep)
            closure.append(idx)

        added: list[PlannedStudy] = []
        underspecified: list[int] = []
        for idx in closure:
            grant = grants[idx]
            if not is_grant_sufficiently_specified(grant):
                underspecified.append(idx)
                continue
            dep_ids: list[str] = []
            for dep in scope_deps.get(idx, ()):
                existing = self.study_for_grant(dep)
                dep_ids.append(existing.study_id if existing is not None else f"grant-{dep}")
            study = PlannedStudy(
                study_id=f"grant-{idx}",
                grant_index=idx,
                tool=grant["name"],
                request=deepcopy(grant["request"]),
                origin="scope_completion",
                depends_on=tuple(dep_ids),
            )
            added.append(study)

        if underspecified:
            # Never add a partial completion when a dependency or required grant needs parameters.
            return [], underspecified
        if len(self.studies) + len(added) > MAX_STUDIES:
            raise RoutingRejected("study_budget_exhausted")
        for study in added:
            self.add_study(study, validate_deps=False)
        self.validate_dag()
        return added, []

    def propagate_dependency_failures(self) -> list[str]:
        """Mark pending studies failed whenever an upstream dependency failed or was withheld."""
        changed = True
        propagated: list[str] = []
        while changed:
            changed = False
            for study in self.studies:
                if study.status != "pending":
                    continue
                for dep_id in study.depends_on:
                    parent = self._by_id[dep_id]
                    if parent.status in {"failed", "withheld"}:
                        reason = (
                            "dependency_withheld"
                            if parent.status == "withheld"
                            else "dependency_failed"
                        )
                        study.status = "failed"
                        study.reason = reason
                        study.finished_at = _utc_now()
                        propagated.append(study.study_id)
                        self.events.append(
                            {
                                "event": "dependency_blocked",
                                "study_id": study.study_id,
                                "blocked_by": dep_id,
                                "reason": reason,
                                "at": study.finished_at,
                            }
                        )
                        changed = True
                        break
        return propagated

    def next_runnable(self) -> PlannedStudy | None:
        self.propagate_dependency_failures()
        for study in self.studies:
            if study.status != "pending":
                continue
            if all(self._by_id[dep].status == "completed" for dep in study.depends_on):
                return study
        return None

    def mark_running(self, study_id: str, execution_id: UUID) -> None:
        study = self._by_id[study_id]
        if study.status != "pending":
            raise RoutingRejected("duplicate_study_execution")
        key = str(execution_id)
        if key in self._execution_ids:
            raise RoutingRejected("duplicate_study_execution")
        self._execution_ids.add(key)
        study.execution_id = key
        study.status = "running"
        study.started_at = _utc_now()

    def mark_completed(self, study_id: str, study_run_id: str, evidence_sha256: str) -> None:
        study = self._by_id[study_id]
        if study.status != "running":
            raise RoutingRejected("invalid_study_transition")
        study.status = "completed"
        study.study_run_id = study_run_id
        study.evidence_sha256 = evidence_sha256
        study.finished_at = _utc_now()

    def mark_withheld(self, study_id: str, reason: str, data_limits: tuple[str, ...] = ()) -> None:
        study = self._by_id[study_id]
        if study.status in TERMINAL_STATUSES:
            raise RoutingRejected("invalid_study_transition")
        study.status = "withheld"
        study.reason = reason
        study.data_limits = tuple(data_limits)
        study.finished_at = _utc_now()
        self.propagate_dependency_failures()

    def mark_failed(self, study_id: str, reason: str) -> None:
        study = self._by_id[study_id]
        if study.status in TERMINAL_STATUSES:
            raise RoutingRejected("invalid_study_transition")
        study.status = "failed"
        study.reason = reason
        study.finished_at = _utc_now()
        self.propagate_dependency_failures()

    def verify_completion_invariants(self) -> None:
        """Enforce general completion invariants before final interpretation and release."""
        if not 1 <= len(self.studies) <= MAX_STUDIES:
            raise RoutingRejected("required_studies_missing")
        if any(study.status in {"pending", "running"} for study in self.studies):
            raise RoutingRejected("plan_incomplete")
        completed = [study for study in self.studies if study.status == "completed"]
        if not completed:
            raise RoutingRejected("required_studies_missing")
        if len({study.grant_index for study in completed}) != len(completed):
            raise RoutingRejected("ambiguous_or_repeated_grant")
        if any(not study.study_run_id or not study.evidence_sha256 for study in completed):
            raise RoutingRejected("registered_evidence_unavailable")
        completed_ids = {study.grant_index for study in completed}
        if not set(self.required_grants) <= completed_ids:
            raise RoutingRejected("required_studies_missing")

    def orchestration_summary(self) -> dict[str, Any]:
        return {
            "version": PLAN_VERSION,
            "mode": "plan_driven",
            "plan_assisted": any(s.origin == "scope_completion" for s in self.studies),
            "model_planned_studies": sum(s.origin == "model_plan" for s in self.studies),
            "model_proposed_studies": sum(s.origin == "model_proposal" for s in self.studies),
            "orchestration_completed_studies": sum(
                s.origin == "scope_completion" for s in self.studies
            ),
            "premature_finish_intercepted": self.premature_finish_count,
            "study_statuses": {s.study_id: s.status for s in self.studies},
            "completed_count": sum(s.status == "completed" for s in self.studies),
            "failed_count": sum(s.status == "failed" for s in self.studies),
            "withheld_count": sum(s.status == "withheld" for s in self.studies),
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": PLAN_VERSION,
            "attempt_id": self.attempt_id,
            "scope_sha256": self.scope_sha256,
            "required_grants": list(self.required_grants),
            "permitted_grants": list(self.permitted_grants),
            "studies": [study.to_dict() for study in self.studies],
            "events": list(self.events),
        }
