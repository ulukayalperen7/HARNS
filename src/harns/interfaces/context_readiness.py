"""Bounded read-only context readiness summaries with sanitized failures."""

import argparse
import json

from harns.application.context_readiness import inspect_context_readiness
from harns.application.verification import artifact_ref, read_json
from harns.storage.artifacts import LocalArtifacts


def run_readiness(arguments: argparse.Namespace) -> int:
    try:
        with arguments.selection_ref.open("rb") as source:
            payload = source.read(4097)
        if len(payload) > 4096:
            raise ValueError("selection reference size limit")
        selection = artifact_ref(read_json(payload))
        print(json.dumps(inspect_context_readiness(selection, LocalArtifacts(arguments.artifacts))))
        return 1
    except (ValueError, OSError) as error:
        category = "ValueError" if isinstance(error, ValueError) else "OSError"
        print(json.dumps({"error": "context_readiness_failed", "category": category}))
        return 2
