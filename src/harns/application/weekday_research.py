"""Quality-gated weekday measurement over one immutable snapshot, without providers."""

from dataclasses import asdict
from uuid import UUID, uuid4

from harns.analytics.weekday import WeekdayConfig, analyze_weekday
from harns.application.price_research import load_price_research
from harns.application.research import CompletedRun, ResearchRepository
from harns.application.snapshots import ArtifactStore, canonical_json
from harns.domain.calendar import MarketCalendar


def run_weekday(
    attempt_id: UUID,
    snapshot_id: UUID,
    config: WeekdayConfig,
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
    snapshot, calendar_ref = inputs.snapshot, inputs.calendar_ref
    stages = ["QUESTION_VALIDATED", "SNAPSHOTS_LOADED", "DATA_QUALITY_CHECKED"]
    blocked = list(inputs.blocked)
    prices = {bar.session_date: bar.close for bar in inputs.bars}
    measurements = None
    warnings = list(inputs.warnings)
    if not blocked:
        result = analyze_weekday(prices, inputs.sessions, config)
        measurements = asdict(result)
        warnings.extend(result.warnings)
        stages.extend(("ANALYSIS_EXECUTED", "HISTORICAL_EVALUATION_EXECUTED"))
    stages.extend(("EVIDENCE_ASSEMBLED", "RISK_REVIEWED", "CLOSED"))
    report = {
        "workflow": "weekday_pattern_event_study",
        "workflow_version": "1",
        "calculation_version": "1",
        "decimal_precision": 28,
        "mode": "descriptive_latest_vintage" if descriptive else "strict",
        "snapshot_ids": [str(snapshot_id)],
        "symbol": snapshot.symbol,
        "parameters": asdict(config),
        "return_unit": "fraction",
        "selection": "strict_negative_Mon_Tue_Wed_close_returns",
        "outcome": "Friday_close_over_Wednesday_close_minus_one",
        "cost_policy": "hypothetical_per_side_proportional_close_cost_sensitivity",
        "session_policy": "official_annual_scheduled_sessions",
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
        "warnings": warnings,
        "source_quality": inputs.source_quality,
        "skipped_stages": {
            "AI_EXPLANATION": "deterministic_slice",
            "HUMAN_REVIEW": "not_implemented",
        },
    }
    ref = artifacts.put(canonical_json(report))
    artifacts.read(ref)
    return repository.save_run(CompletedRun(uuid4(), attempt_id, (snapshot_id,), ref))
