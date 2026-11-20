"""Pinned descriptive stock/FX associations with explicit source and close assumptions."""

from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal, localcontext
from functools import cached_property
from typing import Any
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from harns.analytics.fx_relationship import FxRelationshipConfig, analyze_fx_relationship
from harns.application.macro_context import load_macro_context
from harns.application.price_research import PriceResearchInput, load_price_research
from harns.application.research import CompletedRun, ResearchRepository
from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.application.study_errors import StudyModeMismatchError
from harns.application.verification import retain_verified
from harns.domain.calendar import CalendarCoverageError, MarketCalendar
from harns.domain.reference import calendar_date, instant

FX_STOCK_CLOCK_MODE_MESSAGE = (
    "Set both assumed close times for descriptive mode or clear them for strict mode."
)


@dataclass(frozen=True)
class FxStockResearchConfig:
    start: date
    as_of: datetime
    currency: str = "USD"
    minimum_pairs: int = 20
    assumed_full_close_time: time | None = None
    assumed_half_close_time: time | None = None

    def __post_init__(self) -> None:
        calendar_date(self.start)
        instant(self.as_of)
        try:
            object.__setattr__(self, "as_of", self.as_of.astimezone(UTC))
        except OverflowError as error:
            raise ValueError("FX cutoff outside supported UTC range") from error
        if self.currency not in ("USD", "EUR"):
            raise ValueError("FX currency must be USD or EUR")
        if type(self.minimum_pairs) is not int or self.minimum_pairs < 2:
            raise ValueError("minimum_pairs must be an integer at least two")
        for clock in (self.assumed_full_close_time, self.assumed_half_close_time):
            if clock is not None and (type(clock) is not time or clock.tzinfo is not None):
                raise ValueError("assumed close clocks must be naive times")


@dataclass(frozen=True)
class FxStockResearchInput:
    prices: PriceResearchInput
    macro_context_ref: ArtifactRef
    macro: dict[str, Any]
    config: FxStockResearchConfig
    calendar: MarketCalendar
    local_day: date
    cutoff_day: date
    blocked: tuple[str, ...]

    @cached_property
    def report_payload(self) -> bytes:
        return _report_payload(self)


def _close_at(day: date, clock: time, zone: ZoneInfo) -> datetime:
    wall = datetime.combine(day, clock)
    first = wall.replace(tzinfo=zone, fold=0)
    if (
        first.utcoffset() != wall.replace(tzinfo=zone, fold=1).utcoffset()
        or first.astimezone(UTC).astimezone(zone).replace(tzinfo=None) != wall
    ):
        raise ValueError("ambiguous or nonexistent assumed close clock")
    return first.astimezone(UTC)


def prepare_fx_stock_relationship(
    snapshot_id: UUID,
    macro_context_ref: ArtifactRef,
    config: FxStockResearchConfig,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    *,
    calendar: MarketCalendar,
    descriptive: bool = False,
) -> FxStockResearchInput:
    clocks = (config.assumed_full_close_time, config.assumed_half_close_time)
    if (descriptive and any(clock is None for clock in clocks)) or (
        not descriptive and any(clock is not None for clock in clocks)
    ):
        raise StudyModeMismatchError(FX_STOCK_CLOCK_MODE_MESSAGE)
    macro = load_macro_context(macro_context_ref, artifacts)
    expected_mode = "descriptive_assumed_latest_vintage" if descriptive else "strict"
    if macro["mode"] != expected_mode:
        raise StudyModeMismatchError(
            "The selected FX context uses strict mode. "
            "Select a descriptive FX context or switch to strict mode."
            if descriptive
            else "The selected FX context uses descriptive mode. "
            "Select a strict FX context or allow descriptive analysis."
        )
    if datetime.fromisoformat(macro["parameters"]["as_of"]) != config.as_of:
        raise ValueError("macro context cutoff must equal research cutoff")
    if date.fromisoformat(macro["parameters"]["start"]) > config.start:
        raise ValueError("macro context start must not follow research start")
    zone = ZoneInfo(calendar.timezone)
    local_day = config.as_of.astimezone(zone).date()
    if config.start > local_day:
        raise ValueError("research start must not follow cutoff")
    if not calendar.coverage.contains(config.start) or not calendar.coverage.contains(local_day):
        raise CalendarCoverageError("study dates outside calendar coverage")
    # Resolve close eligibility before the shared loader validates price values.
    scheduled = calendar.sessions(calendar.coverage.start, local_day + timedelta(days=1))
    completed = []
    if descriptive:
        for day in scheduled:
            clock = clocks[1] if calendar.is_half_day(day) else clocks[0]
            assert clock is not None
            if _close_at(day, clock, zone) <= config.as_of:
                completed.append(day)
    else:
        # Strict data cannot certify today's completion without verified close instants.
        completed = [day for day in scheduled if day < local_day]
    if not completed:
        raise CalendarCoverageError("no completed session inside calendar coverage")
    cutoff_day = completed[-1]
    inputs = load_price_research(
        snapshot_id,
        config.start,
        cutoff_day,
        artifacts,
        repository,
        calendar=calendar,
        descriptive=descriptive,
    )
    blocked = list(inputs.blocked)
    if inputs.source_quality.get("currency") != "TRY" or (
        inputs.source_quality.get("price_unit") != "quote-per-share"
    ):
        blocked.append("requires_TRY_quote_per_share_stock_prices")
    if not descriptive:
        blocked.append("historical_fx_eligibility_unverified")
    return FxStockResearchInput(
        inputs, macro_context_ref, macro, config, calendar, local_day, cutoff_day, tuple(blocked)
    )


