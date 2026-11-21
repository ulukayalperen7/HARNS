"""Replay Kaggle transcripts against the frozen HARNS evaluator and report paired changes."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dataset-baseline"))
from audit import load_rows  # noqa: E402
from corpus import freeze  # noqa: E402
from evaluate import scores, trial  # noqa: E402


def compare(directory, run):
    freeze(directory)
    rows = load_rows(directory / "test.jsonl")
    predictions = {}
    metrics = {}
    for name in ("base", "tuned"):
        results = []
        for row, raw in zip(rows, load_rows(run / f"{name}.jsonl"), strict=True):
            if row["id"] != raw["id"]:
                raise ValueError("Prediction identity differs")
            replies = iter([raw["route"]] + ([raw["answer"]] if raw["answer"] is not None else []))
            result = trial(row, lambda _, replies=replies: next(replies))
            if next(replies, None) is not None:
                raise ValueError("Unexpected reply after denied read")
            results.append(result)
        predictions[name] = results
        # The remote pilot measures a single pass per model.
        metrics[name] = {
            k: v for k, v in scores(rows, [results, results]).items() if k != "identical_raw_turns"
        }
    groups = {"improved": [], "regressed": [], "both_correct": [], "both_wrong": []}
    for row, a, b in zip(rows, predictions["base"], predictions["tuned"], strict=True):
        pair = (a["correct"], b["correct"])
        key = {
            (False, True): "improved",
            (True, False): "regressed",
            (True, True): "both_correct",
            (False, False): "both_wrong",
        }[pair]
        groups[key].append(row["id"])
    return {"metrics": metrics, "paired": groups}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset", type=Path)
    parser.add_argument("run", type=Path)
    args = parser.parse_args()
    report = compare(args.dataset, args.run)
    (args.run / "comparison.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report["metrics"], indent=2))
