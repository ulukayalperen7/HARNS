"""Local CLI composition for pinned weekday pattern lifecycle analysis."""

import argparse
import json
from pathlib import Path
from typing import Any
from uuid import uuid4

from harns.analytics.weekday import WeekdayConfig
from harns.application.research import ResearchRepository
from harns.application.scenario_recipes import ScenarioLifecycleRepository
from harns.application.snapshots import ArtifactStore
from harns.data.bist_calendar import bist_calendar
from harns.storage.lifecycle import PostgresLifecycleStore


def _outcome(state: str | None, assessment: str | None) -> int:
    if state == "HUMAN_REVIEW_PENDING":
        return 0 if assessment == "INCONCLUSIVE" else 1
    if state == "CANCELLED":
        return 1
    return 2


def _view_outcome(view: dict[str, Any]) -> int:
    run = view.get("run") if isinstance(view, dict) else None
    state = run.get("state") if isinstance(run, dict) else None
    assessment = run.get("assessment") if isinstance(run, dict) else None
    return _outcome(state, assessment)


def _write_html(output: Path, view: dict[str, Any]) -> None:
    from harns.interfaces.weekday_report import render_weekday_report

    with output.open("x", encoding="utf-8") as handle:
        handle.write(render_weekday_report(view))


def run_analysis(
    arguments: argparse.Namespace,
    artifacts: ArtifactStore,
    research: ResearchRepository,
    dsn: str,
    *,
    lifecycle: ScenarioLifecycleRepository | None = None,
) -> int:
    if lifecycle is None:
        lifecycle = PostgresLifecycleStore(dsn)
    calendar = bist_calendar()
    if arguments.command == "inspect-weekday":
        from harns.application.weekday_analysis import inspect_weekday_analysis

        view = inspect_weekday_analysis(
            arguments.run_id, artifacts, research, lifecycle, calendar=calendar
        )
        output = getattr(arguments, "output", None)
        if output is not None:
            _write_html(output, view)
        print(json.dumps(view))
        return _view_outcome(view)

    from harns.application.weekday_analysis import (
        inspect_weekday_analysis,
        start_weekday_analysis,
    )
    from harns.application.weekday_requests import WeekdayRequest

    config = WeekdayConfig(
        arguments.start, arguments.split, arguments.as_of, arguments.per_side_cost_bps
    )
    request = WeekdayRequest(arguments.snapshot, config, descriptive=arguments.descriptive)
    attempt_id = arguments.attempt_id or uuid4()
    run = start_weekday_analysis(
        attempt_id, request, artifacts, research, lifecycle, calendar=calendar
    )
    view = inspect_weekday_analysis(run.run_id, artifacts, research, lifecycle, calendar=calendar)
    output = getattr(arguments, "output", None)
    if output is not None:
        _write_html(output, view)
    print(json.dumps(view))
    return _outcome(run.state, run.assessment)
