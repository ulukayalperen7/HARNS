"""Separate metrics over exactly reproduced strategy ledgers and declared conventions."""

from dataclasses import asdict
from decimal import Decimal
from hashlib import sha256
from uuid import UUID, uuid4

from harns.analytics.arithmetic import financial_arithmetic
from harns.analytics.performance import (
    PerformanceConfig,
    PerformanceInput,
    PerformanceResult,
    measure_performance,
)
from harns.application.backtest_research import SmaBacktestConfig
from harns.application.backtest_verification import load_sma_backtest
from harns.application.fundamental_verification import load_fundamental_backtest
from harns.application.macro_verification import load_macro_backtest
from harns.application.research import CompletedRun, ResearchRepository
from harns.application.sector_verification import load_sector_backtest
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


def _benchmark_ledger(
    raw: dict[str, object],
    name: str,
    source: CompletedRun,
    sma: SmaBacktestConfig,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    calendar: MarketCalendar,
    descriptive: bool,
) -> tuple[object, dict[str, object] | None]:
    if "benchmark" in raw:
        return raw["benchmark"], {
            "run_id": str(source.run_id),
            "report": asdict(source.report),
            "period": name,
            "field": "benchmark",
        }
    summary = raw.get("buy_and_hold")
    if summary is None:
        return None, None
    if not isinstance(summary, dict):
        raise ValueError("benchmark summary object required")
    hint = require_fields(summary.get("ledger_reference"), {"run_id", "report", "period", "field"})
    if hint["period"] != name or hint["field"] != "benchmark":
        raise ValueError("benchmark ledger locator mismatch")
    pinned = artifact_ref(hint["report"])
    if pinned.size > 16 * 1024 * 1024:
        raise ValueError("benchmark report size limit")
    root, baseline, execution = load_sma_backtest(
        UUID(require_string(hint["run_id"])),
        artifacts,
        repository,
        calendar=calendar,
        descriptive=descriptive,
    )
    if root.report != pinned or execution != sma:
        raise ValueError("benchmark source/configuration mismatch")
    periods = require_fields(baseline["periods"], {"full", "research", "out_of_sample"})
    period = periods[name]
    if not isinstance(period, dict) or (period.get("start"), period.get("as_of")) != (
        raw.get("start"),
        raw.get("as_of"),
    ):
        raise ValueError("benchmark period mismatch")
    return period.get("benchmark"), hint


def _measure(raw: object, initial: Decimal, config: PerformanceConfig) -> PerformanceResult | None:
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ValueError("backtest ledger must be an object")
    if raw.get("status") != "complete":
        return None
    equity, trades, fills = raw.get("equity"), raw.get("trades"), raw.get("fills")
    if not all(isinstance(rows, list) for rows in (equity, trades, fills)):
        raise ValueError("complete backtest ledger vectors required")
    assert isinstance(equity, list) and isinstance(trades, list) and isinstance(fills, list)
    quantities = []
    marks = []
    for row in equity:
        fields = require_fields(row, {"session_date", "cash", "quantity", "close", "equity"})
        quantity = fields["quantity"]
        if type(quantity) is not int:
            raise ValueError("integer closing quantity required")
        quantities.append(quantity)
        marks.append(require_decimal(fields["equity"]))
    pnls, returns, commissions = [], [], []
    for raw_trade in trades:
        trade = require_fields(raw_trade, {"entry", "exit", "pnl", "return_fraction"})
        pnls.append(require_decimal(trade["pnl"]))
        returns.append(require_decimal(trade["return_fraction"]))
    for fill in fills:
        if not isinstance(fill, dict):
            raise ValueError("fill object required")
        commissions.append(require_decimal(fill.get("commission")))
    return measure_performance(
        PerformanceInput(
            initial,
            tuple(marks),
            tuple(quantities),
            tuple(pnls),
            tuple(returns),
            tuple(commissions),
        ),
        config,
    )


