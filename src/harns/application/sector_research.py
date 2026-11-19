"""Retained Strategy B entry admission over a reproduced technical Strategy A run."""

from dataclasses import asdict, dataclass, replace
from datetime import date
from decimal import (
    ROUND_HALF_EVEN,
    Context,
    DecimalException,
    DivisionByZero,
    InvalidOperation,
    Overflow,
    Underflow,
    localcontext,
)
from uuid import UUID, uuid4

from harns.analytics.backtest import run_daily_backtest
from harns.analytics.sector_filter import SectorEntryConfig, evaluate_sector_entries
from harns.application.backtest_verification import load_sma_backtest
from harns.application.course_cohort import load_course_cohort
from harns.application.price_research import PriceResearchInput, load_price_research
from harns.application.research import CompletedRun, ResearchRepository
from harns.application.snapshots import ArtifactRef, ArtifactStore, SnapshotManifest, canonical_json
from harns.application.verification import (
    RetainedArtifacts,
    artifact_ref,
    require_decimal,
    require_fields,
    require_string,
    retain_verified,
)
from harns.domain.calendar import MarketCalendar
from harns.domain.reference import identifier
from harns.domain.strategies import CloseSignal


@dataclass(frozen=True)
class PeerBinding:
    code: str
    snapshot_id: UUID

    def __post_init__(self) -> None:
        if not isinstance(self.code, str) or not self.code:
            raise ValueError("peer code must be a nonempty course code")
        identifier(self.snapshot_id)


@dataclass(frozen=True)
class SectorBacktestConfig:
    cohort_ref: ArtifactRef
    target_code: str
    peers: tuple[PeerBinding, ...]
    entry: SectorEntryConfig

    def __post_init__(self) -> None:
        if not isinstance(self.cohort_ref, ArtifactRef):
            raise ValueError("cohort_ref must be an artifact reference")
        artifact_ref(asdict(self.cohort_ref))
        if not isinstance(self.target_code, str) or not self.target_code:
            raise ValueError("target_code must be a nonempty course code")
        if not isinstance(self.peers, tuple) or any(
            not isinstance(peer, PeerBinding) for peer in self.peers
        ):
            raise ValueError("peers must be an immutable tuple of PeerBinding values")
        if len({peer.code for peer in self.peers}) != len(self.peers) or len(
            {peer.snapshot_id for peer in self.peers}
        ) != len(self.peers):
            raise ValueError("duplicate peer codes or snapshot identities")
        if any(peer.code == self.target_code for peer in self.peers):
            raise ValueError("target must not be its own peer")
        if not isinstance(self.entry, SectorEntryConfig):
            raise ValueError("entry requires SectorEntryConfig")
        object.__setattr__(self, "peers", tuple(sorted(self.peers, key=lambda peer: peer.code)))


def _snapshot(snapshot: SnapshotManifest) -> dict[str, object]:
    return {
        "snapshot_id": str(snapshot.snapshot_id),
        "symbol": snapshot.symbol,
        "instrument_id": str(snapshot.instrument_id),
        "fingerprint": snapshot.fingerprint,
        "prices": asdict(snapshot.prices) if snapshot.prices else None,
    }


def _quality(inputs: PriceResearchInput) -> dict[str, object]:
    return {
        "calendar_coverage": inputs.coverage,
        "quality_diagnostics": [asdict(item) for item in inputs.diagnostics],
        "source_quality": inputs.source_quality,
        "blocked_reasons": list(inputs.blocked),
        "warnings": list(inputs.warnings),
    }


def _signals(value: object) -> dict[date, CloseSignal]:
    if not isinstance(value, list):
        raise ValueError("baseline signals must be a list")
    signals = {}
    for item in value:
        fields = require_fields(item, {"session_date", "enter", "exit"})
        day = date.fromisoformat(require_string(fields["session_date"]))
        if type(fields["enter"]) is not bool or type(fields["exit"]) is not bool:
            raise ValueError("baseline signal actions must be boolean")
        signals[day] = CloseSignal(fields["enter"], fields["exit"])
    return signals


