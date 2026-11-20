"""Explicit local-file official bulletin import, independent of workspace databases."""

import argparse
import json
from datetime import UTC, datetime

from harns.application.bist_bulletin import import_bist_bulletin
from harns.data.bist_bulletin import MAX_PAYLOAD_BYTES
from harns.domain.course_cohort import declared_course_members
from harns.storage.artifacts import LocalArtifacts


def run_import(arguments: argparse.Namespace) -> int:
    try:
        with arguments.input.open("rb") as source:
            payload = source.read(MAX_PAYLOAD_BYTES + 1)
        symbols = tuple(arguments.symbol or [item.symbol for item in declared_course_members()])
        result = import_bist_bulletin(
            payload,
            arguments.date,
            symbols,
            arguments.retrieved_at or datetime.now(UTC),
            LocalArtifacts(arguments.artifacts),
        )
        print(json.dumps(result.to_dict()))
        return 0
    except (ValueError, OSError) as error:
        print(
            json.dumps({"error": "bist_bulletin_import_failed", "category": type(error).__name__})
        )
        return 2
