"""Originate, verify, and commit evidence for generic cross-instrument studies."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal
from hashlib import sha256
from typing import Any
from uuid import UUID, uuid4, uuid5

from harns.analytics.cross_instrument import (
    LeadLagEventConfig,
    PairCorrelationRegimeConfig,
    analyze_lead_lag_event,
    analyze_pair_correlation_regime,
)
from harns.application.lifecycle import (
    REVIEW_CLOSURE_ACTOR,
    STAGES,
    TERMINAL,
    HarnessPolicy,
    HarnessRun,
    LifecycleService,
)
from harns.application.price_research import (
    PriceResearchInput,
    load_price_research,
    read_retained_calendar,
)
from harns.application.research import CompletedRun, ResearchRepository
from harns.application.scenario_recipes import ScenarioLifecycleRepository
from harns.application.snapshots import ArtifactRef, ArtifactStore, SnapshotManifest, canonical_json
from harns.application.study_analysis import (
    complete_pinned_study,
    create_pinned_study,
    study_proof_source,
    study_stage_command,
)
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
from harns.domain.reference import identifier

_LEGACY_LEAD_LAG_POLICY = HarnessPolicy("lead_lag_event_analysis", "1", True, False)
LEAD_LAG_POLICY = HarnessPolicy("lead_lag_event_analysis", "2", True, False)
LEAD_LAG_NAMESPACE = "lead-lag-event-analysis:1"
LEAD_LAG_EVIDENCE_POLICY_ID = "lead_lag_descriptive_measurement"
LEAD_LAG_EVIDENCE_POLICY_VERSION = "1"
LEAD_LAG_HYPOTHESIS_ID = "conditional_target_forward_return_after_trigger_event"

PAIR_CORR_POLICY = HarnessPolicy("pair_correlation_regime_analysis", "2", True, False)
PAIR_CORR_NAMESPACE = "pair-correlation-regime-analysis:2"
PAIR_CORR_EVIDENCE_POLICY_ID = "pair_correlation_regime_measurement"
PAIR_CORR_EVIDENCE_POLICY_VERSION = "2"
PAIR_CORR_HYPOTHESIS_ID = "periodic_return_correlation_change_across_regime_split"


def _digest(value: object) -> str:
    return sha256(canonical_json(value)).hexdigest()


def _parse_pair_snapshots(raw: object) -> tuple[UUID, UUID]:
    if not isinstance(raw, list) or len(raw) != 2:
        raise ValueError("exactly two distinct snapshot_ids are required")
    first, second = UUID(require_string(raw[0])), UUID(require_string(raw[1]))
    identifier(first)
    identifier(second)
    if first == second:
        raise ValueError("snapshot_ids must be distinct")
    return first, second


def _parse_iso_date(raw: object) -> date:
    text = require_string(raw)
    parsed = date.fromisoformat(text)
    if parsed.isoformat() != text:
        raise ValueError("canonical ISO date required")
    return parsed


@dataclass(frozen=True)
class LeadLagEventRequest:
    snapshot_ids: tuple[UUID, UUID]
    config: LeadLagEventConfig
    descriptive: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "snapshot_ids": [str(item) for item in self.snapshot_ids],
            "descriptive": self.descriptive,
            "parameters": self.report_parameters(),
        }

    def report_parameters(self) -> dict[str, Any]:
        return {
            "start": self.config.start.isoformat(),
            "as_of": self.config.as_of.isoformat(),
            "trigger_lookback": self.config.trigger_lookback,
            "trigger_threshold": format(self.config.trigger_threshold, "f"),
            "trigger_direction": self.config.trigger_direction,
            "forward_horizon": self.config.forward_horizon,
        }

    @classmethod
    def from_dict(cls, value: object) -> LeadLagEventRequest:
        data = require_fields(value, {"snapshot_ids", "descriptive", "parameters"})
        if type(data["descriptive"]) is not bool:
            raise ValueError("descriptive must be a boolean")
        pair = _parse_pair_snapshots(data["snapshot_ids"])
        params = require_fields(
            data["parameters"],
            {
                "start",
                "as_of",
                "trigger_lookback",
                "trigger_threshold",
                "trigger_direction",
                "forward_horizon",
            },
        )
        lookback = params["trigger_lookback"]
        horizon = params["forward_horizon"]
        if type(lookback) is not int or type(horizon) is not int:
            raise ValueError("trigger_lookback and forward_horizon must be integers")
        config = LeadLagEventConfig(
            start=_parse_iso_date(params["start"]),
            as_of=_parse_iso_date(params["as_of"]),
            trigger_lookback=lookback,
            trigger_threshold=require_decimal(require_string(params["trigger_threshold"])),
            trigger_direction=require_string(params["trigger_direction"]),
            forward_horizon=horizon,
        )
        return cls(pair, config, data["descriptive"])


@dataclass(frozen=True)
class PairCorrelationRegimeRequest:
    snapshot_ids: tuple[UUID, UUID]
    config: PairCorrelationRegimeConfig
    descriptive: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "snapshot_ids": [str(item) for item in self.snapshot_ids],
            "descriptive": self.descriptive,
            "parameters": self.report_parameters(),
        }

    def report_parameters(self) -> dict[str, Any]:
        return {
            "start": self.config.start.isoformat(),
            "split": self.config.split.isoformat(),
            "as_of": self.config.as_of.isoformat(),
            "frequency": self.config.frequency,
        }

    @classmethod
    def from_dict(cls, value: object) -> PairCorrelationRegimeRequest:
        data = require_fields(value, {"snapshot_ids", "descriptive", "parameters"})
        if type(data["descriptive"]) is not bool:
            raise ValueError("descriptive must be a boolean")
        pair = _parse_pair_snapshots(data["snapshot_ids"])
        params = require_fields(data["parameters"], {"start", "split", "as_of", "frequency"})
        config = PairCorrelationRegimeConfig(
            start=_parse_iso_date(params["start"]),
            split=_parse_iso_date(params["split"]),
            as_of=_parse_iso_date(params["as_of"]),
            frequency=require_string(params["frequency"]),
        )
        return cls(pair, config, data["descriptive"])


@dataclass(frozen=True)
class _PairPrepared:
    first: PriceResearchInput
    second: PriceResearchInput
    snapshots: tuple[SnapshotManifest, SnapshotManifest]
    calendar_ref: ArtifactRef
    blocked: tuple[str, ...]
    warnings: tuple[str, ...]
    data_quality_gate: dict[str, Any]


def _prepare_pair(
    snapshot_ids: tuple[UUID, UUID],
    start: date,
    as_of: date,
    descriptive: bool,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    calendar: MarketCalendar,
) -> _PairPrepared:
    first = load_price_research(
        snapshot_ids[0],
        start,
        as_of,
        artifacts,
        research,
        calendar=calendar,
        descriptive=descriptive,
    )
    second = load_price_research(
        snapshot_ids[1],
        start,
        as_of,
        artifacts,
        research,
        calendar=calendar,
        descriptive=descriptive,
    )
    blocked = tuple(dict.fromkeys([*first.blocked, *second.blocked]))
    warnings = tuple(
        dict.fromkeys(
            [
                *first.warnings,
                *second.warnings,
                "latest_vintage_descriptive_prices_no_point_in_time_certification",
                "statistical_association_does_not_establish_causality",
            ]
        )
    )
    days = tuple(day for day in first.sessions if start <= day <= as_of)
    first_days = {bar.session_date for bar in first.bars}
    second_days = {bar.session_date for bar in second.bars}
    missing_first = [day.isoformat() for day in days if day not in first_days]
    missing_second = [day.isoformat() for day in days if day not in second_days]
    gate = {
        "status": "BLOCKED" if blocked else ("PASS_WITH_WARNINGS" if warnings else "PASS"),
        "scheduled_sessions": len(days),
        "instruments": [
            {
                "symbol": first.snapshot.symbol,
                "snapshot_id": str(first.snapshot.snapshot_id),
                "provider": first.source_quality.get("provider"),
                "observed_sessions": len([d for d in days if d in first_days]),
                "missing_sessions": missing_first,
            },
            {
                "symbol": second.snapshot.symbol,
                "snapshot_id": str(second.snapshot.snapshot_id),
                "provider": second.source_quality.get("provider"),
                "observed_sessions": len([d for d in days if d in second_days]),
                "missing_sessions": missing_second,
            },
        ],
        "blocked_reasons": list(blocked),
        "warnings": list(warnings),
    }
    return _PairPrepared(
        first=first,
        second=second,
        snapshots=(first.snapshot, second.snapshot),
        calendar_ref=first.calendar_ref,
        blocked=blocked,
        warnings=warnings,
        data_quality_gate=gate,
    )


def _lead_lag_report_document(
    request: LeadLagEventRequest,
    prepared: _PairPrepared,
    calendar: MarketCalendar,
    policy: HarnessPolicy,
) -> dict[str, Any]:
    if prepared.blocked:
        measurements: dict[str, Any] | None = None
        risk_gate: dict[str, Any] = {
            "status": "BLOCKED_BY_DATA_QUALITY",
            "checks": ["data_quality_gate_failed"],
            "warnings": list(prepared.blocked),
        }
        assessment = "BLOCKED_BY_DATA_QUALITY"
        analytical_state = "ANALYSIS_UNSAFE"
    else:
        bars_a = {bar.session_date: bar for bar in prepared.first.bars}
        bars_b = {bar.session_date: bar for bar in prepared.second.bars}
        res = analyze_lead_lag_event(
            prepared.first.snapshot.symbol,
            prepared.second.snapshot.symbol,
            bars_a,
            bars_b,
            prepared.first.sessions,
            request.config,
            legacy_inference=policy == _LEGACY_LEAD_LAG_POLICY,
        )
        measurements = asdict(res)
        risk_warnings: list[str] = [
            "descriptive_historical_event_study_not_investable_strategy",
            "no_transaction_costs_or_slippage_deducted_from_close_to_close_returns",
            "no_causal_or_predictive_guarantee",
        ]
        if res.significance.small_sample_flag:
            risk_warnings.append("small_non_overlapping_sample_size_below_30")
        if res.overlapping_summary.overlapping_pairs > 0:
            risk_warnings.append("overlapping_forward_windows_create_serial_dependence")
        if res.missing_trigger_sessions or res.missing_target_sessions:
            risk_warnings.append("missing_scheduled_sessions_preserved_without_interpolation")
        risk_gate = {
            "status": "PASS_WITH_WARNINGS",
            "sample_size_adequate": not res.significance.small_sample_flag,
            "non_overlapping_n": res.non_overlapping_summary.event_count,
            "overlapping_pairs": res.overlapping_summary.overlapping_pairs,
            "significant_at_5pct": res.significance.significant_at_5pct,
            "warnings": risk_warnings,
        }
        if policy != _LEGACY_LEAD_LAG_POLICY:
            risk_warnings.append("significance_withheld_dependent_event_and_baseline_returns")
            risk_gate["significance_status"] = "WITHHELD"
        assessment = "INCONCLUSIVE"
        analytical_state = "INVESTIGATE"

    return {
        "workflow": "cross_instrument_lead_lag_event_study",
        "workflow_version": policy.version,
        "calculation_version": policy.version,
        "decimal_precision": 28,
        "mode": "descriptive_latest_vintage" if request.descriptive else "strict_point_in_time",
        "snapshot_ids": [str(item) for item in request.snapshot_ids],
        "symbols": [prepared.first.snapshot.symbol, prepared.second.snapshot.symbol],
        "parameters": request.report_parameters(),
        "calendar": {
            "calendar_id": calendar.calendar_id,
            "digest": calendar.digest,
            "artifact": asdict(prepared.calendar_ref),
        },
        "data_quality_gate": prepared.data_quality_gate,
        "risk_gate": risk_gate,
        "blocked_reasons": list(prepared.blocked),
        "warnings": list(prepared.warnings),
        "assessment": assessment,
        "analytical_state": analytical_state,
        "point_in_time_eligible": False,
        "return_unit": "fraction",
        "measurements": measurements,
    }


def _pair_corr_report_document(
    request: PairCorrelationRegimeRequest, prepared: _PairPrepared, calendar: MarketCalendar
) -> dict[str, Any]:
    if prepared.blocked:
        measurements: dict[str, Any] | None = None
        risk_gate: dict[str, Any] = {
            "status": "BLOCKED_BY_DATA_QUALITY",
            "checks": ["data_quality_gate_failed"],
            "warnings": list(prepared.blocked),
        }
        assessment = "BLOCKED_BY_DATA_QUALITY"
        analytical_state = "ANALYSIS_UNSAFE"
    else:
        bars_a = {bar.session_date: bar for bar in prepared.first.bars}
        bars_b = {bar.session_date: bar for bar in prepared.second.bars}
        res = analyze_pair_correlation_regime(
            prepared.first.snapshot.symbol,
            prepared.second.snapshot.symbol,
            bars_a,
            bars_b,
            prepared.first.sessions,
            request.config,
        )
        measurements = asdict(res)
        risk_warnings: list[str] = [
            "descriptive_historical_correlation_not_causal_or_predictive",
            "linear_return_correlation_is_invariant_to_constant_drift_and_does_not_imply_equal_cumulative_returns",
            "fisher_z_test_assumes_approximate_bivariate_normality_and_independence",
        ]
        if res.before_regime.sample_size < 20 or res.after_regime.sample_size < 20:
            risk_warnings.append("small_regime_sample_size_below_20")
        if res.missing_period_labels:
            risk_warnings.append("missing_period_endpoints_omitted_without_interpolation")
        risk_gate = {
            "status": "PASS_WITH_WARNINGS",
            "sample_size_adequate": (
                res.before_regime.sample_size >= 20 and res.after_regime.sample_size >= 20
            ),
            "n_before": res.before_regime.sample_size,
            "n_after": res.after_regime.sample_size,
            "weakened_statistically": res.weakened_statistically,
            "warnings": risk_warnings,
        }
        assessment = "INCONCLUSIVE"
        analytical_state = "INVESTIGATE"

    return {
        "workflow": "cross_instrument_pair_correlation_regime_study",
        "workflow_version": "2",
        "calculation_version": "2",
        "decimal_precision": 28,
        "mode": "descriptive_latest_vintage" if request.descriptive else "strict_point_in_time",
        "snapshot_ids": [str(item) for item in request.snapshot_ids],
        "symbols": [prepared.first.snapshot.symbol, prepared.second.snapshot.symbol],
        "parameters": request.report_parameters(),
        "calendar": {
            "calendar_id": calendar.calendar_id,
            "digest": calendar.digest,
            "artifact": asdict(prepared.calendar_ref),
        },
        "data_quality_gate": prepared.data_quality_gate,
        "risk_gate": risk_gate,
        "blocked_reasons": list(prepared.blocked),
        "warnings": list(prepared.warnings),
        "assessment": assessment,
        "analytical_state": analytical_state,
        "point_in_time_eligible": False,
        "return_unit": "fraction",
        "measurements": measurements,
    }


def _config_bytes(
    policy: HarnessPolicy,
    request: LeadLagEventRequest | PairCorrelationRegimeRequest,
    prepared: _PairPrepared,
    calendar: MarketCalendar,
) -> bytes:
    return canonical_json(
        {
            "workflow": policy.name,
            "workflow_version": policy.version,
            "request": request.to_dict(),
            "snapshots": [snapshot.to_dict() for snapshot in prepared.snapshots],
            "calendar": {
                "calendar_id": calendar.calendar_id,
                "digest": calendar.digest,
                "artifact": asdict(prepared.calendar_ref),
            },
        }
    )


def _stage_proof(
    policy: HarnessPolicy,
    approval_scope: str,
    evaluation_kind: str,
    run: HarnessRun,
    stage: str,
    prepared: _PairPrepared,
    source: CompletedRun | None,
    risk_gate: dict[str, Any] | None,
    artifacts: ArtifactStore,
) -> ArtifactRef:
    body: dict[str, Any] = {
        "recipe": policy.name,
        "recipe_version": policy.version,
        "run_id": str(run.run_id),
        "configuration": asdict(run.configuration),
        "stage": stage,
    }
    step = STAGES.index(stage)
    if stage == "PLAN_APPROVED":
        body["approval_scope"] = approval_scope
    if step >= STAGES.index("DATA_ACQUIRED"):
        body["snapshot_ids"] = [str(s.snapshot_id) for s in prepared.snapshots]
        body["calendar"] = asdict(prepared.calendar_ref)
    if step >= STAGES.index("DATA_QUALITY_CHECKED"):
        body["data_quality_gate"] = prepared.data_quality_gate
        body["blocked_reasons"] = list(prepared.blocked)
        body["warnings"] = list(prepared.warnings)
    if step >= STAGES.index("ANALYSIS_EXECUTED"):
        if source is None:
            raise ValueError("published study result required")
        body["source_run"] = source.to_dict()
        body["measurement_pointer"] = None if prepared.blocked else "/measurements"
        body["evaluation_kind"] = evaluation_kind
    if step >= STAGES.index("EVIDENCE_ASSEMBLED"):
        body["committed_evidence"] = []
        body["point_in_time_eligible"] = False
    if step >= STAGES.index("RISK_REVIEWED"):
        body["risk_gate"] = risk_gate or {"status": "BLOCKED_BY_DATA_QUALITY"}
    return retain_verified(canonical_json(body), artifacts)


def start_lead_lag_event_analysis(
    attempt_id: UUID,
    request: LeadLagEventRequest,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    lifecycle: ScenarioLifecycleRepository,
    *,
    calendar: MarketCalendar,
) -> HarnessRun:
    identifier(attempt_id)
    previous = lifecycle.find_creation(attempt_id)
    policy = previous.policy if previous is not None else LEAD_LAG_POLICY
    if policy not in (LEAD_LAG_POLICY, _LEGACY_LEAD_LAG_POLICY):
        raise ValueError("unsupported lead-lag lifecycle policy")
    prepared = _prepare_pair(
        request.snapshot_ids,
        request.config.start,
        request.config.as_of,
        request.descriptive,
        artifacts,
        research,
        calendar,
    )
    configuration = retain_verified(_config_bytes(policy, request, prepared, calendar), artifacts)
    run = create_pinned_study(attempt_id, configuration, policy, artifacts, lifecycle)
    if run.state in TERMINAL or run.state == "HUMAN_REVIEW_PENDING":
        inspect_lead_lag_event_analysis(
            run.run_id, artifacts, research, lifecycle, calendar=calendar
        )
        return run

    report_doc = _lead_lag_report_document(request, prepared, calendar, policy)
    report_bytes = canonical_json(report_doc)

    def publish(attempt: UUID, repository: ResearchRepository) -> CompletedRun:
        ref = retain_verified(report_bytes, artifacts)
        return repository.save_run(CompletedRun(uuid4(), attempt, request.snapshot_ids, ref))

    def verify(source: CompletedRun) -> dict[str, Any]:
        if (
            source.attempt_id != uuid5(run.run_id, LEAD_LAG_NAMESPACE + ":financial")
            or source.snapshot_ids != request.snapshot_ids
            or research.get_run(source.run_id) != source
        ):
            raise ValueError("lead-lag result identity differs from pinned request")
        if artifacts.read(source.report) != report_bytes:
            raise ValueError("lead-lag report differs from deterministic calculation")
        parsed = read_json(report_bytes)
        assert isinstance(parsed, dict)
        return parsed

    return complete_pinned_study(
        run,
        artifacts,
        research,
        lifecycle,
        namespace=LEAD_LAG_NAMESPACE,
        snapshots=prepared.snapshots,
        blocked=bool(prepared.blocked),
        proof=lambda stage, source: _stage_proof(
            policy,
            "registered_lead_lag_event_template",
            "cross_instrument_conditional_event_study",
            run,
            stage,
            prepared,
            source,
            report_doc["risk_gate"],
            artifacts,
        ),
        publish=publish,
        verify=verify,
    )


def inspect_lead_lag_event_analysis(
    run_id: UUID,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    lifecycle: ScenarioLifecycleRepository,
    *,
    calendar: MarketCalendar,
) -> dict[str, Any]:
    run, events = LifecycleService(artifacts, lifecycle).inspect(run_id)
    policy = run.policy
    if policy not in (LEAD_LAG_POLICY, _LEGACY_LEAD_LAG_POLICY):
        raise ValueError("unsupported lead-lag lifecycle policy")
    retained = RetainedArtifacts(artifacts)
    config = require_fields(
        read_json(artifacts.read(run.configuration)),
        {"workflow", "workflow_version", "request", "snapshots", "calendar"},
    )
    request = LeadLagEventRequest.from_dict(config["request"])
    cal_record = require_fields(config["calendar"], {"calendar_id", "digest", "artifact"})
    pinned_calendar = read_retained_calendar(retained, cal_record["artifact"])
    calendar = calendar if calendar == pinned_calendar else pinned_calendar
    prepared = _prepare_pair(
        request.snapshot_ids,
        request.config.start,
        request.config.as_of,
        request.descriptive,
        retained,
        research,
        calendar,
    )
    if canonical_json(config) != _config_bytes(policy, request, prepared, calendar):
        raise ValueError("lead-lag configuration differs from pinned inputs")
    if run.state in {"FAILED", "CANCELLED"} or (
        run.state == "CLOSED" and events and events[-1].command.actor_id == REVIEW_CLOSURE_ACTOR
    ):
        events = events[:-1]
    report_doc = _lead_lag_report_document(request, prepared, calendar, policy)
    report_bytes = canonical_json(report_doc)
    source, result = None, None
    if len(events) >= STAGES.index("ANALYSIS_EXECUTED"):
        ack = events[STAGES.index("ANALYSIS_EXECUTED") - 1].command.artifact
        if ack is None:
            raise ValueError("lead-lag result proof required")
        source = study_proof_source(artifacts.read(ack))
        if (
            source.attempt_id != uuid5(run.run_id, LEAD_LAG_NAMESPACE + ":financial")
            or source.snapshot_ids != request.snapshot_ids
            or retained.read(source.report) != report_bytes
        ):
            raise ValueError("lead-lag result differs from pinned deterministic calculation")
        parsed = read_json(report_bytes)
        assert isinstance(parsed, dict)
        result = parsed
    for event, stage in zip(events, STAGES[1 : len(events) + 1], strict=True):
        proof = _stage_proof(
            policy,
            "registered_lead_lag_event_template",
            "cross_instrument_conditional_event_study",
            run,
            stage,
            prepared,
            source,
            report_doc["risk_gate"],
            retained,
        )
        if event.command != study_stage_command(
            LEAD_LAG_NAMESPACE, run, stage, proof, event.command.at, bool(prepared.blocked)
        ):
            raise ValueError("lead-lag stage proof differs from registered recipe")
    return {
        "run": run.to_dict(),
        "request": request.to_dict(),
        "source_run": source.to_dict() if source is not None else None,
        "result": result,
        "data_quality_gate": prepared.data_quality_gate,
        "risk_gate": report_doc["risk_gate"],
        "analytical_state": result["analytical_state"] if result is not None else None,
        "committed_evidence": [],
        "point_in_time_eligible": False,
        "verification_scope": "reproduced_lead_lag_and_lifecycle"
        if result is not None
        else "pinned_inputs_and_lifecycle",
    }


def start_pair_correlation_regime_analysis(
    attempt_id: UUID,
    request: PairCorrelationRegimeRequest,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    lifecycle: ScenarioLifecycleRepository,
    *,
    calendar: MarketCalendar,
) -> HarnessRun:
    identifier(attempt_id)
    prepared = _prepare_pair(
        request.snapshot_ids,
        request.config.start,
        request.config.as_of,
        request.descriptive,
        artifacts,
        research,
        calendar,
    )
    configuration = retain_verified(
        _config_bytes(PAIR_CORR_POLICY, request, prepared, calendar), artifacts
    )
    run = create_pinned_study(attempt_id, configuration, PAIR_CORR_POLICY, artifacts, lifecycle)
    if run.state in TERMINAL or run.state == "HUMAN_REVIEW_PENDING":
        inspect_pair_correlation_regime_analysis(
            run.run_id, artifacts, research, lifecycle, calendar=calendar
        )
        return run

    report_doc = _pair_corr_report_document(request, prepared, calendar)
    report_bytes = canonical_json(report_doc)

    def publish(attempt: UUID, repository: ResearchRepository) -> CompletedRun:
        ref = retain_verified(report_bytes, artifacts)
        return repository.save_run(CompletedRun(uuid4(), attempt, request.snapshot_ids, ref))

    def verify(source: CompletedRun) -> dict[str, Any]:
        if (
            source.attempt_id != uuid5(run.run_id, PAIR_CORR_NAMESPACE + ":financial")
            or source.snapshot_ids != request.snapshot_ids
            or research.get_run(source.run_id) != source
        ):
            raise ValueError("pair-correlation result identity differs from pinned request")
        if artifacts.read(source.report) != report_bytes:
            raise ValueError("pair-correlation report differs from deterministic calculation")
        parsed = read_json(report_bytes)
        assert isinstance(parsed, dict)
        return parsed

    return complete_pinned_study(
        run,
        artifacts,
        research,
        lifecycle,
        namespace=PAIR_CORR_NAMESPACE,
        snapshots=prepared.snapshots,
        blocked=bool(prepared.blocked),
        proof=lambda stage, source: _stage_proof(
            PAIR_CORR_POLICY,
            "registered_pair_correlation_regime_template",
            "cross_instrument_correlation_regime_study",
            run,
            stage,
            prepared,
            source,
            report_doc["risk_gate"],
            artifacts,
        ),
        publish=publish,
        verify=verify,
    )


def inspect_pair_correlation_regime_analysis(
    run_id: UUID,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    lifecycle: ScenarioLifecycleRepository,
    *,
    calendar: MarketCalendar,
) -> dict[str, Any]:
    run, events = LifecycleService(artifacts, lifecycle).inspect(run_id)
    if run.policy != PAIR_CORR_POLICY:
        raise ValueError("unsupported pair-correlation lifecycle policy")
    retained = RetainedArtifacts(artifacts)
    config = require_fields(
        read_json(artifacts.read(run.configuration)),
        {"workflow", "workflow_version", "request", "snapshots", "calendar"},
    )
    request = PairCorrelationRegimeRequest.from_dict(config["request"])
    cal_record = require_fields(config["calendar"], {"calendar_id", "digest", "artifact"})
    pinned_calendar = read_retained_calendar(retained, cal_record["artifact"])
    calendar = calendar if calendar == pinned_calendar else pinned_calendar
    prepared = _prepare_pair(
        request.snapshot_ids,
        request.config.start,
        request.config.as_of,
        request.descriptive,
        retained,
        research,
        calendar,
    )
    if canonical_json(config) != _config_bytes(PAIR_CORR_POLICY, request, prepared, calendar):
        raise ValueError("pair-correlation configuration differs from pinned inputs")
    if run.state in {"FAILED", "CANCELLED"} or (
        run.state == "CLOSED" and events and events[-1].command.actor_id == REVIEW_CLOSURE_ACTOR
    ):
        events = events[:-1]
    report_doc = _pair_corr_report_document(request, prepared, calendar)
    report_bytes = canonical_json(report_doc)
    source, result = None, None
    if len(events) >= STAGES.index("ANALYSIS_EXECUTED"):
        ack = events[STAGES.index("ANALYSIS_EXECUTED") - 1].command.artifact
        if ack is None:
            raise ValueError("pair-correlation result proof required")
        source = study_proof_source(artifacts.read(ack))
        if (
            source.attempt_id != uuid5(run.run_id, PAIR_CORR_NAMESPACE + ":financial")
            or source.snapshot_ids != request.snapshot_ids
            or retained.read(source.report) != report_bytes
        ):
            raise ValueError(
                "pair-correlation result differs from pinned deterministic calculation"
            )
        parsed = read_json(report_bytes)
        assert isinstance(parsed, dict)
        result = parsed
    for event, stage in zip(events, STAGES[1 : len(events) + 1], strict=True):
        proof = _stage_proof(
            PAIR_CORR_POLICY,
            "registered_pair_correlation_regime_template",
            "cross_instrument_correlation_regime_study",
            run,
            stage,
            prepared,
            source,
            report_doc["risk_gate"],
            retained,
        )
        if event.command != study_stage_command(
            PAIR_CORR_NAMESPACE, run, stage, proof, event.command.at, bool(prepared.blocked)
        ):
            raise ValueError("pair-correlation stage proof differs from registered recipe")
    return {
        "run": run.to_dict(),
        "request": request.to_dict(),
        "source_run": source.to_dict() if source is not None else None,
        "result": result,
        "data_quality_gate": prepared.data_quality_gate,
        "risk_gate": report_doc["risk_gate"],
        "analytical_state": result["analytical_state"] if result is not None else None,
        "committed_evidence": [],
        "point_in_time_eligible": False,
        "verification_scope": "reproduced_pair_correlation_and_lifecycle"
        if result is not None
        else "pinned_inputs_and_lifecycle",
    }


def _make_evidence_rows(
    identity: dict[str, Any],
    sources: dict[str, Any],
    specs: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    rows = []
    for idx, spec in enumerate(specs, 1):
        bound = {"ref_id": f"E{idx}", **spec, "source_refs": deepcopy(sources)}
        rows.append({"evidence_id": _digest({**identity, **bound}), **bound})
    return rows


def build_lead_lag_evidence(view: dict[str, Any]) -> dict[str, Any]:
    run = HarnessRun.from_dict(view.get("run"))
    request = LeadLagEventRequest.from_dict(view.get("request"))
    report = view.get("result")
    if (
        run.policy not in (LEAD_LAG_POLICY, _LEGACY_LEAD_LAG_POLICY)
        or run.state not in {"HUMAN_REVIEW_PENDING", "CLOSED"}
        or run.assessment != "INCONCLUSIVE"
        or not request.descriptive
        or not isinstance(report, dict)
        or report.get("workflow") != "cross_instrument_lead_lag_event_study"
        or report.get("blocked_reasons") != []
        or report.get("parameters") != request.report_parameters()
    ):
        raise ValueError("lead-lag evidence requires a completed verified descriptive study")
    source = require_fields(
        view.get("source_run"), {"run_id", "attempt_id", "snapshot_ids", "report"}
    )
    ref = artifact_ref(source["report"])
    payload = canonical_json(report)
    if ref.digest != sha256(payload).hexdigest() or ref.size != len(payload):
        raise ValueError("lead-lag evidence report binding differs")
    m = report["measurements"]
    ov = m["overlapping_summary"]
    no = m["non_overlapping_summary"]
    sig = m["significance"]
    identity = {
        "policy_id": LEAD_LAG_EVIDENCE_POLICY_ID,
        "policy_version": LEAD_LAG_EVIDENCE_POLICY_VERSION,
        "run_id": str(run.run_id),
        "hypothesis_id": LEAD_LAG_HYPOTHESIS_ID,
    }
    sources = {
        "financial_run_id": source["run_id"],
        "report": source["report"],
        "snapshot_ids": source["snapshot_ids"],
    }
    specs = [
        {
            "claim_id": "event_definition_and_window",
            "value": (
                f"{m['trigger_symbol']} {request.config.trigger_lookback}-session return "
                f"{request.config.trigger_direction} "
                f"{format(request.config.trigger_threshold * Decimal(100), '.1f')}% -> "
                f"{m['target_symbol']} {m['forward_window_label']} forward return"
            ),
            "unit": "specification",
            "role": "context",
            "artifact_locator": "/parameters",
        },
        {
            "claim_id": "overlapping_event_count",
            "value": ov["event_count"],
            "unit": "events",
            "role": "context",
            "artifact_locator": "/measurements/overlapping_summary/event_count",
        },
        {
            "claim_id": "overlapping_pairs",
            "value": ov["overlapping_pairs"],
            "unit": "event_pairs",
            "role": "context",
            "artifact_locator": "/measurements/overlapping_summary/overlapping_pairs",
        },
        {
            "claim_id": "overlapping_mean_pct_1dp",
            "value": ov["mean_pct_1dp"],
            "unit": "percent_1dp",
            "role": "supporting"
            if ov["mean_return"] and Decimal(ov["mean_return"]) > 0
            else "contradicting",
            "artifact_locator": "/measurements/overlapping_summary/mean_pct_1dp",
        },
        {
            "claim_id": "overlapping_median_pct_1dp",
            "value": ov["median_pct_1dp"],
            "unit": "percent_1dp",
            "role": "context",
            "artifact_locator": "/measurements/overlapping_summary/median_pct_1dp",
        },
        {
            "claim_id": "overlapping_positive_ratio_pct_1dp",
            "value": ov["positive_ratio_pct_1dp"],
            "unit": "percent_1dp",
            "role": "context",
            "artifact_locator": "/measurements/overlapping_summary/positive_ratio_pct_1dp",
        },
        {
            "claim_id": "overlapping_min_max_pct_1dp",
            "value": (
                f"{ov['min_pct_1dp']}% to {ov['max_pct_1dp']}% "
                f"(pos={ov['positive_count']}, neg={ov['negative_count']})"
            ),
            "unit": "distribution",
            "role": "context",
            "artifact_locator": "/measurements/overlapping_summary",
        },
        {
            "claim_id": "non_overlapping_event_count",
            "value": no["event_count"],
            "unit": "events",
            "role": "context",
            "artifact_locator": "/measurements/non_overlapping_summary/event_count",
        },
        {
            "claim_id": "non_overlapping_mean_pct_1dp",
            "value": no["mean_pct_1dp"],
            "unit": "percent_1dp",
            "role": "supporting"
            if no["mean_return"] and Decimal(no["mean_return"]) > 0
            else "contradicting",
            "artifact_locator": "/measurements/non_overlapping_summary/mean_pct_1dp",
        },
        {
            "claim_id": "non_overlapping_median_pct_1dp",
            "value": no["median_pct_1dp"],
            "unit": "percent_1dp",
            "role": "context",
            "artifact_locator": "/measurements/non_overlapping_summary/median_pct_1dp",
        },
        {
            "claim_id": "non_overlapping_positive_ratio_pct_1dp",
            "value": no["positive_ratio_pct_1dp"],
            "unit": "percent_1dp",
            "role": "context",
            "artifact_locator": "/measurements/non_overlapping_summary/positive_ratio_pct_1dp",
        },
        {
            "claim_id": "non_overlapping_distribution_pct_1dp",
            "value": (
                f"{no['min_pct_1dp']}% to {no['max_pct_1dp']}% "
                f"(pos={no['positive_count']}, neg={no['negative_count']})"
            ),
            "unit": "distribution",
            "role": "context",
            "artifact_locator": "/measurements/non_overlapping_summary",
        },
        {
            "claim_id": "unconditional_baseline",
            "value": (
                f"n={m['unconditional_count']}, "
                f"mean={m['unconditional_mean_pct_1dp']}%, "
                f"median={m['unconditional_median_pct_1dp']}%"
            ),
            "unit": "baseline",
            "role": "context",
            "artifact_locator": "/measurements/unconditional_mean_pct_1dp",
        },
        {
            "claim_id": "significance_non_overlapping_welch",
            "value": (
                f"excess={sig['non_overlapping_excess_pct_1dp']}%, "
                f"welch_t={sig['welch_t_vs_unconditional']}, df={sig['welch_df']}, "
                f"p={sig['welch_p_two_sided']}, sign_p={sig['non_overlapping_sign_test_p']}"
            ),
            "unit": "hypothesis_test",
            "role": "supporting" if sig["significant_at_5pct"] else "contradicting",
            "artifact_locator": "/measurements/significance",
        },
        {
            "claim_id": "significance_overlapping_newey_west_hac",
            "value": (
                f"lag={sig['overlapping_hac_lag']}, hac_t={sig['overlapping_hac_t']}, "
                f"df={sig['overlapping_hac_df']}, hac_p={sig['overlapping_hac_p_two_sided']}"
            ),
            "unit": "hypothesis_test",
            "role": "supporting" if sig["significant_at_5pct"] else "contradicting",
            "artifact_locator": "/measurements/significance",
        },
        {
            "claim_id": "data_quality_and_risk_gate",
            "value": (
                f"dq={report['data_quality_gate']['status']}, "
                f"risk={report['risk_gate']['status']}, "
                f"missing_trigger={m['missing_trigger_sessions']}, "
                f"skipped_lookback={m['skipped_missing_trigger_lookback']}, "
                f"censored={m['censored_at_cutoff']}, "
                f"small_sample={sig['small_sample_flag']}"
            ),
            "unit": "gate_summary",
            "role": "context",
            "artifact_locator": "/risk_gate",
        },
    ]
    if run.policy != _LEGACY_LEAD_LAG_POLICY:
        specs = [row for row in specs if not row["claim_id"].startswith("significance_")]
        specs.extend(
            [
                {
                    "claim_id": "lead_lag_inference_status",
                    "value": report["risk_gate"]["significance_status"],
                    "unit": "status",
                    "role": "context",
                    "artifact_locator": "/risk_gate/significance_status",
                },
                {
                    "claim_id": "non_overlapping_excess_pct_1dp",
                    "value": sig["non_overlapping_excess_pct_1dp"],
                    "unit": "percent_1dp",
                    "role": "context",
                    "artifact_locator": "/measurements/significance/non_overlapping_excess_pct_1dp",
                },
            ]
        )
    evidence = _make_evidence_rows(identity, sources, specs)
    bundle = {
        **identity,
        "as_of": request.config.as_of.isoformat(),
        "measurement_assumptions": report["parameters"],
        "point_in_time_eligible": False,
        "assessment": "INCONCLUSIVE",
        "selected_by": "registered_harns_policy",
        "evidence": evidence,
        "required_context": {
            "calendar": report["calendar"],
            "warnings": report["warnings"],
            "measurement_warnings": report["risk_gate"]["warnings"],
            "data_quality_gate": report["data_quality_gate"],
            "risk_gate": report["risk_gate"],
        },
    }
    bundle["bundle_id"] = _digest(bundle)
    bundle["proposal"] = {
        "bundle_id": bundle["bundle_id"],
        "measurements": {row["claim_id"]: row["value"] for row in evidence},
        "required_context": deepcopy(bundle["required_context"]),
    }
    return bundle


def _committed_proposal(bundle: dict[str, Any]) -> dict[str, Any]:
    return {
        "bundle_id": bundle["bundle_id"],
        "measurements": {row["claim_id"]: row["value"] for row in bundle["evidence"]},
        "required_context": bundle["required_context"],
    }


def verify_lead_lag_claims(bundle: dict[str, Any], proposal: object) -> dict[str, Any]:
    core = {k: v for k, v in bundle.items() if k not in {"bundle_id", "proposal"}}
    if (
        core.get("policy_id") != LEAD_LAG_EVIDENCE_POLICY_ID
        or core.get("policy_version") != LEAD_LAG_EVIDENCE_POLICY_VERSION
        or bundle.get("bundle_id") != _digest(core)
    ):
        raise ValueError("lead-lag evidence policy or digest differs")
    if canonical_json(proposal) != canonical_json(_committed_proposal(bundle)):
        raise ValueError("lead-lag claims require exact committed measurements and context")
    return {"bundle_id": bundle["bundle_id"], "run_id": bundle["run_id"], "verified": True}


def build_pair_correlation_evidence(view: dict[str, Any]) -> dict[str, Any]:
    run = HarnessRun.from_dict(view.get("run"))
    request = PairCorrelationRegimeRequest.from_dict(view.get("request"))
    report = view.get("result")
    if (
        run.policy != PAIR_CORR_POLICY
        or run.state not in {"HUMAN_REVIEW_PENDING", "CLOSED"}
        or run.assessment != "INCONCLUSIVE"
        or not request.descriptive
        or not isinstance(report, dict)
        or report.get("workflow") != "cross_instrument_pair_correlation_regime_study"
        or report.get("blocked_reasons") != []
        or report.get("parameters") != request.report_parameters()
    ):
        raise ValueError(
            "pair-correlation evidence requires a completed verified descriptive study"
        )
    source = require_fields(
        view.get("source_run"), {"run_id", "attempt_id", "snapshot_ids", "report"}
    )
    ref = artifact_ref(source["report"])
    payload = canonical_json(report)
    if ref.digest != sha256(payload).hexdigest() or ref.size != len(payload):
        raise ValueError("pair-correlation evidence report binding differs")
    m = report["measurements"]
    before = m["before_regime"]
    after = m["after_regime"]
    full = m["full_regime"]
    pa = m["instrument_a_performance"]
    pb = m["instrument_b_performance"]
    identity = {
        "policy_id": PAIR_CORR_EVIDENCE_POLICY_ID,
        "policy_version": PAIR_CORR_EVIDENCE_POLICY_VERSION,
        "run_id": str(run.run_id),
        "hypothesis_id": PAIR_CORR_HYPOTHESIS_ID,
    }
    sources = {
        "financial_run_id": source["run_id"],
        "report": source["report"],
        "snapshot_ids": source["snapshot_ids"],
    }
    specs = [
        {
            "claim_id": "regime_split_and_samples",
            "value": (
                f"split={m['split_date']}, frequency={m['frequency']}, "
                f"n_before={before['sample_size']} "
                f"({before['first_period_end']}..{before['last_period_end']}), "
                f"n_after={after['sample_size']} "
                f"({after['first_period_end']}..{after['last_period_end']}), "
                f"n_full={full['sample_size']}"
            ),
            "unit": "specification",
            "role": "context",
            "artifact_locator": "/parameters",
        },
        {
            "claim_id": "pearson_before",
            "value": before["pearson_r"],
            "unit": "correlation",
            "role": "context",
            "artifact_locator": "/measurements/before_regime/pearson_r",
        },
        {
            "claim_id": "pearson_after",
            "value": after["pearson_r"],
            "unit": "correlation",
            "role": "context",
            "artifact_locator": "/measurements/after_regime/pearson_r",
        },
        {
            "claim_id": "pearson_delta",
            "value": m["pearson_delta"],
            "unit": "correlation_delta",
            "role": "supporting" if m["weakened_statistically"] else "contradicting",
            "artifact_locator": "/measurements/pearson_delta",
        },
        {
            "claim_id": "spearman_before_after",
            "value": (
                f"before={before['spearman_rho']}, after={after['spearman_rho']}, "
                f"delta={m['spearman_delta']}, full_pearson={full['pearson_r']}"
            ),
            "unit": "correlation",
            "role": "context",
            "artifact_locator": "/measurements/spearman_delta",
        },
        {
            "claim_id": "fisher_z_significance",
            "value": (
                f"fisher_z={m['fisher_z']}, p_two_sided={m['fisher_p_two_sided']}, "
                f"significant_5pct={m['statistically_significant_at_5pct']}, "
                f"weakened_statistically={m['weakened_statistically']}"
            ),
            "unit": "hypothesis_test",
            "role": "supporting" if m["weakened_statistically"] else "contradicting",
            "artifact_locator": "/measurements/fisher_p_two_sided",
        },
        {
            "claim_id": "instrument_a_period_returns",
            "value": (
                f"{pa['symbol']}: pre_split={pa['pre_split_return_pct_1dp']}%, "
                f"post_split={pa['post_split_return_pct_1dp']}%, "
                f"full={pa['full_period_return_pct_1dp']}%, "
                f"post_max_dd={pa['post_split_max_drawdown_pct_1dp']}%"
            ),
            "unit": "period_returns",
            "role": "context",
            "artifact_locator": "/measurements/instrument_a_performance",
        },
        {
            "claim_id": "instrument_b_period_returns",
            "value": (
                f"{pb['symbol']}: pre_split={pb['pre_split_return_pct_1dp']}%, "
                f"post_split={pb['post_split_return_pct_1dp']}%, "
                f"full={pb['full_period_return_pct_1dp']}%, "
                f"post_max_dd={pb['post_split_max_drawdown_pct_1dp']}%"
            ),
            "unit": "period_returns",
            "role": "context",
            "artifact_locator": "/measurements/instrument_b_performance",
        },
        {
            "claim_id": "post_split_divergence_and_comovement",
            "value": (
                f"return_divergence={m['post_split_return_divergence_pct_1dp']} pp, "
                f"same_sign_weeks_before={before['same_sign_ratio_pct_1dp']}%, "
                f"same_sign_weeks_after={after['same_sign_ratio_pct_1dp']}%"
            ),
            "unit": "divergence",
            "role": "context",
            "artifact_locator": "/measurements/post_split_return_divergence_pct_1dp",
        },
        {
            "claim_id": "data_quality_and_risk_gate",
            "value": (
                f"dq={report['data_quality_gate']['status']}, "
                f"risk={report['risk_gate']['status']}, "
                f"missing_a={m['missing_a_sessions']}, "
                f"missing_b={m['missing_b_sessions']}, "
                f"missing_periods={m['missing_period_labels']}"
            ),
            "unit": "gate_summary",
            "role": "context",
            "artifact_locator": "/risk_gate",
        },
    ]
    evidence = _make_evidence_rows(identity, sources, specs)
    bundle = {
        **identity,
        "as_of": request.config.as_of.isoformat(),
        "measurement_assumptions": report["parameters"],
        "point_in_time_eligible": False,
        "assessment": "INCONCLUSIVE",
        "selected_by": "registered_harns_policy",
        "evidence": evidence,
        "required_context": {
            "calendar": report["calendar"],
            "warnings": report["warnings"],
            "measurement_warnings": report["risk_gate"]["warnings"],
            "data_quality_gate": report["data_quality_gate"],
            "risk_gate": report["risk_gate"],
        },
    }
    bundle["bundle_id"] = _digest(bundle)
    bundle["proposal"] = {
        "bundle_id": bundle["bundle_id"],
        "measurements": {row["claim_id"]: row["value"] for row in evidence},
        "required_context": deepcopy(bundle["required_context"]),
    }
    return bundle


def verify_pair_correlation_claims(bundle: dict[str, Any], proposal: object) -> dict[str, Any]:
    core = {k: v for k, v in bundle.items() if k not in {"bundle_id", "proposal"}}
    if (
        core.get("policy_id") != PAIR_CORR_EVIDENCE_POLICY_ID
        or core.get("policy_version") != PAIR_CORR_EVIDENCE_POLICY_VERSION
        or bundle.get("bundle_id") != _digest(core)
    ):
        raise ValueError("pair-correlation evidence policy or digest differs")
    if canonical_json(proposal) != canonical_json(_committed_proposal(bundle)):
        raise ValueError("pair-correlation claims require exact committed measurements and context")
    return {"bundle_id": bundle["bundle_id"], "run_id": bundle["run_id"], "verified": True}
