"""Check production-format supervision against its original retained MCP workspace."""

import argparse
from collections import Counter
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from uuid import UUID
from zoneinfo import ZoneInfo

from enrolled_plan import normalize_question, verify_bound_semantics
from interpretation_pairs import variants
from interpretation_report import report as interpretation_report
from jsonschema import FormatChecker, validate
from mcp_server import _SCHEMAS
from routing_notebook import INTERPRETATION_BUDGETS, TOKENIZER_CONTRACT
from routing_report import report as routing_report
from routing_trainer import encode, load_tokenizer, serialize_target, training_profile

from harns.application.model_routing import (
    SETTINGS,
    authorize,
    grant_indices,
    proposal_json,
    question_grants,
)
from harns.application.snapshots import canonical_json
from harns.application.study_interpretation import _verified_response
from harns.application.verification import artifact_ref, read_json
from harns.interfaces.desktop_api import DesktopAPI

PRICE_PATH_LABELS = {"endpoint_vs_window", "majority_above_benchmark"}
TRAIN_LABEL_COVERAGE = {
    "endpoint_vs_window": {"equal", "within_window_more", "unavailable"},
    "majority_above_benchmark": {"all_horizons", "some_horizons", "no_horizon"},
}


def read_ref(store, reference):
    return store.read(artifact_ref(reference))


def expected_turn(prompt, row):
    messages = row["messages"]
    if (
        messages[:-1] != prompt["messages"]
        or set(messages[-1]) != {"role", "content"}
        or messages[-1]["role"] != "assistant"
    ):
        raise ValueError("supervision messages differ from the retained production prompt")
    return canonical_json({"text": messages[-1]["content"], "finish_reason": "stop"})


def verify_route(row, trace, store):
    scope, question = trace["scope"], trace["question"]
    if question != row["question"]:
        raise ValueError("question differs from receipt")
    allowed = question_grants(question, scope)
    verify_bound_semantics(question, scope, allowed, row.get("intent"))
    for step in trace.get("steps", [trace]):
        prompt = read_json(read_ref(store, step["prompt"]))
        if row["messages"][:-1] != prompt["messages"]:
            continue
        answer = expected_turn(prompt, row)
        action = proposal_json(answer)
        if canonical_json(action) != canonical_json(
            proposal_json(read_ref(store, step["proposal"]))
        ):
            raise ValueError("target differs from the retained controller proposal")
        if canonical_json(action) == b'{"refuse":true}':
            if trace["reason"] != "model_refused" or allowed or step["executed"]:
                raise ValueError("refusal contradicts the retained authority")
        elif canonical_json(action) == b'{"finish":true}':
            if step.get("finished") is not True or trace["reason"] != "human_review_pending":
                raise ValueError("finish has no completed multi-study receipt")
        else:
            name, args = authorize(
                answer,
                scope,
                UUID(trace["attempt_id"]),
                _SCHEMAS,
                ZoneInfo(trace["market_timezone"]),
            )
            validate(args, _SCHEMAS[name], format_checker=FormatChecker())
            if (
                not set(grant_indices(scope, name, args["request"])) & allowed
                or step["tool"] != name
                or step["arguments"] != args
                or not step["executed"]
            ):
                raise ValueError("target call differs from the authorized MCP execution")
        return step
    raise ValueError("no retained routing prompt matches the training row")


def verified_rows(directory, name, manifest):
    payload = (directory / name).read_bytes()
    files = {path.replace("\\", "/"): digest for path, digest in manifest["files"].items()}
    if sha256(payload).hexdigest() != files.get(name):
        raise ValueError(f"{name}: file digest differs")
    return (read_json(line) for line in payload.splitlines())


