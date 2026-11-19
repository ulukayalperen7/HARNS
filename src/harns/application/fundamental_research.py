"""Stored Strategy C with explicit temporal issuer bindings over reproduced B evidence."""

from dataclasses import asdict, dataclass, replace
from datetime import UTC, date, datetime, time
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
from zoneinfo import ZoneInfo

from harns.analytics.backtest import run_daily_backtest
from harns.analytics.fundamental_filter import (
    FundamentalEntryConfig,
    FundamentalRelease,
    evaluate_fundamental_entries,
)
from harns.application.issuer_transcription import load_issuer_transcription, parse_issuer_measure
from harns.application.price_research import load_price_research
from harns.application.research import CompletedRun, ResearchRepository
from harns.application.sector_research import _signals, _summary
from harns.application.sector_verification import load_sector_backtest
from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.application.verification import (
    RetainedArtifacts,
    artifact_ref,
    require_decimal,
    require_fields,
    require_string,
    retain_verified,
)
from harns.domain.calendar import MarketCalendar
from harns.domain.reference import identifier, instant, text


@dataclass(frozen=True)
class IssuerReleaseBinding:
    release_id: str
    manifest: ArtifactRef
    assumed_available_at: datetime | None

    def __post_init__(self) -> None:
        text(self.release_id, "release_id")
        artifact_ref(asdict(self.manifest))
        if self.manifest.size > 65536:
            raise ValueError("issuer import manifest exceeds supported size")
        if self.assumed_available_at is not None:
            instant(self.assumed_available_at)


@dataclass(frozen=True)
class FundamentalBacktestConfig:
    entry: FundamentalEntryConfig
    releases: tuple[IssuerReleaseBinding, ...]
    assumed_full_close_time: time | None
    assumed_half_close_time: time | None

    def __post_init__(self) -> None:
        if (
            not isinstance(self.entry, FundamentalEntryConfig)
            or not isinstance(self.releases, tuple)
            or any(not isinstance(item, IssuerReleaseBinding) for item in self.releases)
        ):
            raise ValueError("fundamental configuration requires typed immutable bindings")
        if len({item.release_id for item in self.releases}) != len(self.releases):
            raise ValueError("duplicate issuer release binding")
        object.__setattr__(
            self, "releases", tuple(sorted(self.releases, key=lambda item: item.release_id))
        )
        clocks = (self.assumed_full_close_time, self.assumed_half_close_time)
        if any(clock is None for clock in clocks) and not all(clock is None for clock in clocks):
            raise ValueError("supply both assumed close clocks or neither")
        for clock in clocks:
            if clock is not None and (type(clock) is not time or clock.tzinfo is not None):
                raise ValueError("assumed close clocks require naive times")
        if all(clock is not None for clock in clocks):
            assert (
                self.assumed_half_close_time is not None
                and self.assumed_full_close_time is not None
            )
            if self.assumed_half_close_time >= self.assumed_full_close_time:
                raise ValueError("half-session close must precede full-session close")


def _close(day: date, config: FundamentalBacktestConfig, calendar: MarketCalendar) -> datetime:
    clock = (
        config.assumed_half_close_time
        if calendar.is_half_day(day)
        else config.assumed_full_close_time
    )
    assert clock is not None
    zone = ZoneInfo(calendar.timezone)
    wall = datetime.combine(day, clock)
    first = wall.replace(tzinfo=zone, fold=0)
    if (
        first.utcoffset() != wall.replace(tzinfo=zone, fold=1).utcoffset()
        or first.astimezone(UTC).astimezone(zone).replace(tzinfo=None) != wall
    ):
        raise ValueError("ambiguous or nonexistent assumed close clock")
    return first


def run_fundamental_backtest(
    attempt_id: UUID,
    source_run_id: UUID,
    config: FundamentalBacktestConfig,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    *,
    calendar: MarketCalendar,
    descriptive: bool = False,
) -> CompletedRun:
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
        raise ValueError("fundamental backtest exceeds supported arithmetic range") from error


