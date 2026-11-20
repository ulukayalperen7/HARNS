"""Compose controlled catch-up requests with the local SQLite workspace."""

from argparse import Namespace
from json import dumps
from uuid import uuid4

from harns.analytics.catchup import CatchUpConfig
from harns.application.catchup_analysis import inspect_catchup_analysis
from harns.application.catchup_requests import CatchUpRequest
from harns.application.snapshots import ArtifactStore
from harns.application.study_operations import StudyOperations
from harns.data.bist_calendar import bist_calendar
from harns.interfaces.desktop_reports import render_scenario_report
from harns.storage.sqlite_lifecycle import SQLiteLifecycleStore
from harns.storage.sqlite_operations import SQLiteOperationStore
from harns.storage.sqlite_research import SQLiteResearchStore


def run_analysis(
    arguments: Namespace, artifacts: ArtifactStore, research: SQLiteResearchStore
) -> int:
    if not research.path.is_file():
        raise ValueError("existing research workspace required")
    calendar = bist_calendar()
    lifecycle = SQLiteLifecycleStore(research.path)
    operation_id = None
    if arguments.command == "analyze-catch-up":
        request = CatchUpRequest(
            tuple(arguments.snapshot),
            CatchUpConfig(
                arguments.start,
                arguments.as_of,
                lag_threshold=arguments.threshold,
                reference=arguments.reference,
            ),
            descriptive=arguments.descriptive,
            split=arguments.split,
        )
        research.migrate()
        service = StudyOperations(
            SQLiteOperationStore(research.path),
            artifacts,
            research,
            lifecycle,
            research,
            calendar=calendar,
        )
        operation = service.register(
            arguments.attempt_id or uuid4(), "catch-up", request.to_dict(), None
        )
        operation_id = str(operation.operation_id)
        run_id = service.execute(operation.operation_id).run_id
    else:
        run_id = arguments.run_id
    view = inspect_catchup_analysis(run_id, artifacts, research, lifecycle, calendar=calendar)
    if arguments.output is not None:
        with arguments.output.open("x", encoding="utf-8") as output:
            output.write(render_scenario_report(view, study_kind="catch-up"))
    print(dumps({"operation_id": operation_id, "view": view}))
    run = view["run"]
    if run["state"] == "HUMAN_REVIEW_PENDING":
        return 0 if run["assessment"] == "INCONCLUSIVE" else 1
    return 1 if run["state"] == "CANCELLED" else 2
