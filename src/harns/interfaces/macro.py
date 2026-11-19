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


def run_context(arguments: argparse.Namespace) -> int:
    from dataclasses import asdict

    from harns.application.macro_context import (
        MAX_INDEX_BYTES,
        MacroContextConfig,
        build_macro_context,
    )

    try:
        with arguments.index.open("rb") as source:
            payload = source.read(MAX_INDEX_BYTES + 1)
        artifacts = LocalArtifacts(arguments.artifacts)
        config = MacroContextConfig(arguments.start, arguments.as_of, arguments.assumed_fixing_time)
        result = build_macro_context(payload, config, artifacts, descriptive=arguments.descriptive)
        report = json.loads(artifacts.read(result.report))
        print(
            json.dumps(
                {
                    "publication": asdict(result),
                    "summary": report["summary"],
                    "analytical_state": report["analytical_state"],
                    "warnings": report["warnings"],
                }
            )
        )
        return 0 if report["analytical_state"] == "INVESTIGATE" else 1
    except (ValueError, OSError) as error:
        print(json.dumps({"error": "macro_context_failed", "category": type(error).__name__}))
        return 2
