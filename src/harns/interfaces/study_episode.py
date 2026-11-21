"""Compose the read-only episode replay CLI without workspace initialization."""

import sqlite3
from argparse import Namespace
from datetime import UTC, datetime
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
            memory=getattr(arguments, "memory", None),
        )

    try:
        if arguments.command == "list-study-episodes":
            since = arguments.closed_since
            if since is not None:
                if (
                    since.utcoffset() is None
                    or arguments.as_of.utcoffset() is None
                    or since > arguments.as_of
                ):
                    raise ValueError("select an aware closure interval in time order")
                since = since.astimezone(UTC)
            policies = tuple(EVIDENCE_POLICIES)
            if arguments.policy is not None:
                if arguments.policy not in policies:
                    raise ValueError("select a registered study policy")
                policies = (arguments.policy,)
            result = list_study_episodes(
                arguments.as_of,
                lambda cutoff, limit, offset: lifecycle.closed_run_ids(
                    policies, cutoff, limit, offset, since=since
                ),
                replay,
                limit=arguments.limit,
                offset=arguments.offset,
                symbol=arguments.symbol,
            )
        else:
            result = replay(arguments.run_id, arguments.as_of)
    except (sqlite3.Error, ValueError):
        result = {"state": "unsafe_to_answer", "reason": "retained_workspace_unavailable"}
    print(dumps(result, sort_keys=True))
    return 0 if result["state"] in {"verified", "listed"} else 1