def _run(
    attempt_id: UUID,
    source_run_id: UUID,
    config: FundamentalBacktestConfig,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    *,
    calendar: MarketCalendar,
    descriptive: bool,
) -> CompletedRun:
    source, baseline, sma = load_sector_backtest(
        source_run_id, artifacts, repository, calendar=calendar, descriptive=descriptive
    )
    if config.entry.currency != baseline["capital_currency"]:
        raise ValueError("fundamental currency must match the source study")
    releases = []
    evidence = []
    for binding in config.releases:
        imported, report = load_issuer_transcription(
            artifacts.read(binding.manifest), RetainedArtifacts(artifacts)
        )
        measures = tuple(parse_issuer_measure(item) for item in report["measures"])
        if {item.context.issuer_ref for item in measures} != {config.entry.issuer_ref}:
            raise ValueError("manifest measures differ from the declared issuer binding")
        releases.append(
            FundamentalRelease(binding.release_id, binding.assumed_available_at, measures)
        )
        evidence.append(
            {
                "binding": asdict(binding),
                "source_report": asdict(imported.publication.report),
                "transcription": asdict(imported.transcription),
                "sources": report["sources"],
            }
        )
    raw_periods = require_fields(baseline["periods"], {"full", "research", "out_of_sample"})
    periods: dict[str, object] = {}
    all_blocked: list[str] = []
    any_executed = False
    for name in ("full", "research", "out_of_sample"):
        raw = raw_periods[name]
        if not isinstance(raw, dict):
            raise ValueError("sector source period must be an object")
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
            raise ValueError("sector blocked reasons must be a list")
        blocked = [*(require_string(item) for item in reasons), *inputs.blocked]
        if not descriptive:
            blocked.append("historical_fundamental_eligibility_unverified")
        if config.assumed_full_close_time is None:
            blocked.append("fundamental_decision_close_clock_unavailable")
        signals = _signals(raw.get("filtered_signals"))
        entries = tuple(sorted(day for day, signal in signals.items() if signal.enter))
        filtered = {day: signal for day, signal in signals.items() if signal.exit}
        decisions = None
        readiness = None
        counts = None
        strategy = None
        difference = None
        if not blocked:
            decisions = evaluate_fundamental_entries(
                tuple(releases),
                tuple(_close(day, config, calendar) for day in entries),
                config.entry,
                descriptive=True,
            )
            counts = {"sector": len(decisions), "pass": 0, "fail": 0, "unknown": 0}
            for day, decision in zip(entries, decisions, strict=True):
                counts[decision.status] += 1
                if decision.status == "pass":
                    filtered[day] = signals[day]
            if counts["unknown"]:
                blocked.append("required_fundamental_entry_evidence_unavailable")
            if not entries:
                last = max(day for day in inputs.sessions if start <= day <= as_of)
                readiness = evaluate_fundamental_entries(
                    tuple(releases),
                    (_close(last, config, calendar),),
                    config.entry,
                    descriptive=True,
                )[0]
                if readiness.status == "unknown":
                    blocked.append("no_entry_fundamental_readiness_unavailable")
            if not blocked:
                result = run_daily_backtest(
                    {bar.session_date: bar for bar in inputs.bars},
                    filtered,
                    inputs.sessions,
                    replace(sma.execution, start=start, as_of=as_of),
                )
                strategy = asdict(result)
                any_executed = True
                if result.status != "complete":
                    blocked.append("missing_execution_sessions")
                source_strategy = raw.get("strategy")
                if (
                    result.total_return is not None
                    and isinstance(source_strategy, dict)
                    and source_strategy.get("total_return") is not None
                ):
                    difference = result.total_return - require_decimal(
                        source_strategy["total_return"]
                    )
        periods[name] = {
            "start": start,
            "as_of": as_of,
            "strategy": strategy,
            "sector_baseline": _summary(raw.get("strategy"), source, name, "strategy"),
            "technical_baseline": raw.get("technical_baseline"),
            "buy_and_hold": raw.get("buy_and_hold"),
            "fundamental_minus_sector_return": difference,
            "entry_counts": counts,
            "entry_decisions": [asdict(item) for item in decisions]
            if decisions is not None
            else None,
            "no_entry_readiness": asdict(readiness) if readiness is not None else None,
            "filtered_signals": [
                {"session_date": day, **asdict(signal)} for day, signal in sorted(filtered.items())
            ],
            "blocked_reasons": list(dict.fromkeys(blocked)),
            "warnings": list(inputs.warnings),
        }
        all_blocked.extend(blocked)
    parameters = asdict(config)
    parameters["assumed_full_close_time"] = (
        config.assumed_full_close_time.isoformat() if config.assumed_full_close_time else None
    )
    parameters["assumed_half_close_time"] = (
        config.assumed_half_close_time.isoformat() if config.assumed_half_close_time else None
    )
    config_ref = retain_verified(canonical_json(parameters), artifacts)
    calendar_ref = retain_verified(canonical_json(calendar.to_dict()), artifacts)
    report = {
        "workflow": "fundamental_strategy_backtest",
        "workflow_version": "1",
        "strategy_version": "1",
        "strategy": "technical_sector_fundamental_strategy_c_pilot",
        "engine_version": baseline["engine_version"],
        "formula_version": "same_source_prior_year_margin_leverage_admission_1",
        "decimal_precision": 28,
        "mode": baseline["mode"],
        "source_run": source.to_dict(),
        "snapshot_ids": list(map(str, source.snapshot_ids)),
        "parameters": parameters,
        "config_artifact": asdict(config_ref),
        "issuer_evidence": evidence,
        "calendar": {
            "calendar_id": calendar.calendar_id,
            "digest": calendar.digest,
            "artifact": asdict(calendar_ref),
        },
        "capital_currency": baseline["capital_currency"],
        "inherited_execution": baseline["inherited_execution"],
        "cost_policy": baseline["cost_policy"],
        "terminal_policy": baseline["terminal_policy"],
        "partition_policy": baseline["partition_policy"],
        "out_of_sample_policy": baseline["out_of_sample_policy"],
        "binding_verified": False,
        "point_in_time_eligible": False,
        "accounting_comparable": False,
        "entry_policy": "pass_only_any_required_unknown_blocks_preserve_technical_exits",
        "periods": periods,
        "blocked_reasons": list(dict.fromkeys(all_blocked)),
        "assessment": "BLOCKED_BY_DATA_QUALITY" if all_blocked else "INCONCLUSIVE",
        "analytical_state": "ANALYSIS_UNSAFE" if all_blocked else "INVESTIGATE",
        "stages": ["QUESTION_VALIDATED", "SNAPSHOTS_LOADED", "DATA_QUALITY_CHECKED"]
        + (["ANALYSIS_EXECUTED", "HISTORICAL_EVALUATION_EXECUTED"] if any_executed else [])
        + ["EVIDENCE_ASSEMBLED", "RISK_REVIEWED", "CLOSED"],
        "source_warnings": baseline["warnings"],
        "warnings": [
            "explicit_issuer_target_binding_and_close_availability_assumptions_unverified",
            "source_definitions_accounting_and_historical_eligibility_unverified",
            "experimental_strategy_c_not_course_completion_or_investment_advice",
        ],
        "skipped_stages": {
            "AI_EXPLANATION": "deterministic_slice",
            "HUMAN_REVIEW": "not_implemented",
        },
    }
    ref = retain_verified(canonical_json(report), artifacts)
    return repository.save_run(CompletedRun(uuid4(), attempt_id, source.snapshot_ids, ref))
