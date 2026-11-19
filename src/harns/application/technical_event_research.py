"""Stored multi-family technical studies using shared price/volume research gates."""

import json
from dataclasses import asdict
from uuid import UUID, uuid4

from harns.analytics.technical_events import TechnicalEventConfig, analyze_technical_events
from harns.application.price_research import load_price_research
from harns.application.research import CompletedRun, ResearchRepository
from harns.application.snapshots import ArtifactStore, canonical_json
from harns.application.verification import retain_verified
from harns.domain.calendar import MarketCalendar


def run_technical_events(
    attempt_id: UUID,
    snapshot_id: UUID,
    config: TechnicalEventConfig,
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
    measurements = None
    warnings = list(inputs.warnings)
    if not blocked:
        result = analyze_technical_events(
            {bar.session_date: bar for bar in inputs.bars}, inputs.sessions, config
        )
        measurements = asdict(result)
        warnings.extend(result.warnings)
    report = {
        "workflow": "technical_event_catalog_study",
        "workflow_version": "1",
        "calculation_version": "1",
        "indicator_version": "1",
        "trend_version": "1",
        "decimal_precision": 28,
        "mode": "descriptive_latest_vintage" if descriptive else "strict",
        "snapshot_ids": [str(snapshot_id)],
        "symbol": inputs.snapshot.symbol,
        "parameters": asdict(config),
        "return_unit": "fraction",
        "detection_policy": "completed_bar_causal_features_and_prior_confirmed_levels",
        "outcome_policy": "whole_scheduled_close_path_with_endpoint_and_within_window_metrics",
        "partition_policy": "signal_date_partition_and_in_sample_horizon_before_split",
        "nonoverlap_policy": "earliest_completed_closed_windows_without_shared_endpoints",
        "statistical_policy": (
            "descriptive_only_nominal_wilson_no_independence_or_significance_claim"
        ),
        "session_policy": "official_annual_scheduled_sessions",
        "calendar": {
            "calendar_id": calendar.calendar_id,
            "digest": calendar.digest,
            "artifact": asdict(inputs.calendar_ref),
        },
        "calendar_coverage": inputs.coverage,
        "assessment": "BLOCKED_BY_DATA_QUALITY" if blocked else "INCONCLUSIVE",
        "analytical_state": "ANALYSIS_UNSAFE" if blocked else "INVESTIGATE",
        "point_in_time_eligible": False,
        "blocked_reasons": blocked,
        "quality_diagnostics": [asdict(item) for item in inputs.diagnostics],
        "measurements": measurements,
        "warnings": warnings,
        "source_quality": inputs.source_quality | {"volume_unit": volume_unit},
    }
    payload = canonical_json(report)
    if len(payload) > 16 * 1024 * 1024:
        raise ValueError("technical study report size limit")
    ref = retain_verified(payload, artifacts)
    return repository.save_run(CompletedRun(uuid4(), attempt_id, (snapshot_id,), ref))
