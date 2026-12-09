"""Select the verified inspector for a durable originated study lifecycle."""

from collections.abc import Callable
from typing import Any
from uuid import UUID

from harns.application.catchup_analysis import POLICY as CATCHUP_POLICY
from harns.application.catchup_analysis import inspect_catchup_analysis
from harns.application.cross_instrument_study import (
    LEAD_LAG_POLICY,
    PAIR_CORR_POLICY,
    inspect_lead_lag_event_analysis,
    inspect_pair_correlation_regime_analysis,
)
from harns.application.disclosure_analysis import POLICY as DISCLOSURE_POLICY
from harns.application.disclosure_analysis import inspect_disclosure_reaction_analysis
from harns.application.fx_stock_analysis import POLICY as FX_STOCK_POLICY
from harns.application.fx_stock_analysis import inspect_fx_stock_analysis
from harns.application.research import ResearchRepository
from harns.application.scenario_recipes import ScenarioLifecycleRepository
from harns.application.snapshots import ArtifactStore
from harns.application.technical_analysis import POLICY as TECHNICAL_POLICY
from harns.application.technical_analysis import inspect_technical_analysis
from harns.application.weekday_analysis import POLICY as WEEKDAY_POLICY
from harns.application.weekday_analysis import inspect_weekday_analysis
from harns.domain.calendar import MarketCalendar

STUDY_INSPECTORS: dict[str, Callable[..., dict[str, Any]]] = {
    WEEKDAY_POLICY.name: inspect_weekday_analysis,
    TECHNICAL_POLICY.name: inspect_technical_analysis,
    CATCHUP_POLICY.name: inspect_catchup_analysis,
    DISCLOSURE_POLICY.name: inspect_disclosure_reaction_analysis,
    FX_STOCK_POLICY.name: inspect_fx_stock_analysis,
    LEAD_LAG_POLICY.name: inspect_lead_lag_event_analysis,
    PAIR_CORR_POLICY.name: inspect_pair_correlation_regime_analysis,
}


def inspect_originated_study(
    run_id: UUID,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    lifecycle: ScenarioLifecycleRepository,
    *,
    calendar: MarketCalendar,
) -> dict[str, Any]:
    inspect = STUDY_INSPECTORS.get(lifecycle.get(run_id).policy.name)
    if inspect is None:
        raise ValueError("unsupported originated study policy")
    return inspect(run_id, artifacts, research, lifecycle, calendar=calendar)
