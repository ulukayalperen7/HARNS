"""Evaluate interpretation on every held-out study with its approved evidence supplied."""

import argparse
import hashlib
import json
from pathlib import Path

from audit import load_rows
from corpus import freeze
from evaluate import parsed
from supervision import examples

from harns.application.local_runtime import interpretation_model_profile, run_interpretation_model
from harns.application.snapshots import canonical_json


def evaluate(directory, output, generate=run_interpretation_model, adapter=None):
    manifest = freeze(directory)
    profile = interpretation_model_profile()
    config = dict(
        manifest=manifest,
        model=profile,
        settings={"temperature": 0, "max_tokens": 256, "enable_thinking": False},
        evaluator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    )
    if adapter is not None:
        config["adapter"] = adapter
    output.mkdir(parents=True, exist_ok=False)
    (output / "config.json").write_bytes(canonical_json(config))
    exact = missing = incorrect = total = labels = correct = 0
    with (output / "predictions.jsonl").open("x") as stream:
        for row in load_rows(directory / "test.jsonl"):
            if row["mode"] != "study":
                continue
            # Render exactly the evidence turn used after successful routing.
            _, answer_turn = examples(row)
            prompt = answer_turn["messages"][:-1]
            request = dict(messages=prompt, settings=config["settings"], model=profile)
            raw = generate(canonical_json(request))
            response = json.loads(raw)
            answer = parsed(response["text"]) if response["finish_reason"] == "stop" else None
            print(
                json.dumps(
                    dict(id=row["id"], request=request, response=response), ensure_ascii=False
                ),
                file=stream,
                flush=True,
            )
            total += 1
            correct += canonical_json(answer) == canonical_json(row["target"])
            answer = answer if isinstance(answer, dict) else {}
            labels += "label" in answer and answer["label"] == row["target"]["label"]
            facts = answer.get("measurements")
            facts = facts if isinstance(facts, dict) else {}
            missing += len(row["evidence"].keys() - facts.keys())
            for key, value in facts.items():
                if key in row["evidence"] and canonical_json(value) == canonical_json(
                    row["evidence"][key]
                ):
                    exact += 1
                else:
                    incorrect += 1
    metrics = dict(
        studies=total,
        correct=correct,
        correct_labels=labels,
        exact_fields=exact,
        missing_fields=missing,
        unsupported_fields=incorrect,
    )
    (output / "metrics.json").write_bytes(canonical_json(metrics))
    print(json.dumps(metrics))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    evaluate(args.directory, args.output)
