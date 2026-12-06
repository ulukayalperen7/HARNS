"""Cross-check actual recorded assistant targets against the production MCP workflow."""

import json
import os
import sys
import unittest
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
from uuid import UUID
from zoneinfo import ZoneInfo

import test_model_routing
from mcp import Client
from route_study import route

from harns.analytics.technical_events import TechnicalEventConfig
from harns.application.model_routing import proposal_json
from harns.application.study_interpretation import _verified_response
from harns.application.technical_requests import TechnicalRequest
from harns.application.verification import artifact_ref

ROOT = Path(__file__).resolve().parents[2]
with patch.object(sys, "path", [str(ROOT / "experiments/model-training"), *sys.path]):
    from interpretation_pairs import PairOracle
    from routing_corpus import bind
    from routing_notebook import TOKENIZER_CONTRACT
    from routing_trainer import encode, load_tokenizer, serialize_target
    from validate_production_corpus import (
        check_episode_metadata,
        require_complete_episodes,
        validate_corpora,
        verify_route,
    )


class EpisodeMetadataTests(unittest.TestCase):
    def test_missing_finish_or_reference_rejects_grounded_episode(self):
        trace = {
            "reason": "human_review_pending",
            "scope": {"answer_language": "en"},
            "final_prompt": {"digest": "final"},
            "steps": [
                {
                    "executed": True,
                    "prompt": {"digest": "call"},
                    "interpretation": {"request": {"digest": "reference"}},
                },
                {"prompt": {"digest": "finish"}},
            ],
        }
        turns = {
            ("routing", "call"),
            ("routing", "finish"),
            ("reference", "reference"),
            ("final", "final"),
        }
        require_complete_episodes({"fixture": trace}, {"fixture": turns})
        for missing in (("routing", "finish"), ("reference", "reference")):
            with self.assertRaisesRegex(ValueError, "complete retained episode"):
                require_complete_episodes({"fixture": trace}, {"fixture": turns - {missing}})

    def test_grounded_rows_require_same_reviewed_intent_and_family_as_routing(self):
        row = {
            "receipt": "fixture",
            "question": "Compare the one- and three-session horizons.",
            "split": "train",
            "language": "en",
            "family": "fixture-family",
            "intent": [{"name": "start_technical", "request": {"horizons": [1, 3]}}],
        }
        episodes = {}
        with self.assertRaisesRegex(ValueError, "episode metadata"):
            check_episode_metadata(episodes, row)
        check_episode_metadata(episodes, row | {"kind": "routing"}, routing=True)
        for kind in ("reference", "final"):
            check_episode_metadata(episodes, row | {"kind": kind})
            for mismatch in (
                {"family": "unrelated-family"},
                {"intent": [{"name": "start_technical", "request": {"horizons": [1, 5]}}]},
                {"split": "valid"},
            ):
                with (
                    self.subTest(kind=kind, mismatch=mismatch),
                    self.assertRaisesRegex(ValueError, "episode metadata"),
                ):
                    check_episode_metadata(episodes, row | {"kind": kind} | mismatch)
        with self.assertRaisesRegex(ValueError, "episode metadata"):
            check_episode_metadata(episodes, row | {"family": "different"}, routing=True)


