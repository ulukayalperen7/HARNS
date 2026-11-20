"""Compose the read-only episode replay CLI without workspace initialization."""

import sqlite3
from argparse import Namespace
from json import dumps
from typing import Any
from uuid import UUID

from harns.application.fx_stock_analysis import inspect_fx_stock_analysis
from harns.application.study_episode import replay_study_episode
from harns.application.study_evidence import StudyEvidence
from harns.config import default_workspace
from harns.data.bist_calendar import bist_calendar
from harns.storage.artifacts import LocalArtifacts
from harns.storage.sqlite_lifecycle import SQLiteLifecycleStore
from harns.storage.sqlite_research import SQLiteResearchStore
from harns.storage.sqlite_study_evidence import SQLiteStudyEvidence
from harns.storage.sqlite_study_interpretations import SQLiteStudyInterpretations
from harns.storage.sqlite_study_reviews import SQLiteStudyReviews


def run_episode(arguments: Namespace) -> int:
    database = arguments.database or default_workspace() / "harns.sqlite"
    artifact_path = arguments.artifacts or database.expanduser().absolute().parent / "artifacts"
    if not database.is_file() or not artifact_path.is_dir():
        print(dumps({"state": "unsafe_to_answer", "reason": "existing_workspace_required"}))
        return 1
    artifacts = LocalArtifacts(artifact_path)
    research = SQLiteResearchStore(database)
    lifecycle = SQLiteLifecycleStore(database)

    def inspect(run_id: UUID) -> dict[str, Any]:
        return inspect_fx_stock_analysis(
            run_id, artifacts, research, lifecycle, calendar=bist_calendar()
        )

    evidence = StudyEvidence(artifacts, SQLiteStudyEvidence(database), inspect)
    try:
        result = replay_study_episode(
            arguments.run_id,
            arguments.as_of,
            artifacts,
            lifecycle,
            evidence,
            SQLiteStudyInterpretations(database),
            SQLiteStudyReviews(database),
            inspect,
        )
    except (sqlite3.Error, ValueError):
        result = {"state": "unsafe_to_answer", "reason": "retained_workspace_unavailable"}
    print(dumps(result, sort_keys=True))
    return 0 if result["state"] == "verified" else 1
