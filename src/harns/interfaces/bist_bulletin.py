"""Compose offline bulletin import and read-only snapshot audit commands."""

import argparse
import json
import sqlite3
from datetime import UTC, datetime
from decimal import DecimalException
from pathlib import Path

from harns.application.bist_bulletin import (
    BulletinAuditError,
    audit_bist_basis,
    import_bist_bulletin,
)
from harns.application.snapshots import canonical_json
from harns.config import default_workspace
from harns.data.bist_bulletin import MAX_PAYLOAD_BYTES
from harns.domain.course_cohort import declared_course_members
from harns.storage.artifacts import LocalArtifacts
from harns.storage.sqlite_research import SQLiteResearchStore


def _read_zip(path: Path) -> bytes:
    with path.open("rb") as source:
        return source.read(MAX_PAYLOAD_BYTES + 1)


def run_import(arguments: argparse.Namespace) -> int:
    try:
        symbols = tuple(arguments.symbol or [item.symbol for item in declared_course_members()])
        result = import_bist_bulletin(
            _read_zip(arguments.input),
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


def run_audit(arguments: argparse.Namespace) -> int:
    database = (arguments.database or default_workspace() / "harns.sqlite").expanduser()
    artifact_path = arguments.artifacts or database.absolute().parent / "artifacts"
    try:
        snapshot = SQLiteResearchStore(database).get_snapshot(arguments.snapshot)
        result = audit_bist_basis(
            _read_zip(arguments.input),
            arguments.date,
            arguments.symbol,
            snapshot,
            LocalArtifacts(artifact_path, create=False),
        )
        print(canonical_json(result).decode())
        return 0
    except BulletinAuditError as error:
        reason = str(error)
    except (sqlite3.Error, ValueError, OSError, KeyError, TypeError, DecimalException) as error:
        reason = type(error).__name__
    print(json.dumps({"error": "bist_basis_audit_failed", "reason": reason}))
    return 2
