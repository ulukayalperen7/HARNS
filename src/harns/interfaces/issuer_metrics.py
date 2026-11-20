"""Bounded local files for explicit issuer-measurement evidence publication."""

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from harns.application.issuer_transcription import import_issuer_transcription
from harns.storage.artifacts import LocalArtifacts


def _read(path: Path, limit: int) -> bytes:
    with path.open("rb") as stream:
        payload = stream.read(limit + 1)
    if not payload or len(payload) > limit:
        raise ValueError("input is empty or exceeds the import limit")
    return payload


def run_import(arguments: argparse.Namespace) -> int:
    try:
        payload = _read(arguments.input, 2 * 1024 * 1024)
        sources = tuple(_read(path, 32 * 1024 * 1024) for path in arguments.source)
        imported = import_issuer_transcription(
            payload, sources, LocalArtifacts(arguments.artifacts)
        )
        print(json.dumps(imported.to_dict()))
        return 0
    except (ValueError, OSError, RecursionError) as error:
        print(
            json.dumps(
                {
                    "error": "issuer_transcription_import_failed",
                    "category": type(error).__name__,
                }
            )
        )
        return 2


def run_changes(arguments: argparse.Namespace) -> int:
    from harns.application.issuer_changes import publish_issuer_changes

    try:
        artifacts = LocalArtifacts(arguments.artifacts)
        publication = publish_issuer_changes(
            _read(arguments.manifest, 65536),
            artifacts,
            descriptive=arguments.descriptive,
        )
        print(
            json.dumps(
                {
                    "publication": asdict(publication),
                    "report": json.loads(artifacts.read(publication.report)),
                }
            )
        )
        return 0
    except (ValueError, OSError) as error:
        print(json.dumps({"error": "issuer_changes_failed", "category": type(error).__name__}))
        return 2


def run_coverage(arguments: argparse.Namespace) -> int:
    from harns.application.issuer_coverage import inspect_issuer_coverage
    from harns.application.snapshots import canonical_json

    try:
        if len(arguments.manifest) > 64:
            raise ValueError("select at most 64 issuer manifests")
        if not arguments.artifacts.is_dir():
            raise ValueError("existing artifact root required")
        rows = inspect_issuer_coverage(
            tuple(_read(path, 65536) for path in arguments.manifest),
            LocalArtifacts(arguments.artifacts),
        )
        print(
            canonical_json(
                {
                    "schema_version": "1",
                    "status": "evidence_only",
                    "point_in_time_eligible": False,
                    "reports": [asdict(row) for row in rows],
                }
            ).decode()
        )
        return 0
    except (ValueError, OSError, RecursionError) as error:
        print(json.dumps({"error": "issuer_coverage_failed", "category": type(error).__name__}))
        return 2
