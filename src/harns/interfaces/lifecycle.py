"""Read-only, integrity-checked lifecycle inspection for the local CLI."""

import argparse
import json

from harns.application.lifecycle import LifecycleService
from harns.application.snapshots import ArtifactStore
from harns.storage.lifecycle import PostgresLifecycleStore


def run_history(arguments: argparse.Namespace, artifacts: ArtifactStore, dsn: str) -> int:
    service = LifecycleService(artifacts, PostgresLifecycleStore(dsn))
    run, events = service.inspect(arguments.run_id)
    print(
        json.dumps(
            {
                "run": run.to_dict(),
                "events": [event.to_dict() for event in events],
                "verification_scope": "lifecycle_order_and_artifact_integrity_not_financial_truth",
            }
        )
    )
    return 0
