"""Replay corpus targets and model-visible prompts against the private verification bundles."""

import argparse
import json
import re
from collections import Counter, defaultdict
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from interpretation_pairs import messages, seal, window_counts
from routing_corpus import DATES, DISCLOSURE_SYMBOL, TRAIN, VALID, VALID_QUESTIONS
from routing_report import EVALUATION, SHARED

from harns.application import disclosure_evidence
from harns.application.snapshots import canonical_json
from harns.application.study_interpretation import INTERPRETATION_POLICIES

HELD_OUT_DISCLOSURE = {
    wording.format(s=DISCLOSURE_SYMBOL, d=day)
    for wording in VALID_QUESTIONS["disclosure-reaction"]
    for day in DATES
}


def report(directory):
    manifest = json.loads((directory / "manifest.json").read_bytes())
    problems = []
    files = {name.replace("\\", "/"): digest for name, digest in manifest["files"].items()}
    if len(files) != len(manifest["files"]):
        problems.append("ambiguous manifest file paths")
    summary = {}
    seen = set()
    questions = {}
    sources = {}
    snapshot_symbols = {}
    disclosure_inputs = set()
    enrolled = manifest.get("enrolled_plan") is True
    for split, pool in (("train", TRAIN), ("valid", VALID)):
        paths = (
            directory / f"interpretation-{split}.jsonl",
            directory / f"verification/{split}.jsonl",
        )
        for path in paths:
            key = path.relative_to(directory).as_posix()
            if sha256(path.read_bytes()).hexdigest() != files.get(key):
                problems.append(f"{key}: file digest differs")
        labels = defaultdict(Counter)
        originals = {}
        siblings = set()
        with paths[0].open(encoding="utf-8") as rows, paths[1].open(encoding="utf-8") as proofs:
            for index, (line, proof) in enumerate(zip(rows, proofs, strict=True), 1):
                try:
                    row, audit = json.loads(line), json.loads(proof)
                    bundle, symbols = audit["bundle"], audit["symbols"]
                    policy = INTERPRETATION_POLICIES[bundle["policy_id"]]
                    question, source = row["question"], row["source_case"]
                    if (
                        row["split"] != split
                        or row["kind"] != "interpretation"
                        or source != bundle["run_id"]
                        or type(row["counterfactual"]) is not bool
                    ):
                        raise ValueError("source or split binding differs")
                    if (
                        questions.setdefault(question, split) != split
                        or sources.setdefault(source, split) != split
                    ):
                        raise ValueError("train/valid overlap")
                    if bundle != seal(deepcopy(bundle)):
                        raise ValueError("evidence row identity or bound proposal differs")
                    expected = messages(bundle, audit["request"], question)
                    if row["messages"] != expected:
                        raise ValueError(
                            "messages differ from the production prompt or uniquely verified target"
                        )
                    key = canonical_json(expected)
                    if key in seen:
                        raise ValueError("duplicate messages")
                    seen.add(key)
                    refs = bundle["evidence"][0]["source_refs"]
                    ids = refs.get("snapshot_ids") or [refs["stock_snapshot_id"]]
                    if symbols.keys() != set(ids) or any(
                        r["source_refs"] != refs for r in bundle["evidence"]
                    ):
                        raise ValueError("snapshot identities differ")
                    if any(snapshot_symbols.setdefault(i, symbols[i]) != symbols[i] for i in ids):
                        raise ValueError("snapshot mapped to multiple instruments")
                    instruments = {s.removesuffix(".IS") for s in symbols.values()}
                    disclosed = bundle["policy_id"] == disclosure_evidence.POLICY_ID
                    allowed = instruments - EVALUATION if enrolled else set(pool)
                    if disclosed and not enrolled:
                        if symbols[ids[0]].removesuffix(".IS") != DISCLOSURE_SYMBOL:
                            raise ValueError("unexpected disclosure instrument")
                        pinned = tuple((i, symbols[i]) for i in ids)
                        if split == "train":
                            if question in HELD_OUT_DISCLOSURE:
                                raise ValueError("held-out disclosure wording in training")
                            disclosure_inputs.add(pinned)
                            allowed |= SHARED
                        elif not manifest.get("shared_disclosure_validation", True):
                            raise ValueError("disclosure is outside the validation instrument pool")
                        elif row["counterfactual"] or question not in HELD_OUT_DISCLOSURE:
                            raise ValueError("disclosure validation requires real held-out wording")
                        elif pinned in disclosure_inputs:
                            # The retained filing also uses a training-pool sector peer.
                            allowed |= instruments
                        else:
                            raise ValueError("validation filing inputs differ from training")
                    mentioned = set(
                        re.findall(
                            r"(?<![A-Za-z0-9])[A-Z][A-Z0-9]{3,6}(?![A-Za-z0-9])",
                            question + " " + expected[1]["content"],
                        )
                    )
                    leaked = (
                        instruments | (mentioned & (EVALUATION | set(TRAIN) | set(VALID)))
                    ) - allowed
                    if leaked:
                        raise ValueError(f"out-of-split instruments {sorted(leaked)}")
                    answer = json.loads(expected[-1]["content"])
                    label = answer[policy.conclusion]
                    binding = (
                        question,
                        row["case"],
                        row["receipt"],
                        bundle["policy_id"],
                        bundle.get("as_of"),
                        bundle.get("measurement_assumptions"),
                        refs,
                        symbols,
                        audit["request"],
                    )
                    if row["counterfactual"]:
                        original, original_label, counts = originals[source]
                        if window_counts(bundle) != counts:
                            raise ValueError("completion or exclusion counts differ from source")
                        if (
                            binding != original
                            or label == original_label
                            or (source, label) in siblings
                        ):
                            raise ValueError(
                                "counterfactual is not a distinct label for its source"
                            )
                        siblings.add((source, label))
                    elif source in originals:
                        raise ValueError("duplicate real source")
                    else:
                        originals[source] = binding, label, window_counts(bundle)
                    labels[policy.conclusion]["null" if label is None else label] += 1
                except (TypeError, ValueError, KeyError, IndexError) as exc:
                    problems.append(f"{split} line {index}: {exc}")
        if not originals:
            problems.append(f"{split}: empty split")
        summary[split] = dict(labels)
    return summary, problems


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    counts, problems = report(parser.parse_args().corpus)
    print(json.dumps({"policy_labels": counts, "problems": problems}, indent=1))
    raise SystemExit(bool(problems))
