"""Local entry points for fixed retained-scenario review and verification."""

import argparse
import json
from datetime import date, datetime
from uuid import uuid4

from harns.application.research import ResearchRepository
from harns.application.scenario_recipes import (
    DAILY_SCENARIOS,
    ScenarioLifecycleRepository,
    ScenarioRequest,
    inspect_scenario_review,
    review_scenario,
)
from harns.application.snapshots import ArtifactStore
from harns.data.bist_calendar import bist_calendar
from harns.storage.lifecycle import PostgresLifecycleStore


def run_recipe(
    arguments: argparse.Namespace,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    dsn: str,
    *,
    lifecycle: ScenarioLifecycleRepository | None = None,
) -> int:
    if lifecycle is None:
        lifecycle = PostgresLifecycleStore(dsn)
    if arguments.command == "inspect-scenario":
        report = inspect_scenario_review(
            arguments.run_id, artifacts, research, lifecycle, calendar=bist_calendar()
        )
        print(json.dumps(report))
        return 0
    cutoff = (
        date.fromisoformat(arguments.as_of)
        if arguments.scenario in DAILY_SCENARIOS
        else datetime.fromisoformat(arguments.as_of)
    )
    request = ScenarioRequest(
        arguments.scenario, arguments.source_run, cutoff, arguments.descriptive
    )
    run = review_scenario(
        arguments.attempt_id or uuid4(),
        request,
        artifacts,
        research,
        lifecycle,
        calendar=bist_calendar(),
    )
    report = inspect_scenario_review(
        run.run_id, artifacts, research, lifecycle, calendar=bist_calendar()
    )
    print(json.dumps(report))
    if run.state not in {"HUMAN_REVIEW_PENDING", "CANCELLED"}:
        return 2
    return 1 if run.state == "CANCELLED" or run.assessment == "BLOCKED_BY_DATA_QUALITY" else 0
