"""Score strict controller JSON and paired prompt variants by independent study."""

import argparse
import json
from collections import Counter
from pathlib import Path

from harns.application.snapshots import canonical_json
from harns.application.verification import read_json


def matches(raw, target):
    if raw is None:
        return False
    try:
        return canonical_json(read_json(raw.encode())) == canonical_json(target)
    except (ValueError, RecursionError):
        return False


def score(gold, run):
    report = {}
    results = {}
    for arm in ("parent", "tuned"):
        rows = [json.loads(line) for line in (run / f"{arm}.jsonl").read_text().splitlines()]
        ids = [r["id"] for r in rows]
        if len(set(ids)) != len(ids) or set(ids) != gold.keys():
            raise ValueError("Incomplete or duplicate evaluation identities")
        correct = {}
        counts = {}
        for row in rows:
            identity = row["id"]
            expected = gold[identity]
            requires = expected["call"] is not None
            route = matches(row["route"], expected["call"] if requires else expected["target"])
            ok = route and (
                matches(row["answer"], expected["target"]) if requires else row["answer"] is None
            )
            correct[identity] = ok
            group = identity.split("-")[0]
            keys = [group, f"{group}/{expected['mode']}", f"{group}/kind/{expected['kind']}"]
            if not requires:
                keys.append(f"{group}/refuse/{expected['target']['decision']}")
            for key in keys:
                tally = counts.setdefault(key, Counter())
                tally.update(n=1, correct=int(ok), route_correct=int(route))
        pairs = [i for i in ids if i.startswith("control-")]
        counts["paired_pass"] = dict(
            n=len(pairs), correct=sum(correct[i] and correct["challenge-" + i[8:]] for i in pairs)
        )
        report[arm] = counts
        results[arm] = correct
    report["regressions"] = [i for i in gold if results["parent"][i] and not results["tuned"][i]]
    report["improvements"] = [i for i in gold if results["tuned"][i] and not results["parent"][i]]
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("gold", type=Path)
    parser.add_argument("run", type=Path)
    args = parser.parse_args()
    output = score(json.loads(args.gold.read_text()), args.run)
    (args.run / "robustness-scores.json").write_text(json.dumps(output, indent=2))
    print(json.dumps(output, indent=2))
