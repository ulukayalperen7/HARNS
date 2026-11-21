"""Submit five retained questions through the built native application on an isolated copy."""

import argparse
import hashlib
import json
import sqlite3
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest.mock import patch

import webview
from restore import backup_restore

from harns.application.verification import artifact_ref
from harns.interfaces.desktop_api import DesktopAPI
from harns.storage.artifacts import LocalArtifacts

KINDS = ("technical", "catch-up", "weekday", "disclosure-reaction", "fx-stock")
ROOT = Path(__file__).resolve().parents[2]


def records(database: Path) -> dict[str, dict[str, Any]]:
    with sqlite3.connect(database.as_uri() + "?mode=ro", uri=True) as db:
        rows = db.execute("SELECT record FROM study_operations ORDER BY created_at, operation_id")
        return {r["operation_id"]: r for r in (json.loads(row[0]) for row in rows)}


def study_requests(workspace: Path, variant: bool) -> dict[str, Any]:
    """Use the same five pinned study configurations as the model comparison."""
    sys.path.insert(0, str(ROOT / "experiments/dataset-baseline"))
    from retained import ATTEMPTS

    artifacts = LocalArtifacts(workspace / "artifacts", create=False)
    names = {
        "technical_analysis": "technical",
        "weekday_analysis": "weekday",
        "catchup_analysis": "catch-up",
        "disclosure_reaction_analysis": "disclosure-reaction",
        "fx_stock_analysis": "fx-stock",
    }
    requests = {}
    with sqlite3.connect((workspace / "harns.sqlite").as_uri() + "?mode=ro", uri=True) as db:
        for attempt, _ in ATTEMPTS:
            row = db.execute(
                "SELECT s.record FROM harness_sessions s JOIN study_interpretation_attempts a "
                "USING (run_id) WHERE a.attempt_id = ?",
                (attempt,),
            ).fetchone()
            if row is None:
                raise ValueError("The retained calibration attempt is missing")
            run = json.loads(row[0])
            config = json.loads(artifacts.read(artifact_ref(run["configuration"])))
            requests[names[run["policy"]["name"]]] = config["request"]
    if set(requests) != set(KINDS):
        raise ValueError("Five distinct calibration configurations required")
    if variant:
        weekday, technical = requests["weekday"], requests["technical"]
        weekday["snapshot_id"], technical["snapshot_id"] = (
            technical["snapshot_id"],
            weekday["snapshot_id"],
        )
        for request in (weekday, technical, requests["catch-up"]):
            request["parameters"]["as_of"] = "2026-05-08"
        filing = requests["disclosure-reaction"]
        stock, index, *peers = filing["snapshot_ids"]
        requests["catch-up"]["snapshot_ids"] = [stock, *peers]
        requests["catch-up"]["parameters"]["start"] = "2024-02-01"
        filing["snapshot_ids"] = [stock, index, *reversed(peers)]
        filing["parameters"]["as_of"] = "2026-05-08T20:59:59+00:00"
        requests["fx-stock"]["snapshot_id"] = weekday["snapshot_id"]
        requests["fx-stock"]["parameters"]["start"] = "2024-02-01"
    return requests


def check_cutoff(report: dict[str, Any]) -> dict[str, int]:
    reasons: dict[str, int] = {}
    for event in report["measurements"]["events"]:
        for outcome in event["outcomes"]:
            reason = outcome["reason"]
            if reason:
                reasons[reason] = reasons.get(reason, 0) + 1
                if any(
                    outcome[key] is not None
                    for key in (
                        "stock_return",
                        "benchmark_return",
                        "peer_median_return",
                        "benchmark_difference",
                        "sector_difference",
                    )
                ):
                    raise ValueError("Excluded observation contains a financial value")
    if not {"disclosure_after_cutoff", "incomplete_horizon"} <= reasons.keys():
        raise ValueError("Changed cutoff must exercise exclusion and horizon censoring")
    return reasons


def launch(workspace: Path, drive: Callable[[Any], None], adapter: Path | None = None) -> None:
    """Attach the acceptance driver to the launched application's own WKWebView."""
    sys.path.insert(0, str(ROOT / "ui/desktop"))
    import app

    errors = []
    start_window = webview.start

    def run_driver() -> None:
        window = webview.windows[0]
        try:
            window.events.loaded.wait(90)
            drive(window)
        except Exception as error:
            errors.append(error)
        finally:
            window.destroy()

    def start(**settings: Any) -> None:
        start_window(run_driver, **settings)

    args = ["--workspace", str(workspace)]
    if adapter is not None:
        args.extend(["--study-adapter", str(adapter)])
    with patch.object(webview, "start", start):
        if app.main(args) != 0:
            raise RuntimeError("Desktop launcher failed")
    if errors:
        raise errors[0]


