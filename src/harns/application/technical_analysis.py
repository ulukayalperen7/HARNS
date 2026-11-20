"""Originate the fixed technical event catalogue through HARNS lifecycle controls."""

from datetime import date
from typing import Any
from uuid import UUID

from harns.application.lifecycle import HarnessPolicy, HarnessRun
from harns.application.price_research import PriceResearchInput
from harns.application.research import CompletedRun, ResearchRepository
from harns.application.scenario_recipes import ScenarioLifecycleRepository
from harns.application.snapshots import ArtifactStore
from harns.application.study_analysis import (
    StudyRecipe,
    inspect_study_analysis,
    start_study_analysis,
)
from harns.application.technical_event_research import run_technical_events
from harns.application.technical_requests import TechnicalRequest, prepare_technical
from harns.domain.calendar import MarketCalendar

POLICY = HarnessPolicy("technical_analysis", "1", True, False)


def _prepare(
    request: TechnicalRequest,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    calendar: MarketCalendar,
) -> PriceResearchInput:
    return prepare_technical(request, artifacts, research, calendar=calendar)


def _publish(
    attempt_id: UUID,
    request: TechnicalRequest,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    calendar: MarketCalendar,
) -> CompletedRun:
    return run_technical_events(
        attempt_id,
        request.snapshot_id,
        request.config,
        artifacts,
        research,
        calendar=calendar,
        descriptive=request.descriptive,
    )


def _cutoff(request: TechnicalRequest) -> date:
    return request.config.as_of


_RECIPE = StudyRecipe(
    policy=POLICY,
    namespace="technical-analysis:1",
    scenario_kind="technical-events",
    approval_scope="registered_technical_template_not_source_approval",
    evaluation_kind="technical_event_study_not_trading_backtest",
    verification_scope="reproduced_technical_and_lifecycle_not_source_approval",
    parse_request=TechnicalRequest.from_dict,
    prepare=_prepare,
    publish=_publish,
    cutoff=_cutoff,
)


def start_technical_analysis(
    attempt_id: UUID,
    request: TechnicalRequest,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    lifecycle: ScenarioLifecycleRepository,
    *,
    calendar: MarketCalendar,
) -> HarnessRun:
    return start_study_analysis(
        attempt_id, request, artifacts, research, lifecycle, recipe=_RECIPE, calendar=calendar
    )


def inspect_technical_analysis(
    run_id: UUID,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    lifecycle: ScenarioLifecycleRepository,
    *,
    calendar: MarketCalendar,
) -> dict[str, Any]:
    return inspect_study_analysis(
        run_id, artifacts, research, lifecycle, recipe=_RECIPE, calendar=calendar
    )
