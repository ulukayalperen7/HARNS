"""Retained technical Strategy A SMA pilot with independent chronological windows."""

from dataclasses import asdict, dataclass, replace
from datetime import date, timedelta
from decimal import (
    ROUND_HALF_EVEN,
    Context,
    DivisionByZero,
    InvalidOperation,
    Overflow,
    Underflow,
    localcontext,
)
from uuid import UUID, uuid4

from harns.analytics.backtest import run_buy_and_hold, run_daily_backtest
from harns.analytics.trend import TrendConfig, calculate_trend_indicators
from harns.application.price_research import PriceResearchInput, load_price_research
from harns.application.research import CompletedRun, ResearchRepository
from harns.application.snapshots import ArtifactStore, canonical_json
from harns.application.verification import retain_verified
from harns.domain.calendar import CalendarCoverageError, MarketCalendar
from harns.domain.reference import calendar_date
from harns.domain.strategies import CloseSignal, DailyBacktestConfig


@dataclass(frozen=True)
class SmaBacktestConfig:
    execution: DailyBacktestConfig
    split_on: date
    fast_period: int
    slow_period: int

    def __post_init__(self) -> None:
        calendar_date(self.split_on)
        if not self.execution.start < self.split_on <= self.execution.as_of:
            raise ValueError("split_on must follow start and not follow as_of")
        if (
            type(self.fast_period) is not int
            or type(self.slow_period) is not int
            or not 0 < self.fast_period < self.slow_period
        ):
            raise ValueError("SMA periods must be positive integers with fast smaller than slow")


def _signals(
    inputs: PriceResearchInput,
    execution: DailyBacktestConfig,
    config: SmaBacktestConfig,
) -> tuple[dict[date, CloseSignal], int]:
    points = calculate_trend_indicators(
        {bar.session_date: bar for bar in inputs.bars},
        inputs.sessions,
        execution.as_of,
        TrendConfig(sma_periods=(config.fast_period, config.slow_period)),
    )
    signals = {}
    ready_comparisons = 0
    previous = None
    for point in points:
        fast, slow = (item.value for item in point.sma)
        if point.missing_bar or fast is None or slow is None:
            previous = None
            continue
        if previous is not None and point.session_date >= execution.start:
            ready_comparisons += 1
            previous_fast, previous_slow = previous
            if fast > slow and previous_fast <= previous_slow:
                signals[point.session_date] = CloseSignal(enter=True)
            elif fast < slow and previous_fast >= previous_slow:
                signals[point.session_date] = CloseSignal(exit=True)
        previous = fast, slow
    return signals, ready_comparisons


