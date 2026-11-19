"""Pinned, quality-gated daily indicator observations with retained warm-up."""

import json
from dataclasses import asdict, dataclass
from datetime import date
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

from harns.analytics.indicators import IndicatorConfig, calculate_indicators
from harns.analytics.trend import TrendConfig, calculate_trend_indicators
from harns.application.price_research import load_price_research
from harns.application.research import CompletedRun, ResearchRepository
from harns.application.snapshots import ArtifactStore, canonical_json
from harns.application.verification import retain_verified
from harns.domain.calendar import MarketCalendar
from harns.domain.reference import calendar_date


@dataclass(frozen=True)
class IndicatorResearchConfig:
    start: date
    as_of: date
    indicators: IndicatorConfig = IndicatorConfig()
    trend: TrendConfig = TrendConfig()

    def __post_init__(self) -> None:
        calendar_date(self.start)
        calendar_date(self.as_of)
        if self.start > self.as_of:
            raise ValueError("study start must not follow as_of")


def run_indicator_study(
    attempt_id: UUID,
    snapshot_id: UUID,
    config: IndicatorResearchConfig,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    *,
    calendar: MarketCalendar,
    descriptive: bool = False,
) -> CompletedRun:
    """Store session-date observations without certifying intraday availability."""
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
        inputs = load_price_research(
            snapshot_id,
            config.start,
            config.as_of,
            artifacts,
            repository,
            calendar=calendar,
            descriptive=descriptive,
        )
        details = json.loads(inputs.snapshot.details_json)
        volume_unit = details.get("volume_unit")
        blocked = list(inputs.blocked)
        if volume_unit not in {"shares", "provider-index-activity"} or any(
            bar.volume_unit != volume_unit for bar in inputs.bars
        ):
            blocked.append("incompatible_volume_semantics")
        stages = ["QUESTION_VALIDATED", "SNAPSHOTS_LOADED", "DATA_QUALITY_CHECKED"]
        measurements = None
        if not blocked:
            bars = {bar.session_date: bar for bar in inputs.bars}
            # Calculate the complete archived history before selecting report rows.
            indicator_points = calculate_indicators(
                bars, inputs.sessions, config.as_of, config.indicators
            )
            trend_points = calculate_trend_indicators(
                bars, inputs.sessions, config.as_of, config.trend
            )
            selected_indicators = [
                asdict(point) for point in indicator_points if point.session_date >= config.start
            ]
            selected_trend = [
                asdict(point) for point in trend_points if point.session_date >= config.start
            ]
            measurements = {
                "indicator_points": selected_indicators,
                "trend_points": selected_trend,
                "point_count": len(selected_indicators),
            }
            stages.append("ANALYSIS_EXECUTED")
        stages.extend(("EVIDENCE_ASSEMBLED", "RISK_REVIEWED", "CLOSED"))
        parameters = asdict(config)
        config_ref = retain_verified(canonical_json(parameters), artifacts)
        calendar_ref = retain_verified(canonical_json(calendar.to_dict()), artifacts)
        report = {
            "workflow": "technical_indicator_study",
            "workflow_version": "1",
            "calculation_version": "1",
            "indicator_version": "1",
            "trend_version": "1",
            "decimal_precision": 28,
            "mode": "descriptive_latest_vintage" if descriptive else "strict",
            "snapshot_ids": [str(snapshot_id)],
            "snapshot": {
                "snapshot_id": str(snapshot_id),
                "fingerprint": inputs.snapshot.fingerprint,
                "prices": asdict(inputs.snapshot.prices) if inputs.snapshot.prices else None,
            },
            "symbol": inputs.snapshot.symbol,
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
            "calendar_coverage": inputs.coverage,
            "assessment": "BLOCKED_BY_DATA_QUALITY" if blocked else "INCONCLUSIVE",
            "analytical_state": "ANALYSIS_UNSAFE" if blocked else "INVESTIGATE",
            "blocked_reasons": blocked,
            "quality_diagnostics": [asdict(item) for item in inputs.diagnostics],
            "stages": stages,
            "measurements": measurements,
            "warnings": [
                *inputs.warnings,
                "date_only_as_of_does_not_certify_intraday_close_or_publication_availability",
                "indicator_observations_not_trading_strategy_or_recommendation",
                "missing_scheduled_bars_reset_indicator_state",
                "unavailable_warmup_remains_null",
                "pivots_emitted_only_on_confirmation_session",
            ],
            "source_quality": inputs.source_quality | {"volume_unit": volume_unit},
            "skipped_stages": {
                "HISTORICAL_EVALUATION": "indicator_observations_only",
                "AI_EXPLANATION": "deterministic_slice",
                "HUMAN_REVIEW": "not_implemented",
            },
        }
        ref = retain_verified(canonical_json(report), artifacts)
        return repository.save_run(CompletedRun(uuid4(), attempt_id, (snapshot_id,), ref))
