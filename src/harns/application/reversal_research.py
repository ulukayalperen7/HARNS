"""Stored lower-band technical research over one quality-gated OHLC snapshot."""

import json
from dataclasses import asdict
from uuid import UUID, uuid4

from harns.analytics.reversal import ReversalConfig, analyze_reversals
from harns.application.price_research import load_price_research
from harns.application.research import CompletedRun, ResearchRepository
from harns.application.snapshots import ArtifactStore, canonical_json
from harns.domain.calendar import MarketCalendar


def run_reversal(
    attempt_id: UUID,
    snapshot_id: UUID,
    config: ReversalConfig,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    *,
    calendar: MarketCalendar,
    descriptive: bool = False,
) -> CompletedRun:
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
    warnings = list(inputs.warnings)
    if not blocked:
        result = analyze_reversals(
            {bar.session_date: bar for bar in inputs.bars}, inputs.sessions, config
        )
        measurements = asdict(result)
        warnings.extend(result.warnings)
        stages.extend(("ANALYSIS_EXECUTED", "HISTORICAL_EVALUATION_EXECUTED"))
    stages.extend(("EVIDENCE_ASSEMBLED", "RISK_REVIEWED", "CLOSED"))
    report = {
        "workflow": "lower_bollinger_reversal_event_study",
        "workflow_version": "1",
        "calculation_version": "1",
        "indicator_version": "1",
        "decimal_precision": 28,
        "mode": "descriptive_latest_vintage" if descriptive else "strict",
        "snapshot_ids": [str(snapshot_id)],
        "symbol": inputs.snapshot.symbol,
        "parameters": asdict(config),
        "return_unit": "fraction",
        "selection": "low_at_or_below_current_close_computed_lower_band",
        "rsi_cohort": "same_day_touch_and_newly_confirmed_prior_day_trough_and_high_volume",
        "bearish_cohort": "same_day_touch_and_bearish_supertrend_and_close_below_displayed_cloud",
        "outcome": "scheduled_endpoint_close_over_touch_close_minus_one",
        "session_policy": "official_annual_scheduled_sessions",
        "calendar": {
            "calendar_id": calendar.calendar_id,
            "digest": calendar.digest,
            "artifact": asdict(inputs.calendar_ref),
        },
        "calendar_coverage": inputs.coverage,
        "assessment": "BLOCKED_BY_DATA_QUALITY" if blocked else "INCONCLUSIVE",
        "analytical_state": "ANALYSIS_UNSAFE" if blocked else "INVESTIGATE",
        "blocked_reasons": blocked,
        "quality_diagnostics": [asdict(item) for item in inputs.diagnostics],
        "stages": stages,
        "measurements": measurements,
        "warnings": warnings,
        "source_quality": inputs.source_quality | {"volume_unit": volume_unit},
        "skipped_stages": {
            "AI_EXPLANATION": "deterministic_slice",
            "HUMAN_REVIEW": "not_implemented",
        },
    }
    ref = artifacts.put(canonical_json(report))
    artifacts.read(ref)
    return repository.save_run(CompletedRun(uuid4(), attempt_id, (snapshot_id,), ref))
