"""Run base or adapted local interpretation from the native app's five fresh form reports."""

import argparse
import hashlib
import json
import time
from pathlib import Path
from typing import Any

from forms import launch
from restore import backup_restore

from harns.application.snapshots import canonical_json
from harns.application.verification import artifact_ref
from harns.interfaces.desktop_api import DesktopAPI
from harns.storage.artifacts import LocalArtifacts

OUTCOMES = {
    "verified": "Verified against the saved evidence.",
    "rejected": "The model output failed verification. No interpretation was approved.",
}


def run(source: Path, output: Path, adapter: Path | None) -> None:
    forms = json.loads((source / "forms.json").read_text())
    if len(forms) != 5 or len({row["kind"] for row in forms}) != 5:
        raise ValueError("Five distinct native form receipts required")
    workspace = backup_restore(source / "restored", output)
    artifacts = LocalArtifacts(workspace / "artifacts", create=False)
    js = Path(__file__).with_suffix(".js").read_text()
    arm = "Course adapter" if adapter else "Base"
    results = []

    def drive(window: Any) -> None:
        window.run_js(js)
        for form in forms:
            run_id = form["lifecycle_run"]
            print(arm, form["kind"], "generating", flush=True)
            window.run_js(
                "window.studyOutcome = null; window.interpretStudy("
                + json.dumps(run_id)
                + ").then(v => {window.studyOutcome=v},"
                + "err => {window.studyOutcome={error:String(err)}})"
            )
            end = time.monotonic() + 620
            step = None
            while time.monotonic() < end:
                pending_step = window.evaluate_js("window.studyStep")
                if pending_step != step:
                    step = pending_step
                    print(arm, form["kind"], step, flush=True)
                shown = window.evaluate_js("window.studyOutcome")
                if shown is not None:
                    break
                time.sleep(0.3)
            else:
                raise TimeoutError("Native model panel did not finish")
            if shown.get("error") or shown.get("arm") != arm or not shown.get("attempt"):
                raise ValueError(f"Unexpected native model result: {shown}")
            results.append({"kind": form["kind"], "run_id": run_id, "native": shown})
            print(arm, form["kind"], shown["status"], flush=True)

    launch(workspace, drive, adapter)
    api = DesktopAPI(workspace, study_adapter=adapter)
    try:
        for result in results:
            scope = {"run_id": result["run_id"]}
            shown = result["native"]
            entry = api.get_study_interpretation(scope)
            evidence = api.get_study_evidence(scope)
            if not entry["ok"] or not evidence["ok"]:
                raise ValueError("Reopened study evidence or interpretation is unavailable")
            entry = entry["data"]
            if (
                entry["attempt_id"] != shown["attempt"]
                or entry["request"]["digest"] != shown["request"]
                or OUTCOMES.get(entry["state"]) != shown["status"]
            ):
                raise ValueError("Reopened interpretation differs from the native panel")
            request = json.loads(artifacts.read(artifact_ref(entry["request"])))
            model = request.pop("model")
            if model != entry["model"] or bool(model.get("adapter_sha256")) != bool(adapter):
                raise ValueError("Persisted model identity differs from the selected arm")
            result.update(
                {
                    "state": entry["state"],
                    "reason": entry["reason"],
                    "result": entry["result"],
                    "response": entry["response"],
                    "evidence": evidence["data"]["binding"]["evidence"],
                    "comparison_input_sha256": hashlib.sha256(canonical_json(request)).hexdigest(),
                    "model": model,
                }
            )
    finally:
        api._chat_sessions.close()
    (output / "interpretations.json").write_text(json.dumps(results, indent=2) + "\n")


def compare(base_output: Path, tuned_output: Path) -> list[dict[str, str]]:
    base = {r["run_id"]: r for r in json.loads((base_output / "interpretations.json").read_text())}
    tuned = {
        r["run_id"]: r for r in json.loads((tuned_output / "interpretations.json").read_text())
    }
    if len(base) != 5 or base.keys() != tuned.keys():
        raise ValueError("Five paired native studies required")
    rows = []
    for run_id, before in base.items():
        after = tuned[run_id]
        if (
            before["kind"] != after["kind"]
            or before["evidence"] != after["evidence"]
            or before["comparison_input_sha256"] != after["comparison_input_sha256"]
            or before["model"].get("adapter_sha256")
            or not after["model"].get("adapter_sha256")
        ):
            raise ValueError("Native model arms differ in evidence, input or selected model")
        rows.append(
            {
                "kind": before["kind"],
                "run_id": run_id,
                "base": before["state"],
                "tuned": after["state"],
                "base_reason": before["reason"],
                "tuned_reason": after["reason"],
            }
        )
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Directory containing forms.json and restored")
    parser.add_argument("output", type=Path, help="New private directory for the selected arm")
    parser.add_argument("--study-adapter", type=Path)
    parser.add_argument(
        "--base-results", type=Path, help="Check paired base receipts after an adapted run"
    )
    args = parser.parse_args()
    if args.base_results and not args.study_adapter:
        parser.error("--base-results requires --study-adapter")
    run(args.source.resolve(), args.output.resolve(), args.study_adapter)
    if args.base_results:
        comparison = compare(args.base_results, args.output)
        (args.output / "comparison.json").write_text(json.dumps(comparison, indent=2) + "\n")
