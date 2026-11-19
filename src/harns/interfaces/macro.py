"""Bounded offline import of captured official macro source files."""

import argparse
import json
from datetime import UTC, datetime

from harns.application.macro import import_cbrt_fx
from harns.data.cbrt import MAX_PAYLOAD_BYTES
from harns.storage.artifacts import LocalArtifacts


def run_import(arguments: argparse.Namespace) -> int:
    try:
        with arguments.input.open("rb") as source:
            payload = source.read(MAX_PAYLOAD_BYTES + 1)
        artifacts = LocalArtifacts(arguments.artifacts)
        imported = import_cbrt_fx(
            payload,
            arguments.date,
            arguments.retrieved_at or datetime.now(UTC),
            artifacts,
        )
        print(
            json.dumps(
                {
                    "manifest": imported.to_dict(),
                    "report": json.loads(artifacts.read(imported.report)),
                }
            )
        )
        return 0
    except (ValueError, OSError) as error:
        print(json.dumps({"error": "macro_import_failed", "category": type(error).__name__}))
        return 2
