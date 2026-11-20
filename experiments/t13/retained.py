"""Reproduce the private production-contract calibration cases from retained attempts."""

import argparse
import json
import sqlite3
from pathlib import Path

from harns.application.snapshots import canonical_json
from harns.application.study_interpretation import INTERPRETATION_POLICIES, _verified_response
from harns.application.verification import artifact_ref
from harns.interfaces.desktop_api import DesktopAPI
from harns.storage.artifacts import LocalArtifacts

# The first four attempts are the recorded pre-pilot baseline. FX extends policy coverage.
ATTEMPTS = [
    ("26095b79-55f5-4204-8f4d-5b5b674471c7", "Test haftalarında örüntü gözlendi mi?"),
    (
        "073295cd-c5e7-46d1-823e-f5f435e6cc41",
        "Alt bant temasında ara ve son başarıları karşılaştır.",
    ),
    ("adb8dffb-df34-4fa1-92a1-9e76dc730b03", "Göreli gecikmesi en büyük hisse hangisi?"),
    ("a231d955-07a4-4d50-bc3e-670b46f4de05", "Hangi vadelerde çoğunluk endeksi geçti?"),
    ("18b3ca29-bb7b-453b-8a5f-75501ae7df56", "Kur ve hisse getirilerinin korelasyon yönü nedir?"),
]
LABELS = {
    "direction": ["positive", "negative", "zero", "unavailable"],
    "holdout_pattern": ["observed", "not_observed", "unavailable"],
    "endpoint_vs_window": ["within_window_more", "equal", "unavailable"],
    "majority_above_benchmark": ["all_horizons", "some_horizons", "no_horizon", "unavailable"],
}


def extract(workspace):
    artifacts = LocalArtifacts(workspace / "artifacts")
    api = DesktopAPI(workspace)
    with sqlite3.connect((workspace / "harns.sqlite").as_uri() + "?mode=ro", uri=True) as db:
        for attempt, question in ATTEMPTS:
            found = db.execute(
                "SELECT run_id FROM study_interpretation_attempts WHERE attempt_id=?", (attempt,)
            ).fetchone()
            if not found:
                raise ValueError(f"Missing retained attempt {attempt}")
            scope = {"run_id": found[0]}
            saved = api.get_study_evidence(scope)
            history = api.get_study_interpretation(scope)
            if not saved["ok"] or not history["ok"]:
                raise ValueError(
                    f"Failed to replay {attempt}: {saved.get('error') or history.get('error')}"
                )
            bundle = saved["data"]["bundle"]
            result = history["data"]
            if result["attempt_id"] != attempt:
                raise ValueError("Latest retained interpretation differs from pinned attempt")
            raw = artifacts.read(artifact_ref(result["response"]))
            state, reason, _ = _verified_response(raw, bundle)
            policy = INTERPRETATION_POLICIES[bundle["policy_id"]]
            facts = policy.approved(bundle)
            labels = LABELS.get(policy.conclusion)
            if labels is None:
                labels = [None, *dict.fromkeys(r["symbol"] for r in bundle["evidence"])]
            (gold,) = (
                facts | {policy.conclusion: v}
                for v in labels
                if policy.check(facts | {policy.conclusion: v}, bundle)[0] == "verified"
            )
            pred = json.loads(json.loads(raw)["text"])
            yield dict(
                attempt=attempt,
                question=question,
                call={"name": "get_study_evidence", "arguments": scope},
                evidence=saved["data"]["binding"]["evidence"],
                target=gold,
                model=result["model"],
                request=result["request"],
                response=result["response"],
                state=state,
                reason=reason,
                exact_measurements=sum(
                    k in pred["measurements"]
                    and canonical_json(pred["measurements"][k]) == canonical_json(v)
                    for k, v in facts["measurements"].items()
                ),
                measurements=len(facts["measurements"]),
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("workspace", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    data = b"".join(canonical_json(r) + b"\n" for r in extract(args.workspace.resolve()))
    if args.output.exists():
        if args.output.read_bytes() != data:
            raise ValueError("Retained calibration output differs")
    else:
        with args.output.open("xb") as f:
            f.write(data)
