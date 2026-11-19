"""Bounded artifact-reference composition for the macro evidence bundle."""

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from harns.application.macro_bundle import build_macro_bundle
from harns.application.snapshots import ArtifactRef
from harns.application.verification import artifact_ref, read_json
from harns.storage.artifacts import LocalArtifacts


def _reference(path: Path) -> ArtifactRef:
    with path.open("rb") as source:
        payload = source.read(4097)
    if len(payload) > 4096:
        raise ValueError("macro reference size limit")
    return artifact_ref(read_json(payload))


def run_bundle(arguments: argparse.Namespace) -> int:
    try:
        refs = tuple(
            _reference(path)
            for path in (arguments.fx_ref, arguments.policy_ref, arguments.inflation_ref)
        )
        artifacts = LocalArtifacts(arguments.artifacts)
        result = build_macro_bundle(refs[0], refs[1], refs[2], arguments.max_fx_age_days, artifacts)
        report = json.loads(artifacts.read(result.report))
        print(
            json.dumps(
                {
                    "publication": asdict(result),
                    "parameters": report["parameters"],
                    "components": report["components"],
                    "analytical_state": report["analytical_state"],
                    "point_in_time_eligible": False,
                    "blocked_reasons": report["blocked_reasons"],
                    "warnings": report["warnings"],
                }
            )
        )
        return 1 if report["analytical_state"] == "ANALYSIS_UNSAFE" else 0
    except (ValueError, OSError) as error:
        print(json.dumps({"error": "macro_bundle_failed", "category": type(error).__name__}))
        return 2
