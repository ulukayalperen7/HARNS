"""Reproduce four course scenarios and their strategy comparisons in an isolated workspace."""

import argparse
import json
import shutil
import sqlite3
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import NAMESPACE_URL, UUID, uuid5

from harns.application.performance_verification import load_performance
from harns.application.report_package import (
    MAX_INDEX_BYTES,
    build_report_package,
    export_report_package,
)
from harns.application.scenario_sources import reproduce_scenario_source
from harns.data.bist_calendar import bist_calendar
from harns.storage.artifacts import LocalArtifacts
from harns.storage.sqlite_research import SQLiteResearchStore

KINDS = {1: "catch-up", 2: "weekday", 3: "technical-events", 4: "disclosure-reaction"}


def export(workspace: Path, selections: Path, output: Path) -> dict[str, str]:
    digests = {}
    with TemporaryDirectory(prefix="harns-reports-") as staging:
        work = Path(staging)
        database = work / "harns.sqlite"
        source_uri = (workspace / database.name).resolve().as_uri() + "?mode=ro"
        with sqlite3.connect(source_uri, uri=True) as source, sqlite3.connect(database) as target:
            source.backup(target)
        shutil.copytree(workspace / "artifacts", work / "artifacts")
        repo = SQLiteResearchStore(database)
        repo.migrate()
        store = LocalArtifacts(work / "artifacts")
        calendar = bist_calendar()
        packages = {}
        for mode in ("strict", "descriptive"):
            descriptive = mode == "descriptive"
            with (selections / mode / "index.json").open("rb") as stream:
                payload = stream.read(MAX_INDEX_BYTES + 1)
            if len(payload) > MAX_INDEX_BYTES:
                raise ValueError("report index exceeds size limit")
            index = json.loads(payload)
            roles = [row["scenario"] for row in index["scenario_runs"]]
            if sorted(roles) != sorted(KINDS):
                raise ValueError("each of the four course roles must occur once")
            for row in index["scenario_runs"]:
                role = row["scenario"]
                identity = UUID(row["run_id"])
                run = repo.get_run(identity)
                if run.report.size > 16 * 1024 * 1024:
                    raise ValueError("scenario report exceeds size limit")
                raw = json.loads(store.read(run.report))
                text = raw["parameters"]["as_of"]
                cutoff = datetime.fromisoformat(text) if role == 4 else date.fromisoformat(text)
                reproduce_scenario_source(
                    KINDS[role], identity, cutoff, descriptive, store, repo, calendar=calendar
                )
            for identity in index["performance_runs"]:
                load_performance(
                    UUID(identity), store, repo, calendar=calendar, descriptive=descriptive
                )
            attempt = uuid5(NAMESPACE_URL, "harns:t16:course-report:" + mode + ":" + payload.hex())
            package = build_report_package(attempt, payload, store, repo)
            manifest = json.loads(store.read(package.report))
            if not manifest["all_required_scenarios_present"] or manifest["missing_scenarios"]:
                raise ValueError("incomplete report package")
            packages[mode] = package.run_id
            digests[mode] = package.report.digest
        for mode, identity in packages.items():
            export_report_package(identity, store, repo, output / mode)
    return digests


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    parser.add_argument(
        "selections", type=Path, help="directory with strict/index.json and descriptive/index.json"
    )
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(json.dumps(export(args.workspace, args.selections, args.output), sort_keys=True))
