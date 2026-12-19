"""Compose verified study evidence operations in the local CLI workspace."""

from argparse import Namespace
from collections.abc import Callable
from json import dumps
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from harns.application.model_inference import ModelUnavailable
from harns.application.snapshots import ArtifactStore
from harns.application.study_evidence import (
    MAX_EVIDENCE_BYTES,
    ClaimVerificationError,
    StudyEvidence,
)
from harns.application.study_inspection import inspect_originated_study
from harns.application.study_interpretation import StudyInterpretation
from harns.application.verification import read_json
from harns.data.bist_calendar import bist_calendar
from harns.storage.sqlite_lifecycle import SQLiteLifecycleStore
from harns.storage.sqlite_research import SQLiteResearchStore
from harns.storage.sqlite_study_evidence import SQLiteStudyEvidence
from harns.storage.sqlite_study_interpretations import SQLiteStudyInterpretations


def build_study_interpretation(
    evidence: StudyEvidence,
    artifacts: ArtifactStore,
    database: Path,
    *,
    profile: dict[str, str] | None = None,
    generate: Callable[[bytes], bytes] | None = None,
) -> StudyInterpretation:
    return StudyInterpretation(
        evidence,
        artifacts,
        SQLiteStudyInterpretations(database),
        profile or {},
        generate,
    )


def run_evidence(
    arguments: Namespace, artifacts: ArtifactStore, research: SQLiteResearchStore
) -> int:
    if not research.path.is_file():
        raise ValueError("existing research workspace required")
    lifecycle = SQLiteLifecycleStore(research.path)
    calendar = bist_calendar()

    def inspect(run_id: UUID) -> dict[str, Any]:
        return inspect_originated_study(run_id, artifacts, research, lifecycle, calendar=calendar)

    service = StudyEvidence(artifacts, SQLiteStudyEvidence(research.path), inspect)
    result: dict[str, Any] | None
    if arguments.command == "commit-study-evidence":
        research.migrate()
        result = service.commit(arguments.run_id)
    elif arguments.command == "inspect-study-evidence":
        result = service.get(arguments.run_id)
    elif arguments.command in {"interpret-study-evidence", "inspect-study-interpretation"}:
        interpretation = build_study_interpretation(service, artifacts, research.path)
        if arguments.command == "interpret-study-evidence":
            research.migrate()
            try:
                result = interpretation.start(arguments.run_id, arguments.attempt_id or uuid4())
            except ModelUnavailable as error:
                print(dumps({"error": "model_unavailable", "message": str(error)}))
                return 1
            print(dumps(result, sort_keys=True))
            return 0 if result["state"] == "verified" else 1
        result = interpretation.get(arguments.run_id, arguments.attempt_id)
        print(dumps(result, sort_keys=True))
        return 0 if result is not None else 1
    else:
        with arguments.proposal.open("rb") as source:
            payload = source.read(MAX_EVIDENCE_BYTES + 1)
        if len(payload) > MAX_EVIDENCE_BYTES:
            raise ValueError("claim proposal file size limit")
        try:
            result = service.verify(arguments.run_id, read_json(payload))
        except ClaimVerificationError as error:
            print(dumps({"error": "claim_verification_failed", "message": str(error)}))
            return 1
    print(dumps(result))
    return 0 if result is not None else 1