def run_sma_backtest(
    attempt_id: UUID,
    snapshot_id: UUID,
    config: SmaBacktestConfig,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    *,
    calendar: MarketCalendar,
    descriptive: bool = False,
) -> CompletedRun:
    """Store a declared experimental strategy, without upgrading source eligibility."""
    context = Context(
        prec=28,
        rounding=ROUND_HALF_EVEN,
        Emin=-999999,
        Emax=999999,
        capitals=1,
        clamp=0,
        flags=[],
        traps=[InvalidOperation, DivisionByZero, Overflow, Underflow],
    )
    with localcontext(context):
        windows = {
            "full": config.execution,
            "research": replace(config.execution, as_of=config.split_on - timedelta(days=1)),
            "out_of_sample": replace(config.execution, start=config.split_on),
        }
        for execution in windows.values():
            if not calendar.coverage.contains(execution.start) or not calendar.coverage.contains(
                execution.as_of
            ):
                raise CalendarCoverageError("backtest dates outside calendar coverage")
            if not calendar.sessions(execution.start, execution.as_of + timedelta(days=1)):
                raise ValueError("each partition must contain scheduled sessions")
        periods: dict[str, dict[str, object]] = {}
        all_complete = True
        any_executed = False
        blocked_reasons: list[str] = []
        warnings: list[str] = []
        full_inputs: PriceResearchInput | None = None
        for name, execution in windows.items():
            inputs = load_price_research(
                snapshot_id,
                execution.start,
                execution.as_of,
                artifacts,
                repository,
                calendar=calendar,
                descriptive=descriptive,
            )
            if name == "full":
                full_inputs = inputs
            blocked = list(inputs.blocked)
            if inputs.source_quality.get("price_unit") != "quote-per-share":
                blocked.append("requires_quote_per_share_prices")
            strategy = benchmark = None
            benchmark_return_difference = None
            signals: dict[date, CloseSignal] = {}
            if not blocked:
                signals, ready_comparisons = _signals(inputs, execution, config)
                if ready_comparisons == 0:
                    blocked.append("no_ready_sma_comparison_in_window")
            if not blocked:
                bars = {bar.session_date: bar for bar in inputs.bars}
                strategy_result = run_daily_backtest(bars, signals, inputs.sessions, execution)
                benchmark_result = run_buy_and_hold(
                    bars, inputs.sessions, replace(execution, stop_loss_fraction=None)
                )
                strategy, benchmark = asdict(strategy_result), asdict(benchmark_result)
                if (
                    strategy_result.total_return is not None
                    and benchmark_result.total_return is not None
                ):
                    benchmark_return_difference = (
                        strategy_result.total_return - benchmark_result.total_return
                    )
                any_executed = True
                if strategy_result.status != "complete" or benchmark_result.status != "complete":
                    blocked.append("missing_execution_sessions")
                warnings.extend(strategy_result.warnings)
            if blocked:
                all_complete = False
            blocked_reasons.extend(blocked)
            warnings.extend(inputs.warnings)
            periods[name] = {
                "start": execution.start,
                "as_of": execution.as_of,
                "strategy": strategy,
                "benchmark": benchmark,
                "benchmark_return_difference": benchmark_return_difference,
                "signals": [
                    {"session_date": day, **asdict(signal)} for day, signal in signals.items()
                ],
                "signal_count": len(signals) if strategy is not None else None,
                "blocked_reasons": blocked,
                "calendar_coverage": inputs.coverage,
                "quality_diagnostics": [asdict(item) for item in inputs.diagnostics],
                "source_quality": inputs.source_quality,
                "warnings": list(inputs.warnings),
            }
        assert full_inputs is not None
        parameters = asdict(config)
        config_ref = retain_verified(canonical_json(parameters), artifacts)
        calendar_ref = retain_verified(canonical_json(calendar.to_dict()), artifacts)
        stages = ["QUESTION_VALIDATED", "SNAPSHOTS_LOADED", "DATA_QUALITY_CHECKED"]
        if any_executed:
            stages.extend(("ANALYSIS_EXECUTED", "HISTORICAL_EVALUATION_EXECUTED"))
        stages.extend(("EVIDENCE_ASSEMBLED", "RISK_REVIEWED", "CLOSED"))
        report: dict[str, object] = {
            "workflow": "sma_strategy_backtest",
            "workflow_version": "1",
            "strategy": "technical_strategy_a_sma_crossover_pilot",
            "strategy_version": "1",
            "engine_version": "1",
            "formula_version": "sma_arithmetic_mean_strict_crossover_1",
            "trend_version": "1",
            "decimal_precision": 28,
            "mode": "descriptive_latest_vintage" if descriptive else "strict",
            "snapshot_ids": [str(snapshot_id)],
            "snapshot": {
                "snapshot_id": str(snapshot_id),
                "fingerprint": full_inputs.snapshot.fingerprint,
                "prices": asdict(full_inputs.snapshot.prices)
                if full_inputs.snapshot.prices
                else None,
            },
            "symbol": full_inputs.snapshot.symbol,
            "capital_currency": full_inputs.source_quality.get("currency"),
            "parameters": parameters,
            "config_artifact": asdict(config_ref),
            "session_policy": "official_annual_scheduled_sessions",
            "availability_policy": (
                "session_dates_through_as_of_no_intraday_availability_certification"
            ),
            "calendar": {
                "calendar_id": calendar.calendar_id,
                "digest": calendar.digest,
                "artifact": asdict(calendar_ref),
            },
            "return_unit": "fraction",
            "cost_policy": "net_of_executed_costs",
            "terminal_policy": "final_close_mark_without_unexecuted_exit_fees",
            "out_of_sample_policy": "chronological_out_of_sample_evaluation",
            "partition_policy": "independent_flat_equal_initial_capital_with_archived_warmup",
            "benchmark_policy": "precommitted_first_scheduled_open_buy_and_hold_without_stops",
            "strategy_responsibilities": {
                "input_data": "pinned_daily_close_prices_and_independent_session_calendar",
                "signal": (
                    "strict_fast_sma_cross_above_entry_cross_below_exit_previous_equality_allowed"
                ),
                "filters": (
                    "quality_gated_ready_consecutive_averages_technical_only_strategy_a_pilot"
                ),
                "entry": "next_scheduled_open_affordable_integer_units_including_entry_commission",
                "initial_risk_boundary": (
                    "explicit_optional_fixed_stop_from_slipped_entry_price_gap_at_open"
                ),
                "open_trade_management": (
                    "single_long_unlevered_position_no_pyramiding_or_cash_interest"
                ),
                "exit": "next_open_crossdown_or_conservative_stop_no_terminal_liquidation",
                "performance_measurement": (
                    "daily_close_equity_net_price_return_drawdown_"
                    "closed_trade_win_rate_same_policy_benchmark"
                ),
            },
            "periods": periods,
            "assessment": "INCONCLUSIVE" if all_complete else "BLOCKED_BY_DATA_QUALITY",
            "analytical_state": "INVESTIGATE" if all_complete else "ANALYSIS_UNSAFE",
            "blocked_reasons": list(dict.fromkeys(blocked_reasons)),
            "stages": stages,
            "warnings": list(
                dict.fromkeys(
                    [
                        *warnings,
                        "experimental_strategy_a_pilot_not_instructor_mandated_or_universal_c7_rule",
                        "price_only_no_sector_issuer_macro_or_context_confirmation",
                        "source_availability_eligibility_tradability_and_corporate_actions_unverified",
                        "independent_windows_do_not_establish_oos_statistical_significance",
                        "not_certified_untouched_holdout",
                        "not_a_recommendation_or_course_backtest_completion",
                    ]
                )
            ),
            "skipped_stages": {
                "AI_EXPLANATION": "deterministic_slice",
                "HUMAN_REVIEW": "not_implemented",
            },
        }
        if not any_executed:
            report["measurements"] = None
        ref = retain_verified(canonical_json(report), artifacts)
        return repository.save_run(CompletedRun(uuid4(), attempt_id, (snapshot_id,), ref))
