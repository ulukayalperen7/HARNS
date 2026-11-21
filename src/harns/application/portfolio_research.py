"""Fixed equal-capital sleeves over verified single-target A–D ledgers."""

from dataclasses import asdict, replace
from datetime import date, timedelta
from hashlib import sha256
from typing import Any
from uuid import UUID, uuid4

from harns.analytics.arithmetic import financial_arithmetic
from harns.analytics.order_risk import PortfolioOrder, SharedOrderRiskPolicy
from harns.analytics.performance import PerformanceConfig, measure_performance
from harns.analytics.portfolio import (
    MarkedPortfolioSleeve,
    PortfolioRiskPolicy,
    PortfolioSleeve,
    assess_portfolio_risk,
    combine_sleeves,
    measure_holdings,
)
from harns.analytics.shared_portfolio import run_shared_portfolio
from harns.application.backtest_verification import parse_sma_config
from harns.application.performance_ledger import performance_ledger
from harns.application.performance_verification import load_performance
from harns.application.price_research import read_snapshot_bars
from harns.application.research import CompletedRun, ResearchRepository
from harns.application.sector_research import _signals
from harns.application.snapshots import ArtifactStore, canonical_json
from harns.application.verification import (
    artifact_ref,
    read_json,
    require_decimal,
    require_fields,
    require_string,
    retain_verified,
)
from harns.domain.calendar import MarketCalendar
from harns.domain.reference import identifier

MAX_REPORT_BYTES = 2 * 1024 * 1024


def _document(locator: object, artifacts: ArtifactStore) -> dict[str, Any]:
    ref = artifact_ref(locator)
    if ref.size > 16 * 1024 * 1024:
        raise ValueError("portfolio source report size limit")
    payload = artifacts.read(ref)
    if len(payload) != ref.size or sha256(payload).hexdigest() != ref.digest:
        raise ValueError("portfolio source integrity mismatch")
    report = read_json(payload)
    if not isinstance(report, dict):
        raise ValueError("portfolio source object required")
    return report


