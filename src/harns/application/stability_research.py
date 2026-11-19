"""Stored stability diagnostics over exactly reproduced performance ledgers."""

from dataclasses import asdict
from decimal import Decimal
from hashlib import sha256
from uuid import UUID, uuid4

from harns.analytics.performance import PerformanceConfig
from harns.analytics.stability import StabilityConfig, measure_stability
from harns.application.performance_research import run_performance
from harns.application.research import CompletedRun, ResearchRepository
from harns.application.run_verification import ReproducedResearch
from harns.application.snapshots import ArtifactStore, canonical_json
from harns.application.verification import (
    RetainedArtifacts,
    artifact_ref,
    read_json,
    require_decimal,
    require_fields,
    require_string,
    retain_verified,
)
from harns.domain.calendar import MarketCalendar


def _returns(value: object) -> tuple[Decimal, ...] | None:
    if value is None:
        return None
    if not isinstance(value, dict) or not isinstance(value.get("session_returns"), list):
        raise ValueError("performance session return vector required")
    return tuple(require_decimal(item) for item in value["session_returns"])


def run_stability(
    attempt_id: UUID,
    source_run_id: UUID,
    config: StabilityConfig,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    *,
    calendar: MarketCalendar,
    descriptive: bool = False,
) -> CompletedRun:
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
    periods: dict[str, object] = {}
    for name, value in require_fields(
        report.get("periods"), {"full", "research", "out_of_sample"}
    ).items():
        if not isinstance(value, dict):
            raise ValueError("performance period object required")
        periods[name] = {
            "start": value["start"],
            "as_of": value["as_of"],
            "stability": asdict(
                measure_stability(
                    _returns(value["strategy"]), _returns(value["buy_and_hold"]), config
                )
            ),
            "blocked_reasons": value["blocked_reasons"],
            "benchmark_unavailable_reason": value["benchmark_unavailable_reason"],
        }
    config_ref = retain_verified(canonical_json(asdict(config)), artifacts)
    document = {
        "workflow": "reproduced_strategy_stability",
        "workflow_version": "1",
        "calculation_version": "1",
        "decimal_precision": 28,
        "source_run": source.to_dict(),
        "snapshot_ids": list(map(str, source.snapshot_ids)),
        "source_strategy": report["source_strategy"],
        "parameters": asdict(config),
        "config_artifact": asdict(config_ref),
        "mode": report["mode"],
        "calendar": report["calendar"],
        "periods": periods,
        "assessment": report["assessment"],
        "analytical_state": report["analytical_state"],
        "blocked_reasons": report["blocked_reasons"],
        "point_in_time_eligible": False,
        "source_warnings": report["source_warnings"],
        "return_unit": "fraction_per_scheduled_session",
        "uncertainty": {
            "method": "intercept_only_newey_west_bartlett",
            "finite_sample_correction": False,
            "confidence": "0.95",
            "z": "1.959963984540054",
            "reference_distribution": "asymptotic_normal",
        },
        "condition_policy": "previous_partition_local_benchmark_wealth_returns_only",
        "warnings": [
            "stationarity_and_weak_dependence_are_assumptions_not_verified_properties",
            "lag_choice_is_explicit_not_optimized_or_automatically_selected",
            "nominal_intervals_are_not_multiple_testing_corrected_or_edge_certification",
            "mean_daily_difference_is_not_difference_in_compounded_total_returns",
            "conditional_groups_are_nonconsecutive_descriptive_samples_without_intervals",
            "same_stock_net_buy_and_hold_is_not_XU100_or_a_market_liquidity_regime",
            "benchmark_conditions_include_declared_costs_and_first_cash_to_close_return",
            "partition_warmup_is_unknown_and_no_state_is_carried_from_research_into_OOS",
            "no_strategy_or_source_eligibility_is_changed",
        ],
    }
    result = canonical_json(document)
    if len(result) > 2 * 1024 * 1024:
        raise ValueError("stability report size limit")
    result_ref = retain_verified(result, artifacts)
    return repository.save_run(CompletedRun(uuid4(), attempt_id, source.snapshot_ids, result_ref))
