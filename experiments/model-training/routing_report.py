"""Validate a recorded routing corpus and report its balance before any training run.

Fails on: evaluation instruments in training prompts (except the declared shared one),
duplicate examples, a validation question that also appears in training, assistant
targets that are not a single JSON object, or prompts over the production cap.
"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from harns.application.model_routing import grant_indices

# Instruments named by the public, variant and reference evaluation suites.
EVALUATION = {
    "THYAO",
    "ASELS",
    "BIMAS",
    "MGROS",
    "MAVI",
    "EREGL",
    "FROTO",
    "AKBNK",
    "GARAN",
    "KRDMD",
    "TCELL",
    "TOASO",
    "YKBNK",
    "ISCTR",
    "VAKBN",
    "SISE",
    "ALARK",
    "PETKM",
    "TUPRS",
    "XU100",
}
# The only retained KAP bundle; its grant also enrolls the index and two sector peers.
SHARED = {"TUPRS", "XU100", "PETKM"}
MAX_PROMPT_BYTES = 16384


def label(row):
    answer = json.loads(row["messages"][-1]["content"])
    if row["kind"] == "routing":
        if answer.get("refuse"):
            return "refuse"
        if answer.get("finish"):
            return "finish"
        return answer["name"]
    return (
        next(k for k in answer if k not in {"measurements", "caveats"})
        + "="
        + str(answer[next(k for k in answer if k not in {"measurements", "caveats"})])
    )


def symbols(row):
    context = json.loads(row["messages"][1]["content"])
    if row["kind"] == "routing":
        return {s["symbol"].removesuffix(".IS") for s in context.get("sources", [])}
    text = row["messages"][1]["content"]
    return {s for s in EVALUATION if s + ".IS" in text or f" {s} " in f" {row['question']} "}


def planned_positions(context, answer):
    menu = context["available_inputs"]
    options = context.get("parameter_options_by_input", {})
    windows = context.get("may_narrow_window", [])
    grants = [
        {"name": item["name"], "request": item["arguments"]["request"]}
        | ({"parameter_options": options[str(i)]} if str(i) in options else {})
        | ({"flexible_window": True} if i in windows else {})
        for i, item in enumerate(menu)
    ]
    indices = grant_indices(
        {"as_of": context["as_of"], "grants": grants},
        answer["name"],
        answer["arguments"]["request"],
    )
    return [
        i
        for i in indices
        if menu[i]["arguments"]["attempt_id"] == answer["arguments"]["attempt_id"]
    ]


def report(directory, *, allow_shared_disclosure=True, legacy_issuer_screen=True):
    rows = {}
    for path in sorted(directory.glob("*.jsonl")):
        with path.open(encoding="utf-8") as stream:
            rows[path.stem] = [json.loads(line) for line in stream]
    problems = []
    summary = {}
    seen = Counter()
    questions = {
        split: {r["question"] for name, rs in rows.items() if name.endswith(split) for r in rs}
        for split in ("train", "valid")
    }
    for overlap in sorted(questions["train"] & questions["valid"]):
        problems.append(f"validation question also in training: {overlap}")
    for name, items in rows.items():
        labels = Counter()
        positions = Counter()
        sizes = []
        for row in items:
            key = json.dumps(row["messages"], sort_keys=True)
            seen[key] += 1
            try:
                labels[label(row)] += 1
            except (ValueError, KeyError, StopIteration):
                problems.append(f"{name} case {row['case']}: target is not a valid object")
                continue
            size = len(json.dumps({"messages": row["messages"][:-1]}).encode())
            sizes.append(size)
            if row["kind"] == "routing" and size > MAX_PROMPT_BYTES:
                problems.append(f"{name} case {row['case']}: prompt {size} bytes")
            leaked = symbols(row) & EVALUATION if legacy_issuer_screen else set()
            disclosure = (
                "start_disclosure_reaction" in row["messages"][1]["content"]
                or "majority_above_benchmark" in row["messages"][-1]["content"]
            )
            used_shared = allow_shared_disclosure and leaked <= SHARED and disclosure
            if leaked and not used_shared:
                problems.append(
                    f"{name} case {row['case']}: evaluation instruments {sorted(leaked)}"
                )
            if row["kind"] == "routing":
                answer = json.loads(row["messages"][-1]["content"])
                if "name" in answer:
                    context = json.loads(row["messages"][1]["content"])
                    if context.get("tool", {}).get("name") == "run_backtest":
                        if answer != {
                            "name": "run_backtest",
                            "arguments": {"study_id": context["study_id"]},
                        }:
                            problems.append(f"{name} case {row['case']}: invalid enrolled backtest")
                        continue
                    menu = context["available_inputs"]
                    if context.get("parameter_options_by_input") or context.get(
                        "may_narrow_window"
                    ):
                        choices = planned_positions(context, answer)
                    else:
                        choices = [i for i, item in enumerate(menu) if item == answer]
                    if len(choices) != 1:
                        problems.append(f"{name} case {row['case']}: ambiguous or invalid offer")
                    else:
                        positions[f"{choices[0]}/{len(menu)}"] += 1
        summary[name] = {
            "examples": len(items),
            "targets": dict(sorted(labels.items())),
            "target_position/menu": dict(sorted(positions.items())),
            "prompt_bytes": [min(sizes, default=0), max(sizes, default=0)],
        }
    duplicates = sum(count - 1 for count in seen.values() if count > 1)
    if duplicates:
        problems.append(f"{duplicates} duplicate examples")
    return summary, problems


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    args = parser.parse_args()
    summary, problems = report(args.corpus)
    manifest = json.loads((args.corpus / "manifest.json").read_text())
    print(
        json.dumps(
            {
                "commit": manifest["commit"],
                "outcomes": manifest["outcomes"],
                "files": summary,
                "problems": problems,
            },
            indent=1,
            ensure_ascii=False,
        )
    )
    sys.exit(1 if problems else 0)
