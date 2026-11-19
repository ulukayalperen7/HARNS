"""Stored Strategy D with exact per-decision macro bundles and inherited C execution."""

from dataclasses import asdict, dataclass, replace
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from harns.analytics.arithmetic import financial_arithmetic
from harns.analytics.backtest import run_daily_backtest
from harns.analytics.macro_filter import (
    MacroEntryConfig,
    MacroEntryDecision,
    MacroEntryEvidence,
    evaluate_macro_entry,
)
from harns.application.fundamental_research import _close
from harns.application.fundamental_verification import load_fundamental_backtest
from harns.application.macro_bundle import load_macro_bundle
from harns.application.price_research import load_price_research
from harns.application.research import CompletedRun, ResearchRepository
from harns.application.sector_research import _signals, _summary
from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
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
from harns.domain.reference import calendar_date, identifier


@dataclass(frozen=True)
class MacroBundleBinding:
    session_date: date
    bundle_ref: ArtifactRef

    def __post_init__(self) -> None:
        calendar_date(self.session_date)
        artifact_ref(asdict(self.bundle_ref))
        if self.bundle_ref.size > 16 * 1024 * 1024:
            raise ValueError("macro bundle size limit")


@dataclass(frozen=True)
class MacroBacktestConfig:
    entry: MacroEntryConfig
    bundles: tuple[MacroBundleBinding, ...]

    def __post_init__(self) -> None:
        if (
            not isinstance(self.entry, MacroEntryConfig)
            or not isinstance(self.bundles, tuple)
            or any(not isinstance(item, MacroBundleBinding) for item in self.bundles)
        ):
            raise ValueError("macro backtest requires typed immutable configuration")
        if len({item.session_date for item in self.bundles}) != len(self.bundles):
            raise ValueError("duplicate macro decision date")
        object.__setattr__(
            self, "bundles", tuple(sorted(self.bundles, key=lambda item: item.session_date))
        )


def _number(bundle: dict[str, Any], component: str, field: str) -> Decimal | None:
    row = bundle["components"][component]
    return require_decimal(row["value"][field]) if row["status"] == "available" else None


def run_macro_backtest(
    attempt_id: UUID,
    source_run_id: UUID,
    config: MacroBacktestConfig,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    *,
    calendar: MarketCalendar,
    descriptive: bool = False,
) -> CompletedRun:
    identifier(attempt_id)
    identifier(source_run_id)
    try:
        with financial_arithmetic():
            return _run(
                attempt_id,
                source_run_id,
                config,
                artifacts,
                repository,
                calendar=calendar,
                descriptive=descriptive,
            )
    except OverflowError as error:
        raise ValueError("macro backtest timestamp exceeds supported date range") from error