def _summary(
    value: object, source: CompletedRun, period: str, field: str
) -> dict[str, object] | None:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ValueError("baseline measurements must be objects")
    result: dict[str, object] = {
        key: value.get(key)
        for key in (
            "status",
            "missing_sessions",
            "cash",
            "final_quantity",
            "final_equity",
            "total_return",
            "max_drawdown",
            "realized_pnl",
            "unrealized_pnl",
            "closed_trade_count",
            "win_rate",
        )
    }
    result["ledger_reference"] = {
        "run_id": str(source.run_id),
        "report": asdict(source.report),
        "period": period,
        "field": field,
    }
    return result


def run_sector_backtest(
    attempt_id: UUID,
    source_run_id: UUID,
    config: SectorBacktestConfig,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    *,
    calendar: MarketCalendar,
    descriptive: bool = False,
) -> CompletedRun:
    """Apply peer evidence to entries only; inherit all source execution policies."""
    identifier(attempt_id)
    identifier(source_run_id)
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
    try:
        with localcontext(context):
            return _run(
                attempt_id,
                source_run_id,
                config,
                artifacts,
                repository,
                calendar=calendar,
                descriptive=descriptive,
            )
    except (DecimalException, OverflowError) as error:
        raise ValueError("sector backtest exceeds supported decimal arithmetic range") from error


