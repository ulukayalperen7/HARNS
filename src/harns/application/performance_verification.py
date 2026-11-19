"""Read-only verification of pinned performance reports and their source ledgers."""

from dataclasses import asdict
from decimal import Decimal
from hashlib import sha256
from typing import Any
from uuid import UUID

from harns.analytics.performance import PerformanceConfig
from harns.application.performance_research import run_performance
from harns.application.research import CompletedRun, ResearchRepository
from harns.application.run_verification import ReproducedResearch
from harns.application.snapshots import ArtifactStore
from harns.application.verification import (
    RetainedArtifacts,
    artifact_ref,
    read_json,
    require_decimal,
    require_fields,
    require_string,
)
from harns.domain.calendar import MarketCalendar


def load_performance(
    source_run_id: UUID,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    *,
    calendar: MarketCalendar,
    descriptive: bool = False,
) -> tuple[CompletedRun, dict[str, Any]]:
    source = repository.get_run(source_run_id)
    if source.run_id != source_run_id or not source.snapshot_ids:
        raise ValueError("performance source identity mismatch")
    ref = artifact_ref(asdict(source.report))
    if ref.size > 16 * 1024 * 1024:
        raise ValueError("performance source size limit")
    payload = artifacts.read(ref)
    if len(payload) != ref.size or sha256(payload).hexdigest() != ref.digest:
        raise ValueError("performance source integrity mismatch")
    report = read_json(payload)
    if (
        not isinstance(report, dict)
        or report.get("workflow") != "reproduced_strategy_performance"
        or report.get("workflow_version") != "1"
    ):
        raise ValueError("unsupported performance workflow or version")
    if report.get("snapshot_ids") != list(map(str, source.snapshot_ids)):
        raise ValueError("performance source snapshot mismatch")
    if report.get("mode") != ("descriptive_latest_vintage" if descriptive else "strict"):
        raise ValueError("performance source mode mismatch")
    params = require_fields(
        report.get("parameters"), {"sessions_per_year", "risk_free_per_session"}
    )
    annualizer = params["sessions_per_year"]
    if type(annualizer) is not int:
        raise ValueError("integer performance annualizer required")
    rate = params["risk_free_per_session"]
    performance = PerformanceConfig(annualizer, require_decimal(rate) if rate is not None else None)
    parent = require_fields(
        report.get("source_run"), {"run_id", "attempt_id", "snapshot_ids", "report"}
    )
    readonly = ReproducedResearch(repository, source)
    run_performance(
        source.attempt_id,
        UUID(require_string(parent["run_id"])),
        performance,
        RetainedArtifacts(artifacts),
        readonly,
        calendar=calendar,
        descriptive=descriptive,
    )
    if not readonly.verified:
        raise ValueError("performance reproduction was not verified")
    return source, report


def performance_returns(value: object) -> tuple[Decimal, ...] | None:
    if value is None:
        return None
    if not isinstance(value, dict) or not isinstance(value.get("session_returns"), list):
        raise ValueError("performance session return vector required")
    return tuple(require_decimal(item) for item in value["session_returns"])