def _run(
    attempt_id: UUID,
    source_run_id: UUID,
    config: MacroBacktestConfig,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    *,
    calendar: MarketCalendar,
    descriptive: bool,
) -> CompletedRun:
    source, baseline, sma, fundamental = load_fundamental_backtest(
        source_run_id, artifacts, repository, calendar=calendar, descriptive=descriptive
    )
    grid = set(calendar.sessions(sma.execution.start, sma.execution.as_of + timedelta(days=1)))
    bound: dict[date, tuple[ArtifactRef, dict[str, Any]]] = {}
    common_policy = None
    for binding in config.bundles:
        if binding.session_date not in grid:
            raise ValueError("macro binding date must be a selected scheduled session")
        if fundamental.assumed_full_close_time is None:
            raise ValueError("macro bindings require inherited decision close clocks")
        bundle = load_macro_bundle(binding.bundle_ref, RetainedArtifacts(artifacts))
        expected_mode = "descriptive_assumed_latest_vintage" if descriptive else "strict"
        if bundle["mode"] != expected_mode:
            raise ValueError("macro bundle mode must match source mode")
        params = bundle["parameters"]
        if datetime.fromisoformat(params["as_of"]) != _close(
            binding.session_date, fundamental, calendar
        ):
            raise ValueError("macro bundle cutoff must equal the inherited decision close")
        if date.fromisoformat(params["start"]) > sma.execution.start:
            raise ValueError("macro evidence window must cover study start")
        policies: list[object] = []
        for role, fields in (
            ("fx", ("assumed_fixing_time",)),
            ("policy", ("assumed_effective_time",)),
            ("inflation", ("max_age_days",)),
        ):
            ref = artifact_ref(bundle["source_contexts"][role])
            packet = read_json(artifacts.read(ref))
            if not isinstance(packet, dict) or not isinstance(packet.get("parameters"), dict):
                raise ValueError("invalid macro source policy")
            policies.extend(packet["parameters"][name] for name in fields)
        signature = (params["start"], params["max_fx_age_days"], *policies)
        if common_policy is not None and common_policy != signature:
            raise ValueError(
                "macro source time/window/age policies must match across decision dates"
            )
        common_policy = signature
        bound[binding.session_date] = (binding.bundle_ref, bundle)

    def decision(day: date) -> dict[str, object]:
        at = _close(day, fundamental, calendar)
        item = bound.get(day)
        if item is None:
            result = MacroEntryDecision(at, "unknown", "macro_bundle_binding_unavailable")
            ref = None
        else:
            ref, bundle = item
            evidence = MacroEntryEvidence(
                at,
                _number(bundle, "USD_TRY", "buying_per_unit"),
                _number(bundle, "USD_TRY", "selling_per_unit"),
                _number(bundle, "EUR_TRY", "buying_per_unit"),
                _number(bundle, "EUR_TRY", "selling_per_unit"),
                _number(bundle, "cbrt_one_week_repo", "lower_percent"),
                _number(bundle, "fed_target_range", "upper_percent"),
                _number(bundle, "CPI", "year_to_year_percent"),
            )
            result = evaluate_macro_entry(evidence, config.entry, descriptive=descriptive)
        return {
            "session_date": day,
            "bundle_ref": asdict(ref) if ref else None,
            "decision": asdict(result),
        }

    raw_periods = require_fields(baseline["periods"], {"full", "research", "out_of_sample"})
    periods: dict[str, object] = {}
    all_blocked = []
    any_executed = False
    for name in ("full", "research", "out_of_sample"):
        raw = raw_periods[name]
        if not isinstance(raw, dict):
            raise ValueError("fundamental period must be an object")
        start, as_of = (
            date.fromisoformat(require_string(raw.get("start"))),
            date.fromisoformat(require_string(raw.get("as_of"))),
        )
        inputs = load_price_research(
            source.snapshot_ids[0],
            start,
            as_of,
            RetainedArtifacts(artifacts),
            repository,
            calendar=calendar,
            descriptive=descriptive,
        )
        reasons = raw.get("blocked_reasons")
        if not isinstance(reasons, list):
            raise ValueError("fundamental blocked reasons must be a list")
        blocked = [*(require_string(item) for item in reasons), *inputs.blocked]
        if not descriptive:
            blocked.append("historical_macro_eligibility_unverified")
        if fundamental.assumed_full_close_time is None:
            blocked.append("macro_decision_close_clock_unavailable")
        signals = _signals(raw.get("filtered_signals"))
        entries = tuple(sorted(day for day, signal in signals.items() if signal.enter))
        filtered = {day: signal for day, signal in signals.items() if signal.exit}
        decisions = None
        readiness = None
        counts = None
        strategy = None
        difference = None
        if not blocked:
            decisions = [decision(day) for day in entries]
            counts = {"fundamental": len(decisions), "pass": 0, "fail": 0, "unknown": 0}
            for day, item in zip(entries, decisions, strict=True):
                result = item["decision"]
                assert isinstance(result, dict)
                status = require_string(result["status"])
                counts[status] += 1
                if status == "pass":
                    filtered[day] = signals[day]
            if counts["unknown"]:
                blocked.append("required_macro_entry_evidence_unavailable")
            if not entries:
                readiness = decision(max(day for day in inputs.sessions if start <= day <= as_of))
                result = readiness["decision"]
                assert isinstance(result, dict)
                if result["status"] == "unknown":
                    blocked.append("no_entry_macro_readiness_unavailable")
            if not blocked:
                result_backtest = run_daily_backtest(
                    {bar.session_date: bar for bar in inputs.bars},
                    filtered,
                    inputs.sessions,
                    replace(sma.execution, start=start, as_of=as_of),
                )
                strategy = asdict(result_backtest)
                any_executed = True
                if result_backtest.status != "complete":
                    blocked.append("missing_execution_sessions")
                source_strategy = raw.get("strategy")
                if (
                    result_backtest.total_return is not None
                    and isinstance(source_strategy, dict)
                    and source_strategy.get("total_return") is not None
                ):
                    difference = result_backtest.total_return - require_decimal(
                        source_strategy["total_return"]
                    )
        periods[name] = {
            "start": start,
            "as_of": as_of,
            "strategy": strategy,
            "fundamental_baseline": _summary(raw.get("strategy"), source, name, "strategy"),
            "sector_baseline": raw.get("sector_baseline"),
            "technical_baseline": raw.get("technical_baseline"),
            "buy_and_hold": raw.get("buy_and_hold"),
            "macro_minus_fundamental_return": difference,
            "entry_counts": counts,
            "entry_decisions": decisions,
            "no_entry_readiness": readiness,
            "filtered_signals": [
                {"session_date": day, **asdict(signal)} for day, signal in sorted(filtered.items())
            ],
            "blocked_reasons": list(dict.fromkeys(blocked)),
            "warnings": list(inputs.warnings),
        }
        all_blocked.extend(blocked)
    parameters = asdict(config)
    config_ref = retain_verified(canonical_json(parameters), artifacts)
    calendar_ref = retain_verified(canonical_json(calendar.to_dict()), artifacts)
    report = {
        "workflow": "macro_strategy_backtest",
        "workflow_version": "1",
        "strategy_version": "1",
        "strategy": "technical_sector_fundamental_macro_strategy_d_pilot",
        "formula_version": "indicative_spread_policy_inflation_ceilings_1",
        "engine_version": baseline["engine_version"],
        "decimal_precision": 28,
        "mode": baseline["mode"],
        "source_run": source.to_dict(),
        "snapshot_ids": list(map(str, source.snapshot_ids)),
        "parameters": parameters,
        "config_artifact": asdict(config_ref),
        "macro_source_policy": common_policy,
        "inherited_execution": baseline["inherited_execution"],
        "inherited_decision_clocks": {
            "full": fundamental.assumed_full_close_time.isoformat()
            if fundamental.assumed_full_close_time
            else None,
            "half": fundamental.assumed_half_close_time.isoformat()
            if fundamental.assumed_half_close_time
            else None,
        },
        "calendar": {
            "calendar_id": calendar.calendar_id,
            "digest": calendar.digest,
            "artifact": asdict(calendar_ref),
        },
        "capital_currency": baseline["capital_currency"],
        "cost_policy": baseline["cost_policy"],
        "terminal_policy": baseline["terminal_policy"],
        "partition_policy": baseline["partition_policy"],
        "out_of_sample_policy": baseline["out_of_sample_policy"],
        "point_in_time_eligible": False,
        "entry_policy": "pass_only_any_required_unknown_blocks_preserve_c_exits",
        "periods": periods,
        "blocked_reasons": list(dict.fromkeys(all_blocked)),
        "assessment": "BLOCKED_BY_DATA_QUALITY" if all_blocked else "INCONCLUSIVE",
        "analytical_state": "ANALYSIS_UNSAFE" if all_blocked else "INVESTIGATE",
        "stages": ["QUESTION_VALIDATED", "SNAPSHOTS_LOADED", "DATA_QUALITY_CHECKED"]
        + (["ANALYSIS_EXECUTED", "HISTORICAL_EVALUATION_EXECUTED"] if any_executed else [])
        + ["EVIDENCE_ASSEMBLED", "RISK_REVIEWED", "CLOSED"],
        "source_warnings": baseline["warnings"],
        "warnings": [
            "macro_ceilings_are_explicit_unoptimized_experimental_rules",
            "indicative_fx_spreads_are_not_broker_costs_or_stock_forecasts",
            "source_availability_vintages_and_historical_eligibility_unverified",
            "no_causal_claim_investment_advice_or_full_course_completion",
        ],
        "skipped_stages": {
            "AI_EXPLANATION": "deterministic_slice",
            "HUMAN_REVIEW": "not_implemented",
        },
    }
    ref = retain_verified(canonical_json(report), artifacts)
    return repository.save_run(CompletedRun(uuid4(), attempt_id, source.snapshot_ids, ref))
