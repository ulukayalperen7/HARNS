"""Check frozen split membership and rescore saved generations without inference."""

import argparse
import json
from itertools import combinations
from pathlib import Path

from corpus import evidence_signature, freeze
from evaluate import scores, trial

from harns.application.snapshots import canonical_json


def load_rows(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def check_splits(partitions):
    ids = set()
    for name, rows in partitions.items():
        for row in rows:
            if row["id"] in ids or row["split"] != name:
                raise ValueError("Duplicate ID or inconsistent split")
            ids.add(row["id"])
    for left, right in combinations(partitions.values(), 2):
        if max(r["cutoff"] for r in left) >= min(r["start"] for r in right):
            raise ValueError("Overlapping study periods")
        if {(r["kind"], evidence_signature(r["evidence"])) for r in left} & {
            (r["kind"], evidence_signature(r["evidence"])) for r in right
        }:
            raise ValueError("Overlapping study evidence")
        for field in ("document", "symbol", "question"):
            if {r[field] for r in left} & {r[field] for r in right}:
                raise ValueError(f"Overlapping {field}")


def rescore(directory, output):
    manifest = freeze(directory)
    config = json.loads((output / "config.json").read_bytes())
    if config["manifest"] != manifest:
        raise ValueError("Run belongs to a different manifest")
    partitions = {s: load_rows(directory / f"{s}.jsonl") for s in ("train", "validation", "test")}
    check_splits(partitions)
    rows = partitions["test"]
    passes = []
    for index in range(2):
        results = []
        for row, saved in zip(rows, load_rows(output / f"pass-{index}.jsonl"), strict=True):
            turns = iter(saved["turns"])

            def generate(prompt, turns=turns):
                expected, reply = next(turns)
                if expected != prompt:
                    raise ValueError("Saved input differs from frozen prompt")
                return reply

            scored = trial(row, generate)
            if scored != saved or next(turns, None) is not None:
                raise ValueError("Saved evaluation differs from replay")
            results.append(scored)
        passes.append(results)
    metrics = scores(rows, passes)
    if canonical_json(metrics) != (output / "metrics.json").read_bytes():
        raise ValueError("Metric replay differs")
    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(json.dumps(rescore(args.directory, args.output), indent=2))