def run_portfolio(
    attempt_id: UUID,
    source_run_ids: tuple[UUID, ...],
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    *,
    calendar: MarketCalendar,
    descriptive: bool = False,
    include_holdings: bool = False,
    shared_order_quantity: int | None = None,
    shared_policy: SharedOrderRiskPolicy | None = None,
    risk_policy: PortfolioRiskPolicy | None = None,
) -> CompletedRun:
    if risk_policy is not None and not isinstance(risk_policy, PortfolioRiskPolicy):
        raise ValueError("portfolio risk policy required")
    identifier(attempt_id)
    if type(include_holdings) is not bool:
        raise ValueError("include_holdings must be a boolean")
    if (
        not isinstance(source_run_ids, tuple)
        or not 1 <= len(source_run_ids) <= 30
        or len(set(source_run_ids)) != len(source_run_ids)
    ):
        raise ValueError("one to30 distinct performance sources required")
    if (shared_policy is None) != (shared_order_quantity is None):
        raise ValueError("shared order quantity and risk policy must be supplied together")
    if shared_order_quantity is not None and (
        type(shared_order_quantity) is not int
        or shared_order_quantity <= 0
        or len(source_run_ids) < 2
    ):
        raise ValueError("shared simulation requires a positive quantity and at least two sources")
    for identity in source_run_ids:
        identifier(identity)
    loaded = [
        load_performance(
            identity, artifacts, repository, calendar=calendar, descriptive=descriptive
        )
        for identity in sorted(source_run_ids)
    ]
    first = loaded[0][1]
    common = (
        "parameters",
        "calendar",
        "capital_currency",
        "initial_cash",
        "source_strategy",
        "cost_policy",
        "terminal_policy",
        "partition_policy",
        "mode",
    )
    if any(any(report[key] != first[key] for key in common) for _, report in loaded):
        raise ValueError("portfolio conventions, currency, strategy and capital must match")
    initial = require_decimal(first["initial_cash"])
    currency = require_string(first["capital_currency"])
    params = first["parameters"]
    rate = params["risk_free_per_session"]
    config = PerformanceConfig(
        params["sessions_per_year"], require_decimal(rate) if rate is not None else None
    )
    with financial_arithmetic():
        capital = initial * len(loaded)
    bars = {}
    members = []
    for source, report in loaded:
        target = repository.get_snapshot(source.snapshot_ids[0])
        if target.snapshot_id != source.snapshot_ids[0]:
            raise ValueError("portfolio target snapshot identity mismatch")
        parent = _document(report["source_run"]["report"], artifacts)
        if shared_policy is not None:
            bars[target.instrument_id] = {
                b.session_date: b for b in read_snapshot_bars(target, artifacts)
            }
        members.append((source, report, target.instrument_id, parent))
    if len({identity for _, _, identity, _ in members}) != len(members):
        raise ValueError("portfolio requires distinct traded instruments")
    execution = members[0][3].get("inherited_execution", members[0][3]["parameters"])
    if any(
        parent.get("inherited_execution", parent["parameters"]) != execution
        for _, _, _, parent in members
    ):
        raise ValueError("portfolio execution and SMA parameters must match")
    periods = {}
    for name in ("full", "research", "out_of_sample"):
        prototype = first["periods"][name]
        start, end = (date.fromisoformat(prototype[key]) for key in ("start", "as_of"))
        sessions = calendar.sessions(start, end + timedelta(days=1))
        fields: dict[str, Any] = {}
        for kind in ("strategy", "buy_and_hold"):
            sleeves, unavailable = [], []
            marked = []
            for source, report, identity, parent in members:
                part = report["periods"][name]
                if (part["start"], part["as_of"]) != (prototype["start"], prototype["as_of"]):
                    raise ValueError("portfolio period mismatch")
                raw = parent["periods"][name].get("strategy")
                if kind == "buy_and_hold":
                    locator = part["benchmark_ledger_reference"]
                    raw = None
                    if locator is not None:
                        hint = require_fields(locator, {"run_id", "report", "period", "field"})
                        if hint["period"] != name or hint["field"] != "benchmark":
                            raise ValueError("portfolio benchmark locator mismatch")
                        benchmark = _document(hint["report"], artifacts)
                        raw = benchmark["periods"][name].get("benchmark")
                data = performance_ledger(raw, initial) if part[kind] is not None else None
                if data is None:
                    unavailable.append(str(source.run_id))
                    continue
                if not isinstance(raw, dict):
                    raise ValueError("portfolio ledger object required")
                days = tuple(date.fromisoformat(row["session_date"]) for row in raw["equity"])
                if days != sessions:
                    raise ValueError("portfolio ledger scheduled sessions mismatch")
                sleeve = PortfolioSleeve(identity, currency, days, data)
                sleeves.append(sleeve)
                if include_holdings or risk_policy is not None:
                    marked.append(
                        MarkedPortfolioSleeve(
                            sleeve,
                            tuple(require_decimal(row["cash"]) for row in raw["equity"]),
                            tuple(require_decimal(row["close"]) for row in raw["equity"]),
                        )
                    )
            combined = combine_sleeves(tuple(sleeves)) if not unavailable else None
            fields[kind] = (
                asdict(measure_performance(combined, config)) if combined is not None else None
            )
            fields[kind + "_equity"] = combined.equity if combined is not None else None
            fields[kind + "_unavailable_sources"] = unavailable
            if include_holdings or risk_policy is not None:
                fields[kind + "_holdings"] = (
                    asdict(measure_holdings(tuple(marked))) if not unavailable else None
                )
            if risk_policy is not None:
                fields[kind + "_risk"] = (
                    asdict(assess_portfolio_risk(tuple(marked), risk_policy))
                    if not unavailable
                    else {"status": "UNKNOWN", "breaches": (), "unavailable_sources": unavailable}
                )
        with financial_arithmetic():
            difference = (
                fields["strategy"]["total_return"] - fields["buy_and_hold"]["total_return"]
                if fields["strategy"] is not None and fields["buy_and_hold"] is not None
                else None
            )
        if shared_policy is not None and shared_order_quantity is not None:
            fields["shared_portfolio"] = None
            if fields["strategy"] is not None:
                orders = []
                for _, _, identity, parent in members:
                    period = parent["periods"][name]
                    signals = _signals(period.get("filtered_signals", period.get("signals")))
                    for day, signal in signals.items():
                        if signal.enter:
                            orders.append(
                                PortfolioOrder(identity, day, shared_order_quantity, "buy")
                            )
                        if signal.exit:
                            orders.append(
                                PortfolioOrder(identity, day, shared_order_quantity, "sell")
                            )
                settings = replace(
                    parse_sma_config(execution).execution,
                    start=start,
                    as_of=end,
                    initial_cash=capital,
                )
                fields["shared_portfolio"] = asdict(
                    run_shared_portfolio(bars, tuple(orders), sessions, settings, shared_policy)
                )
        periods[name] = {
            "start": start,
            "as_of": end,
            "sessions": sessions,
            **fields,
            "strategy_minus_buy_and_hold_return": difference,
            "source_blocked_reasons": {
                str(source.run_id): report["periods"][name]["blocked_reasons"]
                for source, report, _, _ in members
            },
        }
    blocked = sorted({reason for _, report in loaded for reason in report["blocked_reasons"]})
    incomplete = any(p["strategy"] is None or p["buy_and_hold"] is None for p in periods.values())
    identities = tuple(
        sorted({identity for source, _ in loaded for identity in source.snapshot_ids})
    )
    document = {
        "workflow": "fixed_capital_portfolio",
        "workflow_version": "1",
        "calculation_version": "1",
        "decimal_precision": 28,
        "source_runs": [source.to_dict() for source, _ in loaded],
        "snapshot_ids": list(map(str, identities)),
        "instruments": [str(identity) for _, _, identity, _ in members],
        "execution_parameters": execution,
        "sleeves": [
            {
                "source_run_id": str(source.run_id),
                "instrument_id": str(identity),
                "strategy_parameters": parent["parameters"],
            }
            for source, _, identity, parent in members
        ],
        "source_strategy": first["source_strategy"],
        "mode": first["mode"],
        "parameters": first["parameters"],
        "calendar": first["calendar"],
        "capital_currency": currency,
        "initial_cash": capital,
        "sleeve_initial_cash": initial,
        "sleeve_count": len(loaded),
        "periods": periods,
        "blocked_reasons": blocked,
        "assessment": "BLOCKED_BY_DATA_QUALITY" if blocked or incomplete else "INCONCLUSIVE",
        "analytical_state": "ANALYSIS_UNSAFE" if blocked or incomplete else "INVESTIGATE",
        "point_in_time_eligible": False,
        "return_unit": "fraction",
        "capital_policy": "equal_initial_cash_isolated_sleeves_no_rebalancing_or_transfers",
        "missing_policy": "all_declared_sleeves_required_separately_for_strategy_and_benchmark",
        "close_exposure_policy": "fraction_of_sessions_with_any_positive_sleeve_position",
        "trade_policy": "pooled_closed_sleeve_trades_not_independent_trials",
        "source_warnings": {
            str(source.run_id): report["source_warnings"] for source, report in loaded
        },
        "warnings": [
            "sums_verified_net_equity_marks_not_rounded_session_returns",
            "source_costs_not_subtracted_again_no_cross_sleeve_cash_interest",
            "closed_trade_statistics_are_pooled_not_capital_weighted_portfolio_trades",
            "close_exposure_is_any_position_not_capital_weighted_exposure",
            "independent_flat_partitions_not_concatenated_wealth",
            "no_missing_sleeve_fill_or_implicit_survivor_selection",
            "no_portfolio_risk_management_or_source_eligibility_upgrade",
            "per_sleeve_filter_parameters_are_explicit_not_optimized_or_certified",
            "chronological_oos_not_certified_untouched_holdout",
        ],
    }
    if include_holdings or risk_policy is not None:
        document["holdings_policy"] = "closing_long_only_marks_not_shared_risk_enforcement"
        document["holdings_calculation_version"] = "1"
        document["warnings"].extend(
            [
                "holdings_use_source_normalized_price_units_not_certified_historical_shares",
                "closing_marks_exclude_intraday_peak_exposure_and_execution_order",
                "exposure_and_largest_position_fractions_use_total_net_portfolio_equity",
                "no_position_limits_sector_caps_drawdown_gates_or_shared_order_allocation",
            ]
        )
    if risk_policy is not None:
        document["warnings"].remove(
            "no_position_limits_sector_caps_drawdown_gates_or_shared_order_allocation"
        )
        document["warnings"].append("no_sector_caps_or_shared_order_allocation")
        document["risk_policy"] = asdict(risk_policy)
        document["risk_calculation_version"] = "1"
        document["risk_scope"] = "all_partitions_strategy_closing_marks_benchmark_informational"
        document["risk_denominators"] = {
            "exposure": "positive_total_net_equity_including_cash",
            "drawdown": "running_peak_including_partition_initial_cash",
        }
        statuses = {part["strategy_risk"]["status"] for part in periods.values()}
        document["risk_status"] = (
            "UNKNOWN"
            if "UNKNOWN" in statuses
            else "BREACHED"
            if "BREACHED" in statuses
            else "WITHIN_LIMITS"
        )
        if document["risk_status"] != "WITHIN_LIMITS":
            document["analytical_state"] = "ANALYSIS_UNSAFE"
            if not blocked and not incomplete:
                document["assessment"] = "BLOCKED_BY_RISK_POLICY"
        document["warnings"].append("risk_gate_does_not_enforce_entries_sizing_or_intraday_limits")
    if shared_policy is not None:
        document["warnings"] = [
            "fixed_sleeves_" + warning
            if warning.startswith(
                ("no_portfolio_risk_", "no_position_limits_", "no_sector_caps_", "risk_gate_")
            )
            else warning
            for warning in document["warnings"]
        ]
        document["shared_order_quantity"] = shared_order_quantity
        document["shared_policy"] = asdict(shared_policy)
        simulations = [p["shared_portfolio"] for p in periods.values()]
        if any(sim is None or sim["status"] != "complete" for sim in simulations):
            document["assessment"] = "BLOCKED_BY_DATA_QUALITY"
            document["analytical_state"] = "ANALYSIS_UNSAFE"
        elif any(sim["breaches"] for sim in simulations):
            document["analytical_state"] = "ANALYSIS_UNSAFE"
            if not blocked and not incomplete:
                document["assessment"] = "BLOCKED_BY_RISK_POLICY"
    payload = canonical_json(document)
    if len(payload) > MAX_REPORT_BYTES:
        raise ValueError("portfolio report size limit")
    ref = retain_verified(payload, artifacts)
    return repository.save_run(CompletedRun(uuid4(), attempt_id, identities, ref))
