"""Stored stability diagnostics over exactly reproduced performance ledgers."""

from dataclasses import asdict
from uuid import UUID, uuid4

from harns.analytics.stability import StabilityConfig, measure_stability
from harns.application.performance_verification import load_performance, performance_returns
from harns.application.research import CompletedRun, ResearchRepository
from harns.application.snapshots import ArtifactStore, canonical_json
from harns.application.verification import (
    require_fields,
    retain_verified,
)
from harns.domain.calendar import MarketCalendar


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
    source, report = load_performance(
        source_run_id, artifacts, repository, calendar=calendar, descriptive=descriptive
    )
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
                    performance_returns(value["strategy"]),
                    performance_returns(value["buy_and_hold"]),
                    config,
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
