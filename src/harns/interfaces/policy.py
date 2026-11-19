"""Offline official policy/CPI ingestion and bounded policy state output."""

import argparse
import json
from dataclasses import asdict
from datetime import UTC, datetime

from harns.application.inflation import import_cbrt_cpi
from harns.application.policy import PolicySource, import_policy
from harns.application.policy_context import (
    MAX_INDEX_BYTES,
    PolicyContextConfig,
    build_policy_context,
)
from harns.data.inflation import MAX_PAYLOAD_BYTES as CPI_MAX_BYTES
from harns.data.policy import MAX_PAYLOAD_BYTES as POLICY_MAX_BYTES
from harns.storage.artifacts import LocalArtifacts


def run_import(arguments: argparse.Namespace) -> int:
    inflation = arguments.command == "import-cbrt-cpi"
    try:
        with arguments.input.open("rb") as source:
            payload = source.read((CPI_MAX_BYTES if inflation else POLICY_MAX_BYTES) + 1)
        artifacts = LocalArtifacts(arguments.artifacts)
        retrieved = arguments.retrieved_at or datetime.now(UTC)
        result = (
            import_cbrt_cpi(payload, retrieved, artifacts)
            if inflation
            else import_policy(payload, PolicySource(arguments.source), retrieved, artifacts)
        )
        print(json.dumps({"manifest": result.to_dict()}))
        return 0
    except (ValueError, OSError) as error:
        print(
            json.dumps(
                {
                    "error": "cpi_import_failed" if inflation else "policy_import_failed",
                    "category": type(error).__name__,
                }
            )
        )
        return 2


def run_context(arguments: argparse.Namespace) -> int:
    try:
        with arguments.index.open("rb") as source:
            payload = source.read(MAX_INDEX_BYTES + 1)
        artifacts = LocalArtifacts(arguments.artifacts)
        result = build_policy_context(
            payload,
            PolicyContextConfig(arguments.start, arguments.as_of, arguments.assumed_effective_time),
            artifacts,
            descriptive=arguments.descriptive,
        )
        report = json.loads(artifacts.read(result.report))
        summary = {
            key: {
                "active": value["active"],
                "seed_missing": value["seed_missing"],
                "change_count": len(value["changes"]),
            }
            for key, value in report["series"].items()
        }
        print(
            json.dumps(
                {
                    "publication": asdict(result),
                    "summary": summary,
                    "analytical_state": report["analytical_state"],
                    "warnings": report["warnings"],
                }
            )
        )
        return 0 if report["analytical_state"] == "INVESTIGATE" else 1
    except (ValueError, OSError) as error:
        print(json.dumps({"error": "policy_context_failed", "category": type(error).__name__}))
        return 2
