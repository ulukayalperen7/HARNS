"""Local-only file composition for KAP disclosure evidence import."""

import argparse
import json
from datetime import UTC, datetime

from harns.application.disclosures import import_disclosure
from harns.data.kap import MAX_BYTES
from harns.storage.artifacts import LocalArtifacts


def run_import(arguments: argparse.Namespace) -> int:
    try:
        with arguments.input.open("rb") as source:
            payload = source.read(MAX_BYTES + 1)
        manifest = import_disclosure(
            payload,
            arguments.disclosure_id,
            datetime.now(UTC),
            LocalArtifacts(arguments.artifacts),
            descriptive=arguments.descriptive,
        )
        print(json.dumps(manifest.to_dict()))
        return 0
    except (ValueError, OSError) as error:
        print(json.dumps({"error": "disclosure_import_failed", "category": type(error).__name__}))
        return 2