class ProductionContractTests(unittest.IsolatedAsyncioTestCase):
    async def test_bilingual_training_targets_use_the_real_mcp_and_interpretation_parsers(self):
        fixture = test_model_routing.RouteTests(
            "test_recorded_choice_real_stdio_evidence_and_review"
        )
        await fixture.asyncSetUp()
        self.addCleanup(fixture.temp.cleanup)
        store = fixture.api._artifacts

        def load(reference):
            return json.loads(store.read(artifact_ref(reference)))

        tokenizer_path = os.environ.get("HARNS_CONTRACT_TOKENIZER")
        tokenizer = (
            load_tokenizer(Path(tokenizer_path), TOKENIZER_CONTRACT) if tokenizer_path else None
        )
        archive = []

        async def sample(client, question, scope, gold, permitted):
            frozen = bind(question, scope, permitted)
            oracle = PairOracle(fixture.api)
            oracle.gold, oracle.scope, oracle.sources = gold, frozen, []
            fixture.model.generate = oracle
            result = await route(fixture.api, client, question, frozen)
            trace = result["trace"]
            self.assertEqual(
                trace["reason"], "human_review_pending" if permitted else "model_refused", trace
            )
            captures = []
            interpretations = iter(oracle.sources)
            routing_steps = iter(trace.get("steps", [trace]))
            for row in oracle.turns:
                msgs = row["messages"]
                if row["kind"] == "routing":
                    verify_route(row | {"question": question}, trace, store)
                    step = next(routing_steps)
                    request = load(step["prompt"])
                    response = load(step["proposal"])
                    output = proposal_json(store.read(artifact_ref(step["proposal"])))
                    model_target = serialize_target(output)
                    evidence = load(step["evidence"]) if step.get("evidence") else None
                    details = {
                        "mcp_response": load(step["mcp_response"])
                        if step.get("mcp_response")
                        else None,
                        "evidence_bundle": evidence,
                        "dispatched_arguments": step.get("dispatched_arguments"),
                    }
                else:
                    request, evidence = next(interpretations)
                    record = next(
                        step["interpretation"]
                        for step in trace.get("steps", [trace])
                        if step.get("study_run_id") == request["run_id"]
                    )
                    raw = store.read(artifact_ref(record["response"]))
                    response = json.loads(raw)
                    self.assertEqual(_verified_response(raw, evidence)[0], "verified")
                    model_target = msgs[-1]["content"]
                    details = {"evidence_bundle": evidence}
                self.assertEqual(msgs[:-1], request["messages"])
                self.assertEqual(json.loads(msgs[1]["content"])["question"], question)
                training = {
                    "messages": [*msgs[:-1], {"role": "assistant", "content": model_target}],
                    "max_new_tokens": request["settings"]["max_tokens"],
                }
                tokens = None
                if tokenizer is not None:
                    ids, start, label, decision = encode(tokenizer, training, 6144)
                    self.assertEqual(ids[-1], tokenizer.eos_token_id)
                    self.assertTrue(decision)
                    tokens = dict(
                        prompt=start,
                        assistant=len(ids) - start,
                        decision_positions=decision,
                        decision=label,
                        eos=ids[-1],
                    )
                captures.append(
                    {
                        "kind": row["kind"],
                        "request": request,
                        "response": response,
                        "supervision": training,
                        "token_counts": tokens,
                        **details,
                    }
                )
            archive.append({"question": question, "receipt": result["receipt"], "turns": captures})
            return trace

        async with Client(fixture.server) as client:
            questions = (
                "As of 2026-01-16, check the weekday pattern in SYN.IS across the two periods.",
                "2026-01-16 itibarıyla SYN.IS için hafta içi örüntüsünü iki dönemde karşılaştır.",
            )
            traces = [
                await sample(client, question, fixture.scope, {"grant": 1}, [1])
                for question in questions
            ]
            self.assertEqual(traces[0]["tool"], traces[1]["tool"])
            self.assertEqual(traces[0]["arguments"]["request"], traces[1]["arguments"]["request"])
            self.assertEqual(
                traces[0]["answer"]["holdout_pattern"], traces[1]["answer"]["holdout_pattern"]
            )
            await sample(
                client,
                "SYN.IS için 2026-01-16 sonrasındaki kapanışları kullan.",
                fixture.scope,
                {"grant": None},
                [],
            )
            await sample(
                client,
                "Review SYN.IS lower-band reversal and weekday windows through 2026-01-16.",
                fixture.scope | {"required_grants": [0, 1]},
                {"steps": [0, 1]},
                [0, 1],
            )
            await sample(
                client,
                "Measure technical reversals through 2026-01-16.",
                fixture.scope,
                {"grant": 0},
                [0],
            )
            grant, target = fixture.durable_grant("start_disclosure_reaction")
            cutoff = datetime.fromisoformat(grant["request"]["parameters"]["as_of"])
            day = cutoff.astimezone(ZoneInfo(fixture.api._calendar.timezone)).date()
            technical = TechnicalRequest(
                target, TechnicalEventConfig(day.replace(day=8), day.replace(day=10), day), True
            )
            filing_scope = fixture.scope | {
                "as_of": day.isoformat(),
                "grants": [grant, {"name": "start_technical", "request": technical.to_dict()}],
            }
            filing = await sample(
                client,
                f"Compare post-filing returns with the benchmark up to {day.isoformat()}.",
                filing_scope,
                {"grant": 0},
                [0],
            )
            self.assertIn(
                filing["answer"]["majority_above_benchmark"],
                {"all_horizons", "some_horizons", "no_horizon"},
            )

        # Reproduce both corpus kinds from the actual retained receipts, without a model.
        routing, pairs = (
            fixture.api._workspace / "corpus-routing",
            fixture.api._workspace / "corpus-pairs",
        )
        routing.mkdir()
        (pairs / "verification").mkdir(parents=True)
        route_files, pair_files = {}, {}

        def save(root, name, row, manifest):
            raw = (json.dumps(row, ensure_ascii=False) + "\n").encode("utf-8")
            (root / name).write_bytes(raw)
            manifest[name] = sha256(raw).hexdigest()

        for split, capture in (("train", archive[0]), ("valid", archive[4])):
            routed, interpretation = capture["turns"]
            common = {
                "split": split,
                "question": capture["question"],
                "case": 0,
                "receipt": capture["receipt"]["run_id"],
            }
            save(
                routing,
                f"routing-{split}.jsonl",
                common | {"kind": "routing", "messages": routed["supervision"]["messages"]},
                route_files,
            )
            bundle = interpretation["evidence_bundle"]
            save(
                pairs,
                f"interpretation-{split}.jsonl",
                common
                | {
                    "kind": "interpretation",
                    "messages": interpretation["supervision"]["messages"],
                    "source_case": bundle["run_id"],
                    "counterfactual": False,
                },
                pair_files,
            )
            ids = bundle["evidence"][0]["source_refs"]["snapshot_ids"]
            save(
                pairs,
                f"verification/{split}.jsonl",
                {
                    "bundle": bundle,
                    "request": {
                        key: interpretation["request"][key] for key in ("model", "prompt_version")
                    },
                    "symbols": {
                        item: fixture.api._research.get_snapshot(UUID(item)).symbol for item in ids
                    },
                },
                pair_files,
            )
        (routing / "manifest.json").write_text(json.dumps({"files": route_files}), encoding="utf8")
        (pairs / "manifest.json").write_text(
            json.dumps({"files": pair_files, "enrolled_plan": True}), encoding="utf8"
        )
        report = validate_corpora(
            routing, fixture.api._workspace, pairs, fixture.api._workspace, tokenizer
        )
        self.assertEqual(set(report["counts"].values()), {1})
        self.assertIn("endpoint_vs_window", report["missing_training_labels"])

        if destination := os.environ.get("HARNS_CONTRACT_EXAMPLES"):
            Path(destination).write_text(
                json.dumps(
                    {
                        "origin": "HARNS synthetic acceptance fixtures over real MCP stdio",
                        "tokenizer_verified": tokenizer is not None,
                        "examples": archive,
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
