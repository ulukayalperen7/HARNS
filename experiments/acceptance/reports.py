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


def strict_status(workspace: Path, selections: Path) -> list[dict[str, object]]:
    """Reproduce selected strict reports in place, keeping availability separate from results."""
    database = workspace / "harns.sqlite"
    if not database.is_file():
        raise ValueError("Open an existing restored research workspace")
    repo = SQLiteResearchStore(database)
    store = LocalArtifacts(workspace / "artifacts", create=False)
    with (selections / "strict" / "index.json").open("rb") as stream:
        payload = stream.read(MAX_INDEX_BYTES + 1)
    if len(payload) > MAX_INDEX_BYTES:
        raise ValueError("Strict report index exceeds size limit")
    rows = json.loads(payload)["scenario_runs"]
    if sorted(row["scenario"] for row in rows) != sorted(KINDS):
        raise ValueError("Each of the four strict scenario roles must occur once")
    calendar = bist_calendar()
    results = []
    for row in sorted(rows, key=lambda item: item["scenario"]):
        role = row["scenario"]
        identity = UUID(row["run_id"])
        run = repo.get_run(identity)
        if run.report.size > 16 * 1024 * 1024:
            raise ValueError("Scenario report exceeds size limit")
        raw_cutoff = json.loads(store.read(run.report))["parameters"]["as_of"]
        cutoff = datetime.fromisoformat(raw_cutoff) if role == 4 else date.fromisoformat(raw_cutoff)
        _, report = reproduce_scenario_source(
            KINDS[role], identity, cutoff, False, store, repo, calendar=calendar
        )
        blockers = report["blocked_reasons"]
        measured = report["measurements"] is not None
        if measured and (blockers or report["analytical_state"] == "ANALYSIS_UNSAFE"):
            raise ValueError("Strict report has measurements despite a blocked state")
        results.append(
            {
                "scenario": KINDS[role],
                "run_id": str(identity),
                "report_sha256": run.report.digest,
                "as_of": cutoff.isoformat(),
                "measurements_available": measured,
                "blocked_reasons": blockers,
            }
        )
    return results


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
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--strict-status", action="store_true")
    args = parser.parse_args()
    result: object
    if args.strict_status:
        if args.output is not None:
            parser.error("--strict-status prints JSON to stdout without exporting a package")
        result = strict_status(args.workspace, args.selections)
    else:
        if args.output is None:
            parser.error("output is required when exporting report packages")
        result = export(args.workspace, args.selections, args.output)
    print(json.dumps(result, sort_keys=True))
