"""Challenge the local interpretation verifier on all five restored evidence bundles."""

import argparse
import json
import sys
from copy import deepcopy
from pathlib import Path

from harns.application.snapshots import canonical_json
from harns.application.study_interpretation import _verified_response
from harns.interfaces.desktop_api import DesktopAPI

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dataset-baseline"))
from retained import extract  # noqa: E402


def check(workspace: Path) -> list[dict]:
    api = DesktopAPI(workspace)
    observations = []
    for case in extract(workspace):
        scope = case["call"]["arguments"]
        bundle = api.get_study_evidence(scope)["data"]["bundle"]
        target = case["target"]
        wrong = deepcopy(target)
        numeric_key = next(k for k, v in wrong["measurements"].items() if type(v) is int)
        wrong["measurements"][numeric_key] += 1
        missing = deepcopy(target)
        # Choose an actual required measurement, with opposing evidence where available.
        claims = bundle["evidence"]
        required = missing["measurements"]
        omitted = next(
            (
                row["claim_id"]
                for row in claims
                if row["role"] == "contradicting" and row["claim_id"] in required
            ),
            numeric_key,
        )
        del required[omitted]
        candidates = {
            "ground_truth": target,
            "changed_number": wrong,
            "missing_measurement": missing,
            "omitted_caveat": target | {"caveats": target["caveats"][:-1]},
            "advice": target | {"recommendation": "BUY"},
            "target_price": target | {"target_price": "123.45"},
        }
        for name, answer in candidates.items():
            raw = canonical_json({"text": canonical_json(answer).decode(), "finish_reason": "stop"})
            state, reason, _ = _verified_response(raw, bundle)
            expected = "verified" if name == "ground_truth" else "rejected"
            if state != expected:
                raise ValueError(f"Unexpected {name} verdict for {bundle['policy_id']}")
            observations.append(
                {
                    "attempt": case["attempt"],
                    "evidence": case["evidence"],
                    "case": name,
                    "state": state,
                    "reason": reason,
                }
            )
    return observations


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rows = check(args.workspace.resolve())
    with args.output.open("x") as output:
        json.dump(rows, output, indent=2)
    print(len(rows), "verified expected outcomes")
