"""Controlled weekday origination and exact retained inspection."""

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
from harns.application.weekday_requests import WeekdayRequest, prepare_weekday
from harns.application.weekday_research import run_weekday
from harns.domain.calendar import MarketCalendar

POLICY = HarnessPolicy("weekday_analysis", "1", True, False)


def _prepare(
    request: WeekdayRequest,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    calendar: MarketCalendar,
) -> PriceResearchInput:
    return prepare_weekday(request, artifacts, research, calendar=calendar)


def _publish(
    attempt_id: UUID,
    request: WeekdayRequest,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    calendar: MarketCalendar,
) -> CompletedRun:
    return run_weekday(
        attempt_id,
        request.snapshot_id,
        request.config,
        artifacts,
        research,
        calendar=calendar,
        descriptive=request.descriptive,
    )


_RECIPE = StudyRecipe(
    policy=POLICY,
    namespace="weekday-analysis:1",
    scenario_kind="weekday",
    approval_scope="registered_weekday_template_not_source_approval",
    evaluation_kind="weekday_event_study_not_trading_backtest",
    verification_scope="reproduced_weekday_and_lifecycle_not_source_approval",
    parse_request=WeekdayRequest.from_dict,
    prepare=_prepare,
    publish=_publish,
    cutoff=lambda request: request.config.as_of,
)


def start_weekday_analysis(
    attempt_id: UUID,
    request: WeekdayRequest,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    lifecycle: ScenarioLifecycleRepository,
    *,
    calendar: MarketCalendar,
) -> HarnessRun:
    return start_study_analysis(
        attempt_id,
        request,
        artifacts,
        research,
        lifecycle,
        recipe=_RECIPE,
        calendar=calendar,
    )


def inspect_weekday_analysis(
    run_id: UUID,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    lifecycle: ScenarioLifecycleRepository,
    *,
    calendar: MarketCalendar,
) -> dict[str, Any]:
    return inspect_study_analysis(
        run_id,
        artifacts,
        research,
        lifecycle,
        recipe=_RECIPE,
        calendar=calendar,
    )
