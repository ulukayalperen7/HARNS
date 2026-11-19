"""Stored descriptive index conditions over exactly reproduced strategy returns."""

import json
from dataclasses import asdict
from datetime import date
from uuid import UUID, uuid4

from harns.analytics.market_regimes import (
    MarketRegimeConfig,
    classify_market_conditions,
    measure_market_regimes,
)
from harns.application.performance_verification import load_performance, performance_returns
from harns.application.price_research import load_price_research
from harns.application.research import CompletedRun, ResearchRepository
from harns.application.snapshots import ArtifactStore, canonical_json
from harns.application.verification import (
    RetainedArtifacts,
    require_fields,
    require_string,
    retain_verified,
)
from harns.domain.calendar import MarketCalendar
from harns.domain.reference import identifier

MAX_REPORT_BYTES = 2 * 1024 * 1024


def run_market_regimes(
    attempt_id: UUID,
    source_run_id: UUID,
    index_snapshot_id: UUID,
    config: MarketRegimeConfig,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    *,
    calendar: MarketCalendar,
    descriptive: bool = False,
) -> CompletedRun:
    identifier(attempt_id)
    source, report = load_performance(
        source_run_id, artifacts, repository, calendar=calendar, descriptive=descriptive
    )
    reference = repository.get_snapshot(index_snapshot_id)
    if reference.snapshot_id != index_snapshot_id:
        raise ValueError("market snapshot identity mismatch")
    source_instruments = {
        repository.get_snapshot(identity).instrument_id for identity in source.snapshot_ids
    }
    periods = {}
    blocked = set(report["blocked_reasons"])
    for name, part in require_fields(
        report.get("periods"), {"full", "research", "out_of_sample"}
    ).items():
        if not isinstance(part, dict):
            raise ValueError("performance period object required")
        start = date.fromisoformat(require_string(part["start"]))
        end = date.fromisoformat(require_string(part["as_of"]))
        market = load_price_research(
            index_snapshot_id,
            start,
            end,
            RetainedArtifacts(artifacts),
            repository,
            calendar=calendar,
            descriptive=descriptive,
        )
        if market.snapshot.snapshot_id != index_snapshot_id:
            raise ValueError("market snapshot identity mismatch")
        reasons = list(market.blocked)
        details = json.loads(market.snapshot.details_json)
        if (
            market.source_quality.get("price_unit") != "index-points"
            or details.get("volume_unit") != "provider-index-activity"
            or any(bar.volume_unit != "provider-index-activity" for bar in market.bars)
        ):
            reasons.append("requires_index_price_and_activity_units")
        if market.source_quality.get("currency") != report["capital_currency"]:
            reasons.append("market_currency_mismatch")
        if market.snapshot.instrument_id in source_instruments:
            reasons.append("market_reference_must_differ_from_strategy_inputs")
        reasons = sorted(set(reasons))
        blocked.update(reasons)
        conditions, conditional = None, None
        if not reasons:
            contexts = tuple(
                c
                for c in classify_market_conditions(
                    {bar.session_date: bar.close for bar in market.bars},
                    market.sessions,
                    end,
                    config,
                )
                if c.day >= start
            )
            conditions = [asdict(item) for item in contexts]
            conditional = asdict(
                measure_market_regimes(
                    performance_returns(part["strategy"]),
                    performance_returns(part["buy_and_hold"]),
                    contexts,
                )
            )
        periods[name] = {
            "start": start,
            "as_of": end,
            "conditions": conditions,
            "conditional_returns": conditional,
            "market_blocked_reasons": reasons,
            "market_coverage": market.coverage,
            "market_source_quality": market.source_quality,
            "market_diagnostics": [asdict(item) for item in market.diagnostics],
            "market_warnings": market.warnings,
            "source_blocked_reasons": part["blocked_reasons"],
            "benchmark_unavailable_reason": part["benchmark_unavailable_reason"],
        }
    config_ref = retain_verified(canonical_json(asdict(config)), artifacts)
    identities = tuple(sorted({*source.snapshot_ids, index_snapshot_id}))
    document = {
        "workflow": "reproduced_strategy_market_regimes",
        "workflow_version": "1",
        "calculation_version": "1",
        "decimal_precision": 28,
        "source_run": source.to_dict(),
        "source_strategy": report["source_strategy"],
        "snapshot_ids": list(map(str, identities)),
        "index_snapshot": {
            "snapshot_id": str(reference.snapshot_id),
            "fingerprint": reference.fingerprint,
            "symbol": reference.symbol,
            "capture": asdict(reference.capture),
            "prices": asdict(reference.prices) if reference.prices is not None else None,
        },
        "parameters": asdict(config),
        "config_artifact": asdict(config_ref),
        "calendar": report["calendar"],
        "mode": report["mode"],
        "periods": periods,
        "assessment": "BLOCKED_BY_DATA_QUALITY" if blocked else report["assessment"],
        "analytical_state": "ANALYSIS_UNSAFE" if blocked else report["analytical_state"],
        "blocked_reasons": sorted(blocked),
        "point_in_time_eligible": False,
        "source_warnings": report["source_warnings"],
        "return_unit": "fraction",
        "conditional_return_policy": "arithmetic_scheduled_session_returns_from_net_ledgers",
        "condition_units": {
            "prior_index_return": "lookback_return_fraction",
            "prior_annualized_volatility": "annualized_standard_deviation_fraction",
        },
        "condition_policy": "preceding_index_closes_only_before_return_session",
        "volatility_denominator": "sample_n_minus_one",
        "annualization_policy": "explicit_square_root_session_count_convention",
        "threshold_policy": "strictly_outside_trend_band_and_above_volatility_threshold",
        "warnings": [
            "index_proxy_is_not_verified_market_liquidity_or_macro_regime",
            "prior_price_dates_do_not_certify_original_time_availability",
            "thresholds_are_explicit_not_optimized_or_certified",
            "square_root_annualization_is_a_convention_not_verified_annual_risk",
            "source_returns_include_costs_and_initial_cash_to_first_close_conventions",
            "conditional_groups_are_nonconsecutive_descriptive_samples_without_intervals",
            "no_portfolio_simulation_or_eligibility_upgrade",
            "chronological_oos_not_certified_untouched_holdout",
        ],
    }
    payload = canonical_json(document)
    if len(payload) > MAX_REPORT_BYTES:
        raise ValueError("market regime report size limit")
    ref = retain_verified(payload, artifacts)
    return repository.save_run(CompletedRun(uuid4(), attempt_id, identities, ref))
