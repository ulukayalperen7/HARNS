"""Check production-format supervision against its original retained MCP workspace."""

import argparse
from collections import Counter, defaultdict
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from uuid import UUID
from zoneinfo import ZoneInfo

from corpus_exclusions import CorpusExclusions
from enrolled_plan import (
    CrossSplitWording,
    normalize_question,
    verify_bound_semantics,
    verify_semantics,
)
from interpretation_pairs import variants
from interpretation_report import report as interpretation_report
from jsonschema import FormatChecker, validate
from mcp_server import _SCHEMAS
from route_study import replay_grounded_answer
from routing_notebook import INTERPRETATION_BUDGETS, TOKENIZER_CONTRACT
from routing_report import report as routing_report
from routing_report import symbols as routing_symbols
from routing_trainer import encode, load_tokenizer, serialize_target, training_profile

from harns.application.course_workflow import CourseWorkflow
from harns.application.model_routing import (
    SETTINGS,
    authorize,
    grant_indices,
    proposal_json,
    question_grants,
    scope_digest,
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
    if row.get("intent") is not None and trace["reason"] in {
        "human_review_pending",
        "study_quality_or_lifecycle_blocked",
    }:
        actual = [
            {"name": step["tool"], "request": step["arguments"]["request"]}
            for step in trace.get("steps", [trace])
            if step.get("executed")
        ]
        verify_semantics(question, actual, row["intent"], ordered=True)
    if trace["reason"] == "study_quality_or_lifecycle_blocked" and trace.get("final_answer"):
        raise ValueError("withheld evidence cannot produce a grounded answer")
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


def check_episode_metadata(episodes, row, *, routing=False):
    identity = row["receipt"]
    fields = (
        "question",
        "split",
        "language",
        "family",
        "intent",
        "id",
        "followup_of",
        "evidence_kind",
    )
    metadata = canonical_json({key: row[key] for key in fields if key in row})
    expected = episodes.setdefault(identity, metadata) if routing else episodes.get(identity)
    if expected != metadata:
        raise ValueError("episode metadata differs from verified routing supervision")


def record_episode_turn(turns, identity, kind, ref):
    turn = (kind, ref["digest"])
    if turn in turns[identity]:
        raise ValueError("duplicate verified episode turn")
    turns[identity].add(turn)


def require_complete_episodes(episodes, turns):
    for identity, trace in episodes.items():
        steps = trace.get("steps", [trace])
        required = {("routing", step["prompt"]["digest"]) for step in steps}
        if trace["reason"] == "human_review_pending" and "answer_language" in trace["scope"]:
            required.add(("final", trace["final_prompt"]["digest"]))
            required.update(
                ("reference", step["interpretation"]["request"]["digest"])
                for step in steps
                if step.get("executed")
            )
        if turns[identity] != required:
            raise ValueError("verified supervision does not cover the complete retained episode")


def verify_strategy(row, trace, api):
    scope, store = trace["scope"], api._artifacts
    attempt = trace["attempt_id"]
    args = {"study_id": attempt}
    action = {"name": "run_backtest", "arguments": args}
    prompt = read_json(read_ref(store, trace["prompt"]))
    if (
        trace["question"] != row["question"]
        or question_grants(row["question"], scope)
        or trace["reason"] != "human_review_pending"
        or not trace["executed"]
        or not trace["authorized"]
        or row.get("intent") != [{"name": "run_backtest", "request": scope["strategy"]}]
        or proposal_json(expected_turn(prompt, row)) != action
        or proposal_json(read_ref(store, trace["proposal"])) != action
        or trace["tool"] != "run_backtest"
        or trace["arguments"] != args
    ):
        raise ValueError("strategy target differs from the verified enrolled scope")
    verified = CourseWorkflow(api._workspace).inspect(UUID(attempt))
    steps = trace["strategy_steps"]
    ordered = ("preview_course_study", "run_backtest", "explain_course_study")
    if tuple(step["tool"] for step in steps) != ordered or not verified["requires_local_human"]:
        raise ValueError("strategy receipts differ from the authorized workflow")
    for step in steps:
        retained = read_json(read_ref(store, step["result"]))
        if retained.get("ok") is not True or not any(
            r["action"] == step["tool"] and r in verified["receipts"]
            for r in retained["data"]["receipts"]
        ):
            raise ValueError("strategy receipt no longer replays")
    return trace


def verify_prior(row, value, enrolled, find_trace, api):
    prior_ref = value.get("prior_research")
    if "followup_of" not in row:
        if prior_ref is not None:
            raise ValueError("unlabeled follow-up in routing supervision")
        return
    prior = enrolled.get(row["followup_of"])
    if (
        not prior
        or not prior_ref
        or prior[:2] != (row["split"], row["family"])
        or prior[2] != prior_ref["receipt_id"]
    ):
        raise ValueError("follow-up differs from its retained family and parent")
    parent = find_trace(api, prior[2])
    question = parent["question"]
    answer = replay_grounded_answer(api, parent)
    retained = (prior_ref["question"], prior_ref["answer"])
    if (
        scope_digest(parent["scope"]) != scope_digest(value["scope"])
        or parent["scope"]["question_binding"]["grants"]
        != value["scope"]["question_binding"]["grants"]
        or retained not in {(question, answer), (question[:400], answer[:1500])}
    ):
        raise ValueError("follow-up prior answer or authority failed replay")


def validate_corpora(
    routing,
    routing_workspace,
    pairs,
    pairs_workspace,
    tokenizer=None,
    *,
    require_intent=False,
    protected_index=None,
):
    if (pairs is None) != (pairs_workspace is None):
        raise ValueError("provide both paired paths or neither")
    directories = (routing,) if pairs is None else (routing, pairs)
    manifests = {directory: (directory / "manifest.json").read_bytes() for directory in directories}
    route_manifest = read_json(manifests[routing])
    pair_manifest = read_json(manifests[pairs]) if pairs is not None else None
    exclusions = CorpusExclusions(protected_index)
    route_summary, route_problems = routing_report(
        routing,
        allow_shared_disclosure=not require_intent,
        legacy_issuer_screen=not exclusions.versioned,
    )
    interpretation_summary, interpretation_problems = (
        interpretation_report(pairs) if pairs is not None else ({}, [])
    )
    if route_problems or interpretation_problems:
        raise ValueError("\n".join([*route_problems, *interpretation_problems]))
    for workspace in {routing_workspace, pairs_workspace} - {None}:
        if not (workspace / "harns.sqlite").is_file():
            raise ValueError("use restored copies of the corpus recording workspaces")
    route_api = DesktopAPI(routing_workspace)
    pair_api = DesktopAPI(pairs_workspace) if pairs_workspace is not None else None

    @lru_cache
    def trace(api, identity):
        saved = api._research.get_run(UUID(identity))
        value = read_json(api._artifacts.read(saved.report))
        if value["workflow"] not in {
            "model_directed_event_study_v2",
            "model_directed_strategy_comparison_v1",
        }:
            raise ValueError("expected a retained production routing receipt")
        return value

    @lru_cache
    def verified_source(identity):
        return pair_api._study_evidence.get(UUID(identity))["bundle"]

    @lru_cache
    def replay_grounded(identity):
        return replay_grounded_answer(route_api, trace(route_api, identity))

    @lru_cache
    def siblings(identity):
        return tuple(
            canonical_json(bundle) for bundle in variants(verified_source(identity), pair_api)
        )

    question_splits = {}
    family_splits = {}
    episode_metadata = {}
    episodes = {}
    episode_turns = defaultdict(set)
    wording = CrossSplitWording()

    def check_declared_family(row, split):
        if require_intent and (
            not isinstance(row.get("intent"), list)
            or row.get("language") not in {"tr", "en"}
            or not isinstance(row.get("family"), str)
            or not row["family"].strip()
        ):
            raise ValueError("reviewed intent, language and family are required")
        question = normalize_question(row["question"])
        family = row.get("family")
        exclusions.verify_question(question, family)
        if question_splits.setdefault(question, split) != split:
            raise ValueError("normalized wording crosses train and validation")
        if require_intent:
            wording.add(question, split)
        if family is not None and family_splits.setdefault(family, split) != split:
            raise ValueError("declared source family crosses train and validation")

    counts = Counter()
    supplemental = Counter()
    economic_splits = {}
    language_counts = Counter()
    real_sources = {"train": set(), "valid": set()}
    route_cases = {"train": set(), "valid": set()}
    enrolled_receipts = {}
    for split in ("train", "valid"):
        for row in verified_rows(routing, f"routing-{split}.jsonl", route_manifest):
            if (row["kind"], row["split"]) != ("routing", split):
                raise ValueError("routing kind or split mismatch")
            check_declared_family(row, split)
            value = trace(route_api, row["receipt"])
            strategy = value["workflow"] == "model_directed_strategy_comparison_v1"
            step = (
                verify_strategy(row, value, route_api)
                if strategy
                else verify_route(row, value, route_api._artifacts)
            )
            grants = value["scope"].get("grants", [])
            symbols = routing_symbols(row)
            if strategy:
                settings = value["scope"]["strategy"]
                ids = [settings["target"], settings["benchmark"], *settings["peers"]]
                symbols = {route_api._research.get_snapshot(UUID(k)).symbol for k in ids}
                grants = [
                    {
                        "request": {
                            "snapshot_ids": ids,
                            "parameters": {"as_of": settings["as_of"]},
                            "evidence": settings.get("evidence"),
                        }
                    }
                ]
            exclusions.verify_scope(
                symbols,
                grants,
                route_api._research.get_snapshot,
            )
            verify_prior(row, value, enrolled_receipts, trace, route_api)
            if (case_id := row.get("id")) is not None:
                enrollment = (split, row["family"], row["receipt"])
                if enrolled_receipts.setdefault(case_id, enrollment) != enrollment:
                    raise ValueError("enrolled identity maps to more than one routing receipt")
            check_episode_metadata(episode_metadata, row, routing=True)
            if require_intent:
                episodes[row["receipt"]] = value
                record_episode_turn(episode_turns, row["receipt"], "routing", step["prompt"])
            if step.get("executed"):
                request = value["scope"]["strategy"] if strategy else step["arguments"]["request"]
                identity = canonical_json([step["tool"], request])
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
        for kind in ("reference", "final"):
            name = f"{kind}-{split}.jsonl"
            if name not in route_manifest["files"]:
                continue
            for row in verified_rows(routing, name, route_manifest):
                check_declared_family(row, split)
                check_episode_metadata(episode_metadata, row)
                value = trace(route_api, row["receipt"])
                if (
                    row["kind"] != kind
                    or row["split"] != split
                    or value["question"] != row["question"]
                    or value["scope"].get("answer_language") != row.get("language")
                    or value["reason"] != "human_review_pending"
                ):
                    raise ValueError("grounded supervision differs from its receipt")
                if kind == "final":
                    replay_grounded(row["receipt"])
                    refs = [(value["final_prompt"], value["final_response"])]
                else:
                    refs = [
                        (entry["request"], entry["response"])
                        for step in value.get("steps", [value])
                        if (entry := step.get("interpretation"))
                        and entry["state"] == "verified"
                        and entry["prompt_version"].endswith("/reference")
                    ]
                    replay_grounded(row["receipt"])
                budget = None
                for prompt_ref, response_ref in refs:
                    prompt = read_json(read_ref(route_api._artifacts, prompt_ref))
                    if prompt["messages"] != row["messages"][:-1]:
                        continue
                    if expected_turn(prompt, row) != read_ref(route_api._artifacts, response_ref):
                        raise ValueError("grounded target differs from the verified response")
                    if require_intent:
                        record_episode_turn(episode_turns, row["receipt"], kind, prompt_ref)
                    budget = prompt["settings"]["max_tokens"]
                    break
                if budget is None:
                    raise ValueError("no retained prompt matches grounded supervision")
                if tokenizer is not None:
                    encode(tokenizer, row | {"max_new_tokens": budget}, 6144)
                supplemental[split, kind] += 1
        if pairs is None:
            continue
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
    if require_intent:
        require_complete_episodes(episodes, episode_turns)
    if pairs is None and (
        not require_intent
        or any(
            not supplemental[split, kind]
            for split in ("train", "valid")
            for kind in ("reference", "final")
        )
    ):
        raise ValueError(
            "standalone planning requires reviewed intent and grounded turns in both splits"
        )
    if (
        len(counts) != (4 if pairs is not None else 2)
        or route_cases["train"] & route_cases["valid"]
    ):
        raise ValueError("empty category split or shared routing receipts")
    if any((path / "manifest.json").read_bytes() != raw for path, raw in manifests.items()):
        raise ValueError("corpus manifest changed during validation")
    train_labels = interpretation_summary.get("train", {})
    missing = {
        field: sorted(labels - train_labels.get(field, {}).keys())
        for field, labels in TRAIN_LABEL_COVERAGE.items()
        if pairs is not None and labels - train_labels.get(field, {}).keys()
    }
    return {
        "schema": "harns.production-corpus-validation/1",
        "corpus_manifest_sha256": {
            kind: sha256(manifests[path]).hexdigest()
            for kind, path in (("routing", routing), ("interpretation", pairs))
            if path is not None
        },
        "counts": {f"{split}:{kind}": count for (split, kind), count in counts.items()},
        "supplemental_counts": {
            f"{split}:{kind}": count for (split, kind), count in supplemental.items()
        },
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
    for name in ("routing", "routing-workspace", "tokenizer"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    for name in ("pairs", "pairs-workspace"):
        parser.add_argument(f"--{name}", type=Path)
    parser.add_argument("--require-reviewed-intent", action="store_true")
    parser.add_argument(
        "--protected-index", type=Path, help="Private instructor and test exclusion index"
    )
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
            protected_index=read_json(args.protected_index.read_bytes())
            if args.protected_index
            else None,
        )
    except (ValueError, OSError, KeyError, TypeError) as error:
        parser.exit(1, f"Corpus validation failed: {error}\n")
    print(json.dumps(summary | {"tokenizer_contract": contract}, indent=2))