def run_performance(
    attempt_id: UUID,
    source_run_id: UUID,
    config: PerformanceConfig,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    *,
    calendar: MarketCalendar,
    descriptive: bool = False,
) -> CompletedRun:
    source = repository.get_run(source_run_id)
    ref = artifact_ref(asdict(source.report))
    if ref.size > 16 * 1024 * 1024:
        raise ValueError("performance source report size limit")
    payload = artifacts.read(ref)
    if len(payload) != ref.size or sha256(payload).hexdigest() != ref.digest:
        raise ValueError("performance source integrity mismatch")
    candidate = read_json(payload)
    if not isinstance(candidate, dict):
        raise ValueError("performance source report must be an object")
    workflow = candidate.get("workflow")
    if workflow == "sma_strategy_backtest":
        source, report, sma = load_sma_backtest(
            source_run_id, artifacts, repository, calendar=calendar, descriptive=descriptive
        )
    elif workflow == "sector_strategy_backtest":
        source, report, sma = load_sector_backtest(
            source_run_id, artifacts, repository, calendar=calendar, descriptive=descriptive
        )
    elif workflow == "fundamental_strategy_backtest":
        source, report, sma, _ = load_fundamental_backtest(
            source_run_id, artifacts, repository, calendar=calendar, descriptive=descriptive
        )
    elif workflow == "macro_strategy_backtest":
        source, report, sma = load_macro_backtest(
            source_run_id, artifacts, repository, calendar=calendar, descriptive=descriptive
        )
    else:
        raise ValueError("unsupported performance source workflow")
    raw_periods = require_fields(report.get("periods"), {"full", "research", "out_of_sample"})
    periods: dict[str, object] = {}
    for name, raw in raw_periods.items():
        if not isinstance(raw, dict):
            raise ValueError("source period object required")
        blocked = raw.get("blocked_reasons")
        strategy = (
            _measure(raw.get("strategy"), sma.execution.initial_cash, config)
            if not blocked
            else None
        )
        benchmark_ledger, benchmark_ref = _benchmark_ledger(
            raw, name, source, sma, artifacts, repository, calendar, descriptive
        )
        benchmark = _measure(benchmark_ledger, sma.execution.initial_cash, config)
        with financial_arithmetic():
            difference = (
                strategy.total_return - benchmark.total_return
                if strategy is not None and benchmark is not None
                else None
            )
        periods[name] = {
            "start": raw.get("start"),
            "as_of": raw.get("as_of"),
            "strategy": asdict(strategy) if strategy is not None else None,
            "buy_and_hold": asdict(benchmark) if benchmark is not None else None,
            "benchmark_ledger_reference": benchmark_ref,
            "strategy_minus_buy_and_hold_return": difference,
            "benchmark_unavailable_reason": None
            if benchmark is not None
            else "full_benchmark_ledger_not_available_in_source_period",
            "blocked_reasons": blocked,
        }
    config_ref = retain_verified(canonical_json(asdict(config)), artifacts)
    document = {
        "workflow": "reproduced_strategy_performance",
        "workflow_version": "1",
        "calculation_version": "1",
        "decimal_precision": 28,
        "source_run": source.to_dict(),
        "source_strategy": report["strategy"],
        "snapshot_ids": list(map(str, source.snapshot_ids)),
        "mode": report["mode"],
        "parameters": asdict(config),
        "config_artifact": asdict(config_ref),
        "calendar": report["calendar"],
        "capital_currency": report["capital_currency"],
        "initial_cash": sma.execution.initial_cash,
        "cost_policy": report["cost_policy"],
        "terminal_policy": report["terminal_policy"],
        "partition_policy": report["partition_policy"],
        "periods": periods,
        "assessment": report["assessment"],
        "analytical_state": report["analytical_state"],
        "point_in_time_eligible": False,
        "blocked_reasons": report["blocked_reasons"],
        "return_unit": "fraction",
        "volatility_denominator": "sample_n_minus_one",
        "annualization_policy": (
            "explicit_session_count_square_root_reference_not_serial_dependence_corrected"
        ),
        "reference_policy": (
            "explicit_constant_per_session_not_earned_cash_interest_or_automatic_policy_rate"
        ),
        "source_warnings": report["warnings"],
    }
    payload = canonical_json(document)
    if len(payload) > 16 * 1024 * 1024:
        raise ValueError("performance report size limit")
    result_ref = retain_verified(payload, artifacts)
    return repository.save_run(CompletedRun(uuid4(), attempt_id, source.snapshot_ids, result_ref))
