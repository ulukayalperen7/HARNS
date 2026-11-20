"""Local weekday evidence selection, reopening and structured claim checking."""

from argparse import Namespace
from json import dumps
from typing import Any

from harns.application.snapshots import ArtifactStore
from harns.application.study_evidence import MAX_EVIDENCE_BYTES, StudyEvidence
from harns.application.verification import read_json
from harns.application.weekday_analysis import inspect_weekday_analysis
from harns.data.bist_calendar import bist_calendar
from harns.storage.sqlite_lifecycle import SQLiteLifecycleStore
from harns.storage.sqlite_research import SQLiteResearchStore
from harns.storage.sqlite_study_evidence import SQLiteStudyEvidence


def run_weekday_evidence(
    arguments: Namespace, artifacts: ArtifactStore, research: SQLiteResearchStore
) -> int:
    if not research.path.is_file():
        raise ValueError("existing research workspace required")
    lifecycle = SQLiteLifecycleStore(research.path)
    calendar = bist_calendar()
    service = StudyEvidence(
        artifacts,
        SQLiteStudyEvidence(research.path),
        lambda run_id: inspect_weekday_analysis(
            run_id, artifacts, research, lifecycle, calendar=calendar
        ),
    )
    result: dict[str, Any] | None
    if arguments.command == "select-weekday-evidence":
        research.migrate()
        result = service.commit(arguments.run_id)
    elif arguments.command == "inspect-weekday-evidence":
        result = service.get(arguments.run_id)
    else:
        with arguments.proposal.open("rb") as source:
            payload = source.read(MAX_EVIDENCE_BYTES + 1)
        if len(payload) > MAX_EVIDENCE_BYTES:
            raise ValueError("weekday proposal size limit")
        try:
            result = service.verify(arguments.run_id, read_json(payload))
        except ValueError:
            print(dumps({"error": "weekday_claim_verification_failed"}))
            return 1
    print(dumps(result, sort_keys=True))
    return 0 if result is not None else 1
