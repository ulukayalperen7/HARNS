"""Compose durable research studies from explicit local JSON requests."""

from argparse import Namespace
from json import dumps
from uuid import uuid4

from harns.application.disclosure_analysis import (
    inspect_disclosure_reaction_analysis,
    summarize_verified_disclosure_overlap,
)
from harns.application.fx_stock_analysis import inspect_fx_stock_analysis
from harns.application.snapshots import ArtifactStore, canonical_json
from harns.application.study_operations import StudyOperations
from harns.application.verification import read_json
from harns.data.bist_calendar import bist_calendar
from harns.interfaces.desktop_reports import render_scenario_report
from harns.storage.sqlite_lifecycle import SQLiteLifecycleStore
from harns.storage.sqlite_operations import SQLiteOperationStore
from harns.storage.sqlite_research import SQLiteResearchStore


def run_analysis(
    arguments: Namespace, artifacts: ArtifactStore, research: SQLiteResearchStore, *, kind: str
) -> int:
    if not research.path.is_file():
        raise ValueError("existing research workspace required")
    calendar = bist_calendar()
    lifecycle = SQLiteLifecycleStore(research.path)
    operation_id = None
    if arguments.command.startswith("analyze-"):
        with arguments.request.open("rb") as source:
            document = source.read(65537)
        if len(document) > 65536:
            raise ValueError("study request file size limit")
        request = read_json(document)
        research.migrate()
        service = StudyOperations(
            SQLiteOperationStore(research.path),
            artifacts,
            research,
            lifecycle,
            research,
            calendar=calendar,
        )
        operation = service.register(arguments.attempt_id or uuid4(), kind, request, None)
        operation_id = str(operation.operation_id)
        run_id = service.execute(operation.operation_id).run_id
    else:
        run_id = arguments.run_id
    inspect = {
        "disclosure-reaction": inspect_disclosure_reaction_analysis,
        "fx-stock": inspect_fx_stock_analysis,
    }[kind]
    view = inspect(run_id, artifacts, research, lifecycle, calendar=calendar)
    if arguments.output is not None:
        with arguments.output.open("x", encoding="utf-8") as output:
            output.write(render_scenario_report(view, study_kind=kind))
    response: dict[str, object] = {"operation_id": operation_id, "view": view}
    if getattr(arguments, "overlap_sensitivity", False):
        response["overlap_sensitivity"] = read_json(
            canonical_json(summarize_verified_disclosure_overlap(view))
        )
    print(dumps(response))
    run = view["run"]
    if run["state"] in {"HUMAN_REVIEW_PENDING", "CLOSED"}:
        return 0 if run["assessment"] == "INCONCLUSIVE" else 1
    return 1 if run["state"] == "CANCELLED" else 2