def run_native(source: Path, output: Path, *, variant: bool) -> None:
    if not (ROOT / "ui/dist/index.html").is_file():
        raise ValueError("Build the production UI before the native rehearsal")
    workspace = backup_restore(source, output)
    database = workspace / "harns.sqlite"
    prior = records(database)
    requests = study_requests(workspace, variant)
    known = set(prior)
    receipts = []
    source_js = Path(__file__).with_suffix(".js").read_text()

    def drive(window: Any) -> None:
        window.run_js(source_js)
        for kind in reversed(KINDS) if variant else KINDS:
            print("Submitting", kind, flush=True)
            request = requests[kind]
            window.run_js(
                "window.formResult = null; window.submitStudyForm("
                + json.dumps(kind)
                + ","
                + json.dumps(request)
                + ").then(() => {window.formResult = 'submitted'},"
                + "err => {window.formResult = {error:String(err)}})"
            )
            end = time.monotonic() + 210
            while time.monotonic() < end:
                progress = window.evaluate_js("window.formResult")
                if isinstance(progress, dict):
                    raise ValueError(progress["error"])
                current = records(database)
                fresh = current.keys() - known
                if len(fresh) > 1:
                    raise ValueError("A single form created multiple operations")
                if fresh:
                    operation = current[next(iter(fresh))]
                    if operation["kind"] != kind or operation["request"] != request:
                        raise ValueError(f"Submitted request differs for {kind}")
                    identity = operation["operation_id"]
                    has_row = window.evaluate_js(
                        "Boolean(document.querySelector("
                        + json.dumps(f'tr [title="{identity}"]')
                        + "))"
                    )
                    html = (
                        window.evaluate_js(
                            "document.querySelector('iframe[title=\"Verified retained "
                            "research report\"]')"
                            "?.getAttribute('srcdoc') || ''"
                        )
                        if has_row
                        else ""
                    )
                    if progress == "submitted" and html:
                        receipts.append(
                            {
                                "kind": kind,
                                "operation_id": identity,
                                "request_sha256": hashlib.sha256(
                                    json.dumps(request, sort_keys=True).encode()
                                ).hexdigest(),
                                "rendered_report_sha256": hashlib.sha256(html.encode()).hexdigest(),
                            }
                        )
                        known.add(identity)
                        print("Rendered", kind, identity, flush=True)
                        break
                time.sleep(0.2)
            else:
                alert = window.evaluate_js(
                    "Array.from(document.querySelectorAll('[role=alert]'), "
                    "e=>e.textContent).join(' ')"
                )
                raise TimeoutError(f"No new retained {kind} report: {alert}")

    launch(workspace, drive)

    reopened = DesktopAPI(workspace)
    try:
        for receipt in receipts:
            result = reopened.get_study_operation({"operation_id": receipt["operation_id"]})
            if not result["ok"] or result["data"]["status"] != "RETAINED":
                raise ValueError("Retained operation could not be reopened")
            view = result["data"]
            html = view["report"]["report_html"]
            if hashlib.sha256(html.encode()).hexdigest() != receipt["rendered_report_sha256"]:
                raise ValueError("Reopened report differs from the native window")
            report = view["report"]["view"]["result"]
            source = view["financial_receipt"]
            if report["snapshot_ids"] != source["snapshot_ids"]:
                raise ValueError("Displayed report lost its financial source references")
            if variant and receipt["kind"] == "disclosure-reaction":
                receipt["excluded_outcomes"] = check_cutoff(report)
            receipt.update(
                {
                    "lifecycle_run": view["run"]["run_id"],
                    "assessment": view["run"]["assessment"],
                    "snapshot_ids": source["snapshot_ids"],
                    "financial_run": view["financial_receipt"]["run_id"],
                    "financial_report": view["financial_receipt"]["report"]["digest"],
                }
            )
    finally:
        reopened._chat_sessions.close()
    (output / "forms.json").write_text(json.dumps(receipts, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument(
        "output", type=Path, help="New directory for the isolated workspace and receipts"
    )
    parser.add_argument("--variant", action="store_true")
    args = parser.parse_args()
    run_native(args.source.resolve(), args.output.resolve(), variant=args.variant)
