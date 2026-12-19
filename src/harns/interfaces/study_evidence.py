"""Compose verified study evidence operations in the local CLI workspace."""

import sys
from argparse import Namespace
from collections.abc import Callable
from contextlib import ExitStack
from functools import partial
from json import dumps
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from harns.application import windows_study_runtime as windows
from harns.application.local_model_install import LocalModelError
from harns.application.local_runtime import (
    default_local_adapter,
    interpretation_model_profile,
    run_interpretation_model,
)
from harns.application.remote_model_runtime import RemoteStudyModel, remote_model_enabled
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
    runtime: Path | None = None,
    adapter: Path | None = None,
    mlx_generate: Callable[..., bytes] = run_interpretation_model,
    remote: RemoteStudyModel | None = None,
    allow_environment_remote: bool = True,
    runtime_resources: ExitStack | None = None,
) -> StudyInterpretation:
    adapted = adapter is not None
    generate: Callable[[bytes], bytes]
    if remote is not None or (allow_environment_remote and remote_model_enabled()):
        if runtime is not None or adapter is not None:
            raise LocalModelError(
                "Omit local study runtime and adapter paths for remote inference."
            )
        remote = remote or RemoteStudyModel()
        profile, generate = remote.profile, remote.generate
    elif sys.platform == "win32":
        profile = windows.interpretation_model_profile(adapted=adapted)
        root = runtime if runtime is not None else database.parent / "runtime" / "windows-study"
        if runtime_resources is None:
            generate = partial(windows.run_interpretation_model, runtime=root, adapter=adapter)
        else:
            worker = windows.WindowsStudyWorker(root, adapter)
            runtime_resources.callback(worker.close)
            generate = worker.generate
    else:
        if runtime is not None:
            raise ValueError("An explicit study runtime directory requires Windows x64.")
        profile = interpretation_model_profile(
            adapted=adapted, blended=adapted and adapter == default_local_adapter()
        )
        generate = mlx_generate if adapter is None else partial(mlx_generate, adapter=adapter)
    profiles = tuple(
        make_profile(adapted=use_adapter)
        for make_profile in (
            interpretation_model_profile,
            windows.interpretation_model_profile,
            windows.one_shot_model_profile,
            windows.previous_interpretation_model_profile,
            windows.legacy_interpretation_model_profile,
        )
        for use_adapter in (False, True)
    ) + (interpretation_model_profile(blended=True),)
    return StudyInterpretation(
        evidence,
        artifacts,
        SQLiteStudyInterpretations(database),
        profile,
        generate,
        replay_profiles=profiles,
        take_usage=remote.take_usage if remote is not None else tuple,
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
            result = interpretation.start(arguments.run_id, arguments.attempt_id or uuid4())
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