def _run(
    attempt_id: UUID,
    source_run_id: UUID,
    config: SectorBacktestConfig,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    *,
    calendar: MarketCalendar,
    descriptive: bool,
) -> CompletedRun:
    source, baseline, sma = load_sma_backtest(
        source_run_id, artifacts, repository, calendar=calendar, descriptive=descriptive
    )
    cohort = load_course_cohort(config.cohort_ref, RetainedArtifacts(artifacts))
    if cohort.start > sma.execution.start or cohort.as_of < sma.execution.as_of:
        raise ValueError("course configuration must cover the source study")
    expected = cohort.peer_codes(config.target_code)
    if set(expected) != {peer.code for peer in config.peers}:
        raise ValueError("bindings must exactly match the selected within-cohort peers")
    target = repository.get_snapshot(source.snapshot_ids[0])
    if target.symbol not in (config.target_code, config.target_code + ".IS"):
        raise ValueError("target snapshot symbol does not match the declared course alias")
    peer_snapshots = {peer.code: repository.get_snapshot(peer.snapshot_id) for peer in config.peers}
    if any(peer_snapshots[peer.code].snapshot_id != peer.snapshot_id for peer in config.peers):
        raise ValueError("peer snapshot identity differs from its explicit binding")
    selected = (target, *peer_snapshots.values())
    if len({snapshot.snapshot_id for snapshot in selected}) != len(selected) or len(
        {snapshot.instrument_id for snapshot in selected}
    ) != len(selected):
        raise ValueError("target and peers require distinct snapshot and instrument identities")
    for code, snapshot in peer_snapshots.items():
        if snapshot.symbol not in (code, code + ".IS"):
            raise ValueError("peer snapshot symbol does not match the declared course alias")
        artifacts.read(snapshot.capture)
    raw_periods = require_fields(baseline["periods"], {"full", "research", "out_of_sample"})
    periods: dict[str, object] = {}
    all_blocked: list[str] = []
    warnings: list[str] = []
    any_executed = False
    for name in ("full", "research", "out_of_sample"):
        raw = raw_periods[name]
        if not isinstance(raw, dict):
            raise ValueError("baseline period must be an object")
        start = date.fromisoformat(require_string(raw.get("start")))
        as_of = date.fromisoformat(require_string(raw.get("as_of")))
        execution = replace(sma.execution, start=start, as_of=as_of)
        inputs = load_price_research(
            target.snapshot_id,
            start,
            as_of,
            RetainedArtifacts(artifacts),
            repository,
            calendar=calendar,
            descriptive=descriptive,
        )
        peer_inputs = {
            code: load_price_research(
                snapshot.snapshot_id,
                start,
                as_of,
                RetainedArtifacts(artifacts),
                repository,
                calendar=calendar,
                descriptive=descriptive,
            )
            for code, snapshot in peer_snapshots.items()
        }
        source_blocked = raw.get("blocked_reasons")
        if not isinstance(source_blocked, list):
            raise ValueError("baseline blocked reasons must be a list")
        blocked = [*(require_string(reason) for reason in source_blocked), *inputs.blocked]
        if not descriptive and not cohort.point_in_time_eligible:
            blocked.append("course_historical_classification_unverified")
        if inputs.source_quality.get("price_unit") != "quote-per-share":
            blocked.append("requires_quote_per_share_prices")
        for code, peer_input in peer_inputs.items():
            blocked.extend(f"peer:{code}:{reason}" for reason in peer_input.blocked)
            if peer_input.source_quality.get("price_unit") != "quote-per-share":
                blocked.append(f"peer:{code}:requires_quote_per_share_prices")
            if any(
                peer_input.source_quality.get(field) != inputs.source_quality.get(field)
                for field in ("currency", "basis", "timezone", "venue", "interval")
            ):
                blocked.append(f"peer:{code}:incompatible_target_peer_semantics")
        technical_signals = _signals(raw.get("signals"))
        entry_days = tuple(day for day, signal in technical_signals.items() if signal.enter)
        filtered = {day: signal for day, signal in technical_signals.items() if signal.exit}
        decisions = None
        counts = None
        strategy = None
        difference = None
        period_warnings = [*inputs.warnings]
        for peer_input in peer_inputs.values():
            period_warnings.extend(peer_input.warnings)
        if not blocked:
            grid = frozenset(inputs.sessions)
            decisions = evaluate_sector_entries(
                {bar.session_date: bar.close for bar in inputs.bars},
                {
                    code: {
                        bar.session_date: bar.close
                        for bar in peer_input.bars
                        if bar.session_date in grid
                    }
                    for code, peer_input in peer_inputs.items()
                },
                inputs.sessions,
                entry_days,
                as_of,
                config.entry,
            )
            counts = {"technical": len(decisions), "pass": 0, "fail": 0, "unknown": 0}
            for decision in decisions:
                counts[decision.status] += 1
                period_warnings.extend(decision.warnings)
                if decision.status == "pass":
                    filtered[decision.session_date] = technical_signals[decision.session_date]
            if not expected:
                blocked.append("no_within_cohort_peer")
            elif decisions and all(decision.status == "unknown" for decision in decisions):
                blocked.append("required_entry_evidence_unavailable")
            else:
                if counts["unknown"]:
                    period_warnings.append("partial_unknown_entries_suppressed")
                result = run_daily_backtest(
                    {bar.session_date: bar for bar in inputs.bars},
                    filtered,
                    inputs.sessions,
                    execution,
                )
                strategy = asdict(result)
                any_executed = True
                period_warnings.extend(result.warnings)
                if result.status != "complete":
                    blocked.append("missing_execution_sessions")
                technical = raw.get("strategy")
                if (
                    result.total_return is not None
                    and isinstance(technical, dict)
                    and technical.get("total_return") is not None
                ):
                    difference = result.total_return - require_decimal(technical["total_return"])
        all_blocked.extend(blocked)
        warnings.extend(period_warnings)
        periods[name] = {
            "start": start,
            "as_of": as_of,
            "strategy": strategy,
            "technical_baseline": _summary(raw.get("strategy"), source, name, "strategy"),
            "buy_and_hold": _summary(raw.get("benchmark"), source, name, "benchmark"),
            "sector_minus_technical_return": difference,
            "entry_decisions": [asdict(decision) for decision in decisions]
            if decisions is not None
            else None,
            "entry_counts": counts,
            "filtered_signals": [
                {"session_date": day, **asdict(signal)} for day, signal in sorted(filtered.items())
            ],
            "target_quality": _quality(inputs),
            "peer_quality": {
                code: _quality(peer_input) for code, peer_input in peer_inputs.items()
            },
            "blocked_reasons": list(dict.fromkeys(blocked)),
            "warnings": list(dict.fromkeys(period_warnings)),
        }
    parameters = asdict(config)
    config_ref = retain_verified(canonical_json(parameters), artifacts)
    calendar_ref = retain_verified(canonical_json(calendar.to_dict()), artifacts)
    stages = ["QUESTION_VALIDATED", "SNAPSHOTS_LOADED", "DATA_QUALITY_CHECKED"]
    if any_executed:
        stages.extend(("ANALYSIS_EXECUTED", "HISTORICAL_EVALUATION_EXECUTED"))
    stages.extend(("EVIDENCE_ASSEMBLED", "RISK_REVIEWED", "CLOSED"))
    report = {
        "workflow": "sector_strategy_backtest",
        "workflow_version": "1",
        "strategy": "technical_plus_course_peer_strategy_b_pilot",
        "strategy_version": "1",
        "engine_version": baseline["engine_version"],
        "entry_filter_version": "1",
        "formula_version": "target_minus_peer_median_lag_with_positive_peer_strength_1",
        "decimal_precision": 28,
        "mode": baseline["mode"],
        "snapshot_ids": [str(snapshot.snapshot_id) for snapshot in selected],
        "source_run": source.to_dict(),
        "source_warnings": baseline["warnings"],
        "target_code": config.target_code,
        "target_snapshot": _snapshot(target),
        "peer_snapshots": [
            {"code": code, **_snapshot(snapshot)} for code, snapshot in peer_snapshots.items()
        ],
        "cohort_ref": asdict(config.cohort_ref),
        "cohort": cohort.to_dict(),
        "parameters": parameters,
        "config_artifact": asdict(config_ref),
        "inherited_execution": baseline["parameters"],
        "calendar": {
            "calendar_id": calendar.calendar_id,
            "digest": calendar.digest,
            "artifact": asdict(calendar_ref),
        },
        "capital_currency": baseline["capital_currency"],
        "return_unit": "fraction",
        "entry_policy": "pass_only_suppress_fail_and_unknown_preserve_all_technical_exits",
        "cost_policy": baseline["cost_policy"],
        "terminal_policy": baseline["terminal_policy"],
        "partition_policy": baseline["partition_policy"],
        "out_of_sample_policy": baseline["out_of_sample_policy"],
        "periods": periods,
        "assessment": "BLOCKED_BY_DATA_QUALITY" if all_blocked else "INCONCLUSIVE",
        "analytical_state": "ANALYSIS_UNSAFE" if all_blocked else "INVESTIGATE",
        "blocked_reasons": list(dict.fromkeys(all_blocked)),
        "stages": stages,
        "warnings": list(
            dict.fromkeys(
                [
                    *warnings,
                    "experimental_course_peer_strategy_b_not_universal_course_rule",
                    "historical_aliases_membership_and_classification_unverified",
                    "no_source_eligibility_actual_tradability_or_corporate_action_upgrade",
                    "within_cohort_peers_not_sector_wide_confirmation",
                    "not_certified_untouched_holdout_or_statistical_significance",
                    "not_a_recommendation_or_course_backtest_completion",
                ]
            )
        ),
        "skipped_stages": {
            "AI_EXPLANATION": "deterministic_slice",
            "HUMAN_REVIEW": "not_implemented",
        },
    }
    ref = retain_verified(canonical_json(report), artifacts)
    return repository.save_run(
        CompletedRun(uuid4(), attempt_id, tuple(snapshot.snapshot_id for snapshot in selected), ref)
    )