def validate_corpora(
    routing,
    routing_workspace,
    pairs,
    pairs_workspace,
    tokenizer=None,
    *,
    require_intent=False,
):
    manifests = {
        directory: (directory / "manifest.json").read_bytes() for directory in (routing, pairs)
    }
    route_manifest, pair_manifest = (read_json(manifests[path]) for path in (routing, pairs))
    route_summary, route_problems = routing_report(routing)
    interpretation_summary, interpretation_problems = interpretation_report(pairs)
    if route_problems or interpretation_problems:
        raise ValueError("\n".join([*route_problems, *interpretation_problems]))
    for workspace in {routing_workspace, pairs_workspace}:
        if not (workspace / "harns.sqlite").is_file():
            raise ValueError("use restored copies of the corpus recording workspaces")
    route_api = DesktopAPI(routing_workspace)
    pair_api = DesktopAPI(pairs_workspace)

    @lru_cache
    def trace(api, identity):
        saved = api._research.get_run(UUID(identity))
        value = read_json(api._artifacts.read(saved.report))
        if value["workflow"] != "model_directed_event_study_v2":
            raise ValueError("expected a retained event-study routing receipt")
        return value

    @lru_cache
    def verified_source(identity):
        return pair_api._study_evidence.get(UUID(identity))["bundle"]

    @lru_cache
    def siblings(identity):
        return tuple(
            canonical_json(bundle) for bundle in variants(verified_source(identity), pair_api)
        )

    question_splits = {}
    family_splits = {}

    def check_declared_family(row, split):
        if require_intent and (
            not isinstance(row.get("intent"), list)
            or row.get("language") not in {"tr", "en"}
            or not isinstance(row.get("family"), str)
            or not row["family"].strip()
        ):
            raise ValueError("reviewed intent, language and family are required")
        question = normalize_question(row["question"])
        if question_splits.setdefault(question, split) != split:
            raise ValueError("normalized wording crosses train and validation")
        family = row.get("family")
        if family is not None and family_splits.setdefault(family, split) != split:
            raise ValueError("declared source family crosses train and validation")

    counts = Counter()
    economic_splits = {}
    language_counts = Counter()
    real_sources = {"train": set(), "valid": set()}
    route_cases = {"train": set(), "valid": set()}
    for split in ("train", "valid"):
        for row in verified_rows(routing, f"routing-{split}.jsonl", route_manifest):
            if (row["kind"], row["split"]) != ("routing", split):
                raise ValueError("routing kind or split mismatch")
            check_declared_family(row, split)
            step = verify_route(row, trace(route_api, row["receipt"]), route_api._artifacts)
            if step.get("executed"):
                identity = canonical_json([step["tool"], step["arguments"]["request"]])
                if economic_splits.setdefault(identity, split) != split:
                    raise ValueError(
                        "identical authorized economic request crosses train and validation"
                    )
            if "language" in row:
                language_counts[split, row["language"]] += 1
            route_cases[split].add(row["receipt"])
            counts[split, "routing"] += 1
            if tokenizer is not None:
                msgs = row["messages"]
                target = serialize_target(
                    proposal_json(
                        canonical_json(
                            {
                                "text": msgs[-1]["content"],
                                "finish_reason": "stop",
                            }
                        )
                    )
                )
                encode(
                    tokenizer,
                    {
                        "messages": [*msgs[:-1], msgs[-1] | {"content": target}],
                        "max_new_tokens": SETTINGS["max_tokens"],
                    },
                    6144,
                )
        for row, proof in zip(
            verified_rows(pairs, f"interpretation-{split}.jsonl", pair_manifest),
            verified_rows(pairs, f"verification/{split}.jsonl", pair_manifest),
            strict=True,
        ):
            check_declared_family(row, split)
            value = trace(pair_api, row["receipt"])
            if value["question"] != row["question"] or value["reason"] != "human_review_pending":
                raise ValueError("interpretation receipt question or completion differs")
            verify_bound_semantics(
                value["question"],
                value["scope"],
                question_grants(value["question"], value["scope"]),
                row.get("intent"),
            )
            identities = {
                step["study_run_id"]
                for step in value.get("steps", [value])
                if step.get("interpretation", {}).get("state") == "verified"
            }
            source = row["source_case"]
            if source not in identities:
                raise ValueError("interpretation has no matching verified study in the receipt")
            bundle = proof["bundle"]
            answer = read_json(row["messages"][-1]["content"].encode("utf-8"))
            (field,) = answer.keys() - {"measurements", "caveats"}
            first = bundle["evidence"][0]["source_refs"]
            # Durable report IDs differ when the same economics are recorded for new wording.
            identity = canonical_json(
                [
                    field,
                    bundle["as_of"],
                    {
                        key: val
                        for key, val in first.items()
                        if key.endswith("snapshot_id") or key.endswith("snapshot_ids")
                    },
                    bundle.get("measurement_assumptions"),
                ]
            )
            if economic_splits.setdefault(identity, split) != split:
                raise ValueError("shared interpretation source family crosses train and validation")
            if row["counterfactual"]:
                if field not in PRICE_PATH_LABELS or canonical_json(bundle) not in siblings(source):
                    raise ValueError(
                        "counterfactual does not reproduce from the retained price path"
                    )
            elif bundle != verified_source(source):
                raise ValueError("interpretation evidence differs from the reproduced study")
            else:
                real_sources[split].add(identity)
            if (
                _verified_response(
                    canonical_json(
                        {"text": row["messages"][-1]["content"], "finish_reason": "stop"}
                    ),
                    bundle,
                )[0]
                != "verified"
            ):
                raise ValueError("production interpretation parser or verifier rejected the target")
            counts[split, "interpretation"] += 1
            if tokenizer is not None:
                encode(tokenizer, row | {"max_new_tokens": INTERPRETATION_BUDGETS[field]}, 6144)
    if len(counts) != 4 or route_cases["train"] & route_cases["valid"]:
        raise ValueError("empty category split or shared routing receipts")
    if any((path / "manifest.json").read_bytes() != raw for path, raw in manifests.items()):
        raise ValueError("corpus manifest changed during validation")
    train_labels = interpretation_summary["train"]
    missing = {
        field: sorted(labels - train_labels.get(field, {}).keys())
        for field, labels in TRAIN_LABEL_COVERAGE.items()
        if labels - train_labels.get(field, {}).keys()
    }
    return {
        "schema": "harns.production-corpus-validation/1",
        "corpus_manifest_sha256": {
            kind: sha256(manifests[path]).hexdigest()
            for kind, path in (("routing", routing), ("interpretation", pairs))
        },
        "counts": {f"{split}:{kind}": count for (split, kind), count in counts.items()},
        "routing_languages": {
            f"{split}:{label}": n for (split, label), n in language_counts.items()
        },
        "independent_interpretation_inputs": {
            split: len(ids) for split, ids in real_sources.items()
        },
        "missing_training_labels": missing,
        "routing": route_summary,
        "interpretation": interpretation_summary,
        "tokenizer_verified": tokenizer is not None,
    }


if __name__ == "__main__":
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("routing", "routing-workspace", "pairs", "pairs-workspace", "tokenizer"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--require-reviewed-intent", action="store_true")
    parser.add_argument("--tokenizer-contract", type=Path)
    args = parser.parse_args()
    try:
        contract = TOKENIZER_CONTRACT
        if args.tokenizer_contract is not None:
            contract = read_json(args.tokenizer_contract.read_bytes())
            base, revision, _ = training_profile(
                {
                    "base": contract["base"],
                    "revision": contract["revision"],
                    "precision": "bf16",
                }
            )
            tokenizer = load_tokenizer(args.tokenizer, contract, base, revision)
        else:
            tokenizer = load_tokenizer(args.tokenizer, contract)
        summary = validate_corpora(
            args.routing,
            args.routing_workspace,
            args.pairs,
            args.pairs_workspace,
            tokenizer,
            require_intent=args.require_reviewed_intent,
        )
    except (ValueError, OSError, KeyError, TypeError) as error:
        parser.exit(1, f"Corpus validation failed: {error}\n")
    print(json.dumps(summary, indent=2))
