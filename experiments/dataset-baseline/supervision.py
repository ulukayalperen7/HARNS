"""Render controller-supervised turns in the same format as the pilot evaluator."""

import argparse
from pathlib import Path

from audit import check_splits, load_rows
from corpus import freeze
from evaluate import trial

from harns.application.snapshots import canonical_json


def examples(row):
    replies = [row["target"]] if row["call"] is None else [row["call"], row["target"]]
    responses = iter(replies)
    transcript = trial(row, lambda _: canonical_json(next(responses)).decode())
    if not transcript["correct"]:
        raise ValueError(f"Controller target failed for {row['id']}")
    for prompt, answer in transcript["turns"]:
        yield {"messages": [*prompt, {"role": "assistant", "content": answer}]}


def export(directory, output):
    freeze(directory)
    partitions = {s: load_rows(directory / f"{s}.jsonl") for s in ("train", "validation", "test")}
    check_splits(partitions)
    output.mkdir(parents=True, exist_ok=True)
    for name, filename in [("train", "train.jsonl"), ("validation", "valid.jsonl")]:
        # Route prompts for candidate audits sharing the same scope may be identical.
        unique = dict.fromkeys(
            canonical_json(example) for row in partitions[name] for example in examples(row)
        )
        data = b"".join(record + b"\n" for record in unique)
        path = output / filename
        if path.exists():
            if path.read_bytes() != data:
                raise ValueError("Frozen supervision differs")
        else:
            with path.open("xb") as f:
                f.write(data)
        print(filename, len(unique))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    export(args.directory, args.output)