def _report_payload(prepared: FxStockResearchInput) -> bytes:
    inputs, macro, config = prepared.prices, prepared.macro, prepared.config
    blocked = list(prepared.blocked)
    grid = set(inputs.sessions)
    fx: dict[date, Decimal] = {}
    excluded_grid = []
    for row in macro["observations"]:
        day = date.fromisoformat(row["observation_date"])
        if day not in grid:
            excluded_grid.append({"date": day, "reason": "outside_completed_stock_session_grid"})
            continue
        for quote in row["quotes"]:
            if quote["currency"] == config.currency:
                fx[day] = Decimal(quote["buying_per_unit"])
    stages = ["QUESTION_VALIDATED", "SNAPSHOTS_LOADED", "DATA_QUALITY_CHECKED"]
    measurements = None
    if not blocked:
        measurements = asdict(
            analyze_fx_relationship(
                {bar.session_date: bar.close for bar in inputs.bars},
                fx,
                inputs.sessions,
                FxRelationshipConfig(config.start, prepared.local_day, config.minimum_pairs),
            )
        )
        stages.append("ANALYSIS_EXECUTED")
    stages.extend(("EVIDENCE_ASSEMBLED", "RISK_REVIEWED", "CLOSED"))
    parameters = asdict(config)
    for field in ("assumed_full_close_time", "assumed_half_close_time"):
        clock = getattr(config, field)
        parameters[field] = clock.isoformat() if clock is not None else None
    report = {
        "workflow": "fx_stock_descriptive_relationship",
        "workflow_version": "1",
        "calculation_version": "1",
        "decimal_precision": 28,
        "mode": macro["mode"],
        "parameters": parameters,
        "snapshot_ids": [str(inputs.snapshot.snapshot_id)],
        "symbol": inputs.snapshot.symbol,
        "macro_context": asdict(prepared.macro_context_ref),
        "calendar": {
            "calendar_id": prepared.calendar.calendar_id,
            "digest": prepared.calendar.digest,
            "artifact": asdict(inputs.calendar_ref),
        },
        "session_policy": "adjacent_completed_scheduled_sessions_no_fill",
        "last_completed_session": prepared.cutoff_day,
        "calendar_coverage": inputs.coverage,
        "return_unit": "fraction",
        "fx_level_unit": "TRY_per_one_foreign_currency",
        "fx_side": "normalized_forex_buying",
        "stock_price_unit": "TRY_per_share",
        "source_quality": inputs.source_quality,
        "quality_diagnostics": [asdict(item) for item in inputs.diagnostics],
        "fx_source_state": {
            "excluded_sources": macro["excluded_sources"],
            "unavailable": macro["unavailable"],
            "excluded_from_session_grid": excluded_grid,
        },
        "assessment": "BLOCKED_BY_DATA_QUALITY" if blocked else "INCONCLUSIVE",
        "analytical_state": "ANALYSIS_UNSAFE" if blocked else "INVESTIGATE",
        "blocked_reasons": blocked,
        "measurements": measurements,
        "stages": stages,
        "macro_source_warnings": macro["warnings"],
        "warnings": list(inputs.warnings)
        + [
            "indicative_FX_rates_are_not_executable_returns",
            "policy_CPI_and_Fed_context_not_included",
            "fixing_and_stock_close_are_not_synchronous",
            "close_clocks_are_explicit_assumptions_not_verified_availability",
            "corporate_actions_and_historical_vintages_unverified",
            "association_is_not_prediction_causality_or_investment_advice",
            "missing_FX_and_stock_levels_not_filled_or_bridged",
        ],
        "skipped_stages": {
            "AI_EXPLANATION": "deterministic_slice",
            "HUMAN_REVIEW": "not_implemented",
        },
    }
    with localcontext() as context:
        context.capitals = 1
        return canonical_json(report)


def publish_prepared_fx_stock_relationship(
    attempt_id: UUID,
    prepared: FxStockResearchInput,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
) -> CompletedRun:
    snapshot = prepared.prices.snapshot
    if repository.get_snapshot(snapshot.snapshot_id) != snapshot:
        raise ValueError("FX stock snapshot differs from prepared input")
    ref = retain_verified(prepared.report_payload, artifacts)
    return repository.save_run(CompletedRun(uuid4(), attempt_id, (snapshot.snapshot_id,), ref))


def run_fx_stock_relationship(
    attempt_id: UUID,
    snapshot_id: UUID,
    macro_context_ref: ArtifactRef,
    config: FxStockResearchConfig,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    *,
    calendar: MarketCalendar,
    descriptive: bool = False,
) -> CompletedRun:
    prepared = prepare_fx_stock_relationship(
        snapshot_id,
        macro_context_ref,
        config,
        artifacts,
        repository,
        calendar=calendar,
        descriptive=descriptive,
    )
    return publish_prepared_fx_stock_relationship(attempt_id, prepared, artifacts, repository)
