"""Compose the read-only episode replay CLI without workspace initialization."""

import sqlite3
from argparse import Namespace
from datetime import datetime
from json import dumps
from typing import Any
from uuid import UUID

from harns.application.study_episode import list_study_episodes, replay_study_episode
from harns.application.study_evidence import EVIDENCE_POLICIES, StudyEvidence
from harns.application.study_inspection import inspect_originated_study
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
    calendar = bist_calendar()

    def inspect(run_id: UUID) -> dict[str, Any]:
        return inspect_originated_study(run_id, artifacts, research, lifecycle, calendar=calendar)

    evidence = StudyEvidence(artifacts, SQLiteStudyEvidence(database), inspect)
    interpretations = SQLiteStudyInterpretations(database)
    reviews = SQLiteStudyReviews(database)

    def replay(run_id: UUID, as_of: datetime) -> dict[str, Any]:
        return replay_study_episode(
            run_id,
            as_of,
            artifacts,
            lifecycle,
            evidence,
            interpretations,
            reviews,
            inspect,
        )

    try:
        if arguments.command == "list-study-episodes":
            result = list_study_episodes(
                arguments.as_of,
                lambda cutoff, limit, offset: lifecycle.closed_run_ids(
                    tuple(EVIDENCE_POLICIES), cutoff, limit, offset
                ),
                replay,
                limit=arguments.limit,
                offset=arguments.offset,
            )
        else:
            result = replay(arguments.run_id, arguments.as_of)
    except (sqlite3.Error, ValueError):
        result = {"state": "unsafe_to_answer", "reason": "retained_workspace_unavailable"}
    print(dumps(result, sort_keys=True))
    return 0 if result["state"] in {"verified", "listed"} else 1
