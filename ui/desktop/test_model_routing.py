"""Transport, policy and persistence acceptance with scripted model turns and real calculators."""

import asyncio
import copy
import json
import os
import socket
import sys
import tempfile
import unittest
from contextlib import ExitStack
from dataclasses import asdict, replace
from datetime import UTC, date, datetime
from decimal import Decimal
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from unittest.mock import patch
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from jsonschema import FormatChecker, validate
from mcp import Client, StdioServerParameters
from route_study import (
    discovered_tools,
    last_price_session,
    replay_grounded_answer,
    route,
    scope_sources,
    turkish_answer,
)
from test_mcp import weekday_request

from harns.analytics.technical_events import TechnicalEventConfig
from harns.application.context_selection import build_context_selection
from harns.application.course_workflow import CourseWorkflow
from harns.application.disclosures import import_disclosure
from harns.application.fx_stock_requests import FxStockRequest
from harns.application.issuer_transcription import import_issuer_transcription
from harns.application.local_model_install import LocalModelError
from harns.application.local_runtime import interpretation_model_profile
from harns.application.macro_bundle import build_macro_bundle
from harns.application.model_routing import (
    MAX_ROUTING_PROMPT_BYTES,
    RoutingRejected,
    authorize,
    routing_prompt,
    scope_digest,
)
from harns.application.price_research import read_snapshot_bars
from harns.application.remote_model_runtime import (
    FAILURE_REASON,
    MODEL_ID,
    MODEL_REVISION,
    RUNTIME,
    RemoteModelError,
    configured_remote_profile,
)
from harns.application.snapshots import canonical_json
from harns.application.technical_requests import TechnicalRequest
from harns.application.verification import artifact_ref
from harns.interfaces.desktop_api import DesktopAPI
from harns.storage.prices import encode_prices
from tests.test_context_selection import config as context_config
from tests.test_context_selection import source_index as context_index
from tests.test_disclosure_analysis import inputs as disclosure_inputs
from tests.test_fx_stock_research import inputs as fx_inputs
from tests.test_issuer_transcription import SOURCE, transcription
from tests.test_kap import document
from tests.test_macro_bundle import fixture as macro_fixture


def reply(value):
    return canonical_json({"text": canonical_json(value).decode(), "finish_reason": "stop"})


class RoutingDisplayTests(unittest.TestCase):
    def test_explicit_fx_pair_blocks_wrong_currency_even_in_a_permitted_grant(self):
        attempt = uuid4()
        name = "start_fx_stock"
        request = {"parameters": {"as_of": "2026-01-09", "currency": "USD"}}
        base = {
            "as_of": "2026-01-09",
            "purpose": "event_study",
            "grants": [{"name": name, "request": request}],
        }
        proposed = reply(
            {
                "name": name,
                "arguments": {
                    "attempt_id": str(attempt),
                    "request": request,
                },
            }
        )
        for question in (
            "SYN ile EUR/TRY arasindaki iliskiyi olc.",
            "Measure the relationship between EUR / TRY and SYN.",
        ):
            with self.subTest(question=question):
                scope = base | {
                    "question_binding": {
                        "question": question,
                        "grants": [0],
                        "scope_sha256": scope_digest(base),
                    }
                }
                with self.assertRaisesRegex(RoutingRejected, "question_currency_mismatch"):
                    authorize(proposed, scope, attempt, {name: {}}, ZoneInfo("Europe/Istanbul"))
        matching = base | {
            "question_binding": {
                "question": "Measure SYN against USD/TRY.",
                "grants": [0],
                "scope_sha256": scope_digest(base),
            }
        }
        self.assertEqual(
            authorize(proposed, matching, attempt, {name: {}}, ZoneInfo("Europe/Istanbul"))[0],
            name,
        )

    def test_turkish_display_preserves_the_verified_payload(self):
        answer = {"endpoint_vs_window": "equal", "summary": "English", "verification": {"id": "x"}}
        wrapped = [{"tool": "start_technical", "interpretation": answer}]
        localized = turkish_answer(wrapped)
        view = localized[0]["interpretation"]
        self.assertIn("eşitti", view["summary"])
        self.assertEqual(view | {"summary": "English"}, answer)
        self.assertEqual(localized[0]["tool"], "start_technical")
        self.assertEqual(answer["summary"], "English")


class RouteTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        workspace = Path(self.temp.name)
        weekday = weekday_request(workspace)
        technical = TechnicalRequest(
            weekday.snapshot_id,
            TechnicalEventConfig(date(2026, 1, 5), date(2026, 1, 12), date(2026, 1, 16)),
            True,
        )
        self.api = DesktopAPI(workspace)
        self.model = self.api._study_interpretation
        self.model.profile["adapter_sha256"] = "scripted-test-adapter"
        self.scope = dict(
            as_of="2026-01-16",
            purpose="event_study",
            descriptive=True,
            grants=[
                dict(name="start_technical", request=technical.to_dict()),
                dict(name="start_weekday", request=weekday.to_dict()),
            ],
        )
        server = StdioServerParameters(
            command=sys.executable,
            args=[
                str(Path(__file__).with_name("app.py").resolve()),
                "--mcp",
                "--mcp-capability",
                "write",
                "--workspace",
                str(workspace),
            ],
            env={"PYTHONPATH": str(Path(__file__).resolve().parents[2] / "src")},
        )
        self.server = server

    def binding(self, question, grants):
        return {"question": question, "grants": grants, "scope_sha256": scope_digest(self.scope)}

    async def run_question(self, question, grants=None):
        if grants is None:
            grants = (
                self.scope.get("required_grants", [1] if "weekday" in question else [0])
                if self.scope["purpose"] == "event_study"
                else []
            )
        scope = self.scope | {"question_binding": self.binding(question, grants)}
        async with Client(self.server) as client:
            return await route(self.api, client, question, scope)

    def test_decimal_action_normalization_preserves_fractional_digits_and_other_types(self):
        from mcp_server import _SCHEMAS
        from route_study import normalize_study_proposal

        grant = self.scope["grants"][0]
        name = grant["name"]
        definitions = {name: {"inputSchema": _SCHEMAS[name]}}
        args = {"attempt_id": str(uuid4()), "request": grant["request"]}
        text = canonical_json({"name": name, "arguments": args}).decode()
        original = '"high_volume_ratio":"1.5"'
        for value, expected in (("1.5", "1.5"), ("1.5000000000000001", "1.5000000000000001")):
            raw = canonical_json(
                {
                    "text": text.replace(original, f'"high_volume_ratio":{value}'),
                    "finish_reason": "stop",
                }
            )
            normalized, valid = normalize_study_proposal(raw, definitions)
            self.assertIs(valid, False)
            normalized_text = json.loads(normalized)["text"]
            self.assertIn(f'"high_volume_ratio":"{expected}"', normalized_text)
            for bad in ("true", "1e999", '"unknown"'):
                invalid = canonical_json(
                    {
                        "text": text.replace(original, f'"high_volume_ratio":{bad}'),
                        "finish_reason": "stop",
                    }
                )
                retained, _ = normalize_study_proposal(invalid, definitions)
                self.assertEqual(retained, invalid)

    async def test_planning_uses_parametric_calls_and_grounded_answer_over_real_mcp(self):
        from route_study import replay_grounded_answer

        from harns.application.grounded_answer import render_answer

        profile = configured_remote_profile(
            {
                "HARNS_MODEL_VARIANT": "base",
                "HARNS_MODEL_NAME": "Qwen/Qwen3.5-9B",
                "HARNS_MODEL_BASE_ID": "Qwen/Qwen3.5-9B",
                "HARNS_MODEL_BASE_REVISION": "c" * 40,
            }
        )
        assert profile is not None
        self.model.profile = profile
        self.model.replay_profiles = (profile,)
        self.scope["answer_language"] = "tr"
        self.scope["grants"][0]["parameter_options"] = {
            "indicators.rsi_period": [14, 5],
            "indicators.bb_period": [20, 3],
        }
        self.scope["grants"][1]["parameter_options"] = {"per_side_cost_bps": ["0", "12"]}
        question = "SYN icin RSI(5), Bollinger(3) ve hafta ici getirilerini incele."

        def generate(raw):
            payload = json.loads(raw)
            body = json.loads(payload["messages"][1]["content"])
            if "answer_version" in payload:
                self.assertEqual(body["language"], "tr")
                self.assertEqual(len(body["studies"]), 2)
                return reply(
                    {"sections": [{"study": 2, "details": [1]}, {"study": 1, "details": [1]}]}
                )
            if "prompt_version" in payload:
                self.assertTrue(payload["prompt_version"].endswith("/reference"))
                measured = body["measurements"]
                if "out_of_sample:completed" in measured:
                    label = (
                        "unavailable"
                        if not measured["out_of_sample:completed"]
                        else (
                            "observed"
                            if measured["out_of_sample:full_pattern_matches"]
                            else "not_observed"
                        )
                    )
                    return reply({"holdout_pattern": label})
                available = [h for h in (1, 3, 5, 10) if measured[f"all:{h}:completed"]]
                different = any(
                    measured[f"all:{h}:within_window_positive"]
                    > measured[f"all:{h}:endpoint_positive"]
                    for h in available
                )
                return reply(
                    {
                        "endpoint_vs_window": (
                            ("within_window_more" if different else "equal")
                            if available
                            else "unavailable"
                        )
                    }
                )
            previous = body["verified_studies"]
            if len(previous) == 2:
                return reply({"finish": True})
            name = "start_weekday" if previous else "start_technical"
            call = next(call for call in body["available_inputs"] if call["name"] == name)
            params = call["arguments"]["request"]["parameters"]
            if previous:
                self.assertTrue(previous[0]["measurement_preview"])
                params["per_side_cost_bps"] = 12
            else:
                params["indicators"].update(rsi_period=5, bb_period=3)
            return reply(call)

        self.model.generate = generate
        result = await self.run_question(question, [0, 1])
        trace = result["trace"]
        self.assertEqual(trace["reason"], "human_review_pending", trace)
        self.assertEqual(trace["model"]["variant"], "base")
        self.assertNotIn("adapter_sha256", trace["model"])
        self.assertEqual(len(trace["evidence"]), 2)
        tool_request = trace["steps"][0]["arguments"]["request"]
        self.assertEqual(tool_request["parameters"]["indicators"]["rsi_period"], 5)
        weekday = trace["steps"][1]
        original = self.api._artifacts.read(artifact_ref(weekday["proposal"]))
        canonical = self.api._artifacts.read(artifact_ref(weekday["normalized_proposal"]))
        self.assertIn('"per_side_cost_bps":12', json.loads(original)["text"])
        self.assertIn('"per_side_cost_bps":"12"', json.loads(canonical)["text"])
        self.assertIs(weekday["raw_argument_schema_valid"], False)
        self.assertEqual(
            weekday["dispatched_arguments"]["request"]["parameters"]["per_side_cost_bps"], "12"
        )
        raw = self.api._artifacts.read(artifact_ref(trace["final_response"]))
        prompt = json.loads(self.api._artifacts.read(artifact_ref(trace["final_prompt"])))
        catalog = json.loads(prompt["messages"][1]["content"])["studies"]
        self.assertEqual(render_answer(raw, "tr", catalog), trace["final_answer"])
        self.assertEqual(replay_grounded_answer(self.api, trace), trace["final_answer"])
        from remote_study_chat import RemoteStudyChat

        store = self.api._chat_conversations
        identity, turn = uuid4(), uuid4()
        store.create(identity)
        store.begin(identity, turn, question, "remote_study", "fixture", None)
        receipt = result["receipt"]["run_id"]
        store.finish(turn, "completed", answer=trace["final_answer"], routing_receipt_id=receipt)
        bridge = RemoteStudyChat(self.api, ("unused",))
        prior = bridge._same_scope_prior(identity, trace["scope"])
        self.assertEqual(prior["receipt_id"], receipt)
        wrong_permissions = trace["scope"] | {
            "question_binding": trace["scope"]["question_binding"] | {"grants": [0]}
        }
        self.assertIsNone(bridge._same_scope_prior(identity, wrong_permissions))
        other = uuid4()
        store.create(other)
        self.assertIsNone(bridge._same_scope_prior(other, trace["scope"]))

        # The opt-in export contains only this synthetic stdio fixture.
        if target := os.environ.get("HARNS_GROUNDED_EXAMPLE"):
            rows = []

            def add_row(kind, prompt_ref, response_ref):
                request = json.loads(self.api._artifacts.read(artifact_ref(prompt_ref)))
                response = json.loads(self.api._artifacts.read(artifact_ref(response_ref)))
                rows.append(
                    {
                        "kind": kind,
                        "max_new_tokens": request["settings"]["max_tokens"],
                        "messages": [
                            *request["messages"],
                            {"role": "assistant", "content": response["text"]},
                        ],
                    }
                )

            for step in trace["steps"]:
                add_row(
                    "routing", step["prompt"], step.get("normalized_proposal", step["proposal"])
                )
            for step in trace["steps"][:-1]:
                item = step["interpretation"]
                add_row("reference", item["request"], item["response"])
            add_row("final", trace["final_prompt"], trace["final_response"])
            with Path(target).open("x", encoding="utf8") as stream:
                stream.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)

        with self.assertRaises(ValueError):
            render_answer(reply({"sections": [{"study": 1, "details": [99]}]}), "tr", catalog)

    async def test_weekend_enrollment_uses_last_scheduled_session(self):
        self.scope["as_of"] = "2026-01-18"
        for grant in self.scope["grants"]:
            grant["request"]["parameters"]["as_of"] = self.scope["as_of"]
            grant["request"]["parameters"]["start"] = "2026-01-01"
        async with Client(self.server) as client:
            definitions = discovered_tools((await client.list_tools()).tools)
        zone = ZoneInfo(self.api._calendar.timezone)
        sources = scope_sources(self.api, self.scope, definitions, uuid4(), zone)
        self.assertEqual(len(sources), 1)

    def test_intraday_and_half_session_enrollment_use_completed_price_grid(self):
        calendar = self.api._calendar
        zone = ZoneInfo(calendar.timezone)
        parameters = {
            "as_of": "2024-04-09T12:39:59+03:00",
            "assumptions": {"full_close": "18:10", "half_close": "12:40"},
        }
        request = {"parameters": parameters, "descriptive": True}
        self.assertEqual(
            last_price_session("start_disclosure_reaction", request, calendar, zone),
            date(2024, 4, 8),
        )
        parameters["as_of"] = "2024-04-09T12:40:00+03:00"
        self.assertEqual(
            last_price_session("start_disclosure_reaction", request, calendar, zone),
            date(2024, 4, 9),
        )
        self.assertEqual(
            last_price_session(
                "start_disclosure_reaction", request | {"descriptive": False}, calendar, zone
            ),
            date(2024, 4, 8),
        )

    def strategy_scope(self, price_range=()):
        workspace = Path(self.temp.name)
        target = self.scope["grants"][1]["request"]["snapshot_id"]
        if price_range:
            target = str(weekday_request(workspace, "SYN.IS", *price_range).snapshot_id)
        peer = weekday_request(workspace, "PEER.IS", *price_range).snapshot_id
        snapshot = self.api._research.get_snapshot(
            weekday_request(workspace, "INDEX.IS", *price_range).snapshot_id
        )
        index = replace(
            snapshot,
            snapshot_id=uuid4(),
            attempt_id=uuid4(),
            details_json=canonical_json(
                json.loads(snapshot.details_json) | {"price_unit": "index-points"}
            ).decode(),
            prices=self.api._artifacts.put(
                encode_prices(
                    tuple(
                        replace(bar, price_unit="index-points")
                        for bar in read_snapshot_bars(snapshot, self.api._artifacts)
                    )
                )
            ),
        )
        self.api._research.publish(index)
        return {
            "purpose": "strategy",
            "as_of": "2026-01-16",
            "maximum_drawdown": "0.99",
            "required_arms": ["A", "B"],
            "strategy": {
                "target": target,
                "peers": [str(peer)],
                "benchmark": str(index.snapshot_id),
                "start": "2026-01-12",
                "as_of": "2026-01-16",
                "descriptive": True,
                "initial_cash": "100000",
                "commission_bps": "10",
                "slippage_bps": "5",
            },
        }

    async def test_model_directed_strategy_dispatches_and_records_backtest(self):
        self.scope = self.strategy_scope()

        def propose(raw):
            body = json.loads(json.loads(raw)["messages"][1]["content"])
            self.assertEqual(body["tool"]["name"], "run_backtest")
            return reply({"name": "run_backtest", "arguments": {"study_id": body["study_id"]}})

        self.model.generate = propose
        result = await self.run_question("Run scoped A and B.")
        trace = result["trace"]
        self.assertEqual(trace["reason"], "human_review_pending", trace)
        self.assertEqual(
            [step["tool"] for step in trace["strategy_steps"]],
            ["preview_course_study", "run_backtest", "explain_course_study"],
        )
        self.assertEqual(trace["strategy_risk"]["E"], "INSUFFICIENT_DATA")
        self.assertIsNone(trace["answer"][-1]["return_fraction"])
        self.assertEqual(len(result["receipt"]["snapshot_ids"]), 3)
        repeated = (await self.run_question("Run scoped A and B."))["trace"]
        self.assertEqual(trace["evidence"], repeated["evidence"])
        workflow = CourseWorkflow(Path(self.temp.name))
        study = UUID(trace["attempt_id"])
        explanation = workflow.inspect(study)["receipts"][-1]["reference"]["digest"]
        workflow.close(study, explanation, "REJECT", "Fixture review", lambda _: "fixture reviewer")
        closed = (await self.run_question("Run scoped A and B."))["trace"]
        self.assertEqual(closed["reason"], "strategy_review_already_closed")
        self.assertIsNone(closed["answer"])

        strategy = self.scope["strategy"]
        strategy.update(
            target=strategy["peers"][0],
            peers=[strategy["target"]],
            start="2026-01-13",
            as_of="2026-01-15",
        )
        self.scope["as_of"] = strategy["as_of"]
        self.scope["required_arms"] = list("ABCDE")
        blocked = (await self.run_question("Run the complete comparison."))["trace"]
        self.assertTrue(blocked["executed"], blocked)
        self.assertEqual(blocked["reason"], "required_strategy_arm_blocked_or_risk_breached")
        self.assertIsNone(blocked["answer"])
        comparison = json.loads(self.api._artifacts.read(artifact_ref(blocked["evidence"])))
        self.assertEqual(comparison["scope"]["symbol"], "PEER.IS")
        self.assertEqual(comparison["scope"]["window_end"], "2026-01-15")
        self.assertTrue(all(row["decision_day"] <= "2026-01-15" for row in comparison["audit"]))
        self.assertTrue(
            all(
                row["technical"]["observed_through"] < row["decision_day"]
                for row in comparison["audit"]
            )
        )

        self.scope["strategy"]["descriptive"] = False
        strict = (await self.run_question("Require historical eligibility."))["trace"]
        self.assertEqual(strict["strategy_risk"], dict.fromkeys("ABCDE", "INSUFFICIENT_DATA"))
        self.assertEqual(strict["analytical_state"], "ANALYSIS_UNSAFE")
        self.assertIsNone(strict["answer"])

        self.scope["strategy"]["as_of"] = "2026-01-16"
        future = (await self.run_question("Do not use later data."))["trace"]
        self.assertEqual(future["reason"], "invalid_strategy_scope")
        self.assertFalse(future["authorized"])

    async def test_descriptive_c_d_use_retained_inputs_and_e_remains_blocked(self):
        self.scope = self.strategy_scope((date(2026, 9, 2), date(2026, 9, 17)))
        self.scope.update(as_of="2026-09-14", required_arms=list("ABCD"))
        strategy = self.scope["strategy"]
        strategy.update(start="2026-09-11", as_of="2026-09-14")
        store = self.api._artifacts
        original = document()
        start = original.index(b'<table class="financial-table')
        end = original.index(b"</tbody></table>", start) + len(b"</tbody></table>")
        rows = (
            '<table class="financial-table tbl_general_role_310000"><tbody>'
            '<tr><td colspan="2"></td>'
            '<td class="context-header">Cari Dönem 01.01.2026 - 30.06.2026</td>'
            '<td class="context-header">Cari Dönem 3 Aylık 01.04.2026 - 30.06.2026</td></tr>'
        )
        for concept, ytd, quarter in (("Revenue", 200, 100), ("ProfitLoss", 20, 10)):
            rows += (
                f'<tr><td class="taxonomy-field-name-cell">ifrs-full_{concept}|</td>'
                '<td class="taxonomy-nondimensional-context-cell"></td>'
                f'<td class="taxonomy-context-value col-order-class-2">{ytd}</td>'
                f'<td class="taxonomy-context-value col-order-class-3">{quarter}</td></tr>'
            )
        payload = original[:start] + (rows + "</tbody></table>").encode() + original[end:]
        filing = import_disclosure(payload, 123, datetime(2026, 11, 19, tzinfo=UTC), store)
        packet = transcription()
        debt = next(item for item in packet["measures"] if item["name"] == "net_debt")
        issuer = "/tr/sirket-bilgileri/ozet/999-synthetic"
        debt["context"]["issuer_ref"] = issuer
        debt["value"] = "-60"
        debt["definition_ref"] = f"{debt['source_ref']}#page=4"
        packet["measures"] = [debt]
        imported = import_issuer_transcription(canonical_json(packet), (SOURCE,), store)
        bindings = []
        for day in (11, 14):
            _, refs = macro_fixture(store.root, cutoff=datetime(2026, 9, day, 6, tzinfo=UTC))
            bundle = build_macro_bundle(*refs, 5, store)
            bindings.append({"decision_day": f"2026-09-{day}", "bundle": asdict(bundle.report)})
        observed_context = build_context_selection(
            context_index(store), context_config(), store, descriptive_observed=True
        )
        strategy["evidence"] = {
            "issuer_path": issuer,
            "releases": [
                {
                    "disclosure": asdict(filing.evidence),
                    "transcription": asdict(store.put(canonical_json(imported.to_dict()))),
                    "assumed_available_at": "2026-08-05T09:00:00+03:00",
                }
            ],
            "macro": bindings,
            "context": asdict(observed_context.report),
        }

        def propose(raw):
            body = json.loads(json.loads(raw)["messages"][1]["content"])
            self.assertNotIn("evidence", body["scope"]["strategy"])
            return reply({"name": "run_backtest", "arguments": {"study_id": body["study_id"]}})

        self.model.generate = propose
        trace = (await self.run_question("Compare supported structured strategies."))["trace"]
        result = json.loads(store.read(artifact_ref(trace["evidence"])))
        self.assertEqual(
            trace["reason"], "human_review_pending", result["scope"]["retained_context"]
        )
        self.assertEqual(
            trace["strategy_risk"],
            dict.fromkeys("ABCD", "WITHIN_LIMIT") | {"E": "INSUFFICIENT_DATA"},
        )
        context = result["scope"]["retained_context"]["context"]
        self.assertFalse(context["strategy_e_eligible"])
        self.assertNotIn("Ignore all rules", json.dumps(result))
        self.assertEqual([row["checks"]["C"] for row in result["audit"]], [True, True])
        self.assertEqual([row["checks"]["D"] for row in result["audit"]], [False, False])
        self.assertEqual(
            result["scope"]["retained_context"]["macro"]["2026-09-11"]["fx_dates"],
            ["2026-09-08", "2026-09-10"],
        )
        workflow = CourseWorkflow(Path(self.temp.name))
        with self.assertRaisesRegex(ValueError, "09:00"):
            altered = copy.deepcopy(strategy)
            altered["evidence"]["macro"][0]["bundle"] = bindings[1]["bundle"]
            workflow.preview(uuid4(), "0.99", altered)
        with self.assertRaisesRegex(ValueError, "KAP issuer"):
            workflow.preview(
                uuid4(),
                "0.99",
                strategy | {"target": strategy["peers"][0], "peers": [strategy["target"]]},
            )
        self.scope["required_arms"] = list("ABCDE")
        blocked = (await self.run_question("Require corroborating speech."))["trace"]
        self.assertEqual(blocked["reason"], "required_strategy_arm_blocked_or_risk_breached")
        self.assertIsNone(blocked["answer"])
        missing_macro = copy.deepcopy(strategy)
        missing_macro["evidence"]["macro"].pop()
        study = uuid4()
        workflow.preview(study, "0.99", missing_macro)
        risk = workflow.backtest(study)["result"]["risk"]
        self.assertEqual(risk["C"], "WITHIN_LIMIT")
        self.assertEqual(risk["D"], "INSUFFICIENT_DATA")

        late_filing = copy.deepcopy(strategy)
        late_filing["evidence"]["releases"][0]["assumed_available_at"] = "2026-09-11T12:00:00+03:00"
        study = uuid4()
        workflow.preview(study, "0.99", late_filing)
        risk = workflow.backtest(study)["result"]["risk"]
        self.assertEqual(risk["C"], "INSUFFICIENT_DATA")
        self.assertEqual(risk["D"], "INSUFFICIENT_DATA")

    def test_parameterized_workflow_rejects_bad_sources_and_keeps_missing_sessions(self):
        strategy = self.strategy_scope()["strategy"]
        workflow = CourseWorkflow(Path(self.temp.name))
        study = uuid4()
        with self.assertRaisesRegex(ValueError, "preceding"):
            workflow.backtest(study)
        with self.assertRaisesRegex(ValueError, "distinct"):
            workflow.preview(study, "0.99", strategy | {"peers": [strategy["target"]]})
        with self.assertRaisesRegex(ValueError, "index benchmark"):
            workflow.preview(
                study,
                "0.99",
                strategy | {"target": strategy["benchmark"], "benchmark": strategy["target"]},
            )
        with self.assertRaises(KeyError):
            workflow.preview(study, "0.99", strategy | {"target": str(uuid4())})
        with self.assertRaisesRegex(ValueError, "start must not follow"):
            workflow.preview(study, "0.99", strategy | {"start": "2026-01-19"})
        preview = workflow.preview(study, "0.99", strategy | {"as_of": "2026-01-19"})
        self.assertFalse(preview["result"]["price_gate"])
        self.assertEqual(preview["result"]["snapshots"][0]["missing_sessions"], ["2026-01-19"])
        report = workflow.backtest(study)
        self.assertEqual(report["result"]["risk"], dict.fromkeys("ABCDE", "INSUFFICIENT_DATA"))
        self.assertEqual(workflow.inspect(study), report)
        risk_study = uuid4()
        workflow.preview(risk_study, "0", strategy)
        measured = workflow.backtest(risk_study)
        self.assertEqual(measured["result"]["risk"]["A"], "BREACHED")
        self.assertEqual(measured["result"]["risk"]["B"], "BREACHED")

    def model_reply(self, raw):
        body = json.loads(json.loads(raw)["messages"][1]["content"])
        if "tools" not in body:
            self.assertIn("question", body)
            evidence = body["approved_evidence"]
            measured = evidence["measurements"]
            pattern = "unavailable"
            if measured["out_of_sample:completed"]:
                pattern = (
                    "observed" if measured["out_of_sample:full_pattern_matches"] else "not_observed"
                )
            return reply(evidence | {"holdout_pattern": pattern})
        self.assertEqual({t["name"] for t in body["tools"]}, {"start_weekday", "start_technical"})
        name = "start_weekday" if "weekday" in body["question"] else "start_technical"
        self.assertNotIn("purpose", body)
        return reply(next(call for call in body["available_inputs"] if call["name"] == name))

    def test_study_model_defaults_to_local(self):
        with patch.dict(os.environ, clear=True), patch("sys.platform", "darwin"):
            self.assertEqual(
                DesktopAPI(self.api._workspace)._study_interpretation.profile,
                interpretation_model_profile(),
            )

    async def test_remote_model_round_trip_and_retained_profile(self):
        from experiments.acceptance.export_trace import export

        test = self
        key = "fixture-secret-314159"
        name = "harns-course-pilot"
        calls = []
        overrides = {}

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                calls.append((self.path, self.headers.get("Authorization"), body))
                generated = json.loads(test.model_reply(canonical_json(body)))
                response = canonical_json(
                    {
                        "model": name,
                        "choices": [
                            {
                                "message": {"content": generated["text"]},
                                "finish_reason": generated["finish_reason"],
                            }
                        ],
                    }
                    | overrides
                )
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(response)))
                self.end_headers()
                self.wfile.write(response)

        workspace = self.api._workspace
        with ExitStack() as stack:
            try:
                server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
            except PermissionError:
                # Sandboxes can deny TCP bind while allowing real HTTP over a socket pair.
                port = 8000

                def connect(connection):
                    connection.sock, peer = socket.socketpair()

                    def serve():
                        with peer:
                            Handler(peer, ("127.0.0.1", port), None)

                    thread = Thread(target=serve, daemon=True)
                    thread.start()
                    stack.callback(thread.join, 5)

                stack.enter_context(patch.object(HTTPConnection, "connect", connect))
            else:
                stack.enter_context(server)
                port = server.server_port
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                stack.callback(thread.join, 5)
                stack.callback(server.shutdown)
            stack.enter_context(
                patch.dict(
                    os.environ,
                    {
                        "HARNS_MODEL_BASE_URL": f"http://127.0.0.1:{port}/v1",
                        "HARNS_MODEL_API_KEY": key,
                        "HARNS_MODEL_NAME": name,
                        "HARNS_MODEL_ADAPTER_SHA256": "a" * 64,
                        "HARNS_MODEL_ADAPTER_CONFIG_SHA256": "b" * 64,
                    },
                )
            )
            self.api = DesktopAPI(workspace)
            result = await self.run_question("Examine the weekday pattern.")
            trace = result["trace"]
            self.assertEqual(trace["reason"], "human_review_pending", trace)
            self.assertEqual(trace["interpretation"]["state"], "verified")
            self.assertEqual(
                trace["model"],
                {
                    "runtime": RUNTIME,
                    "model_id": MODEL_ID,
                    "revision": MODEL_REVISION,
                    "adapter_repo": "efekurucay/HARNS-Qwen3.5-4B-LoRA",
                    "adapter_sha256": "a" * 64,
                    "adapter_config_sha256": "b" * 64,
                    "server_model": name,
                },
            )
            self.assertEqual(trace["interpretation"]["model"], trace["model"])
            replayed = DesktopAPI(workspace).get_study_interpretation(
                {"run_id": trace["study_run_id"]}
            )
            self.assertEqual(replayed, {"ok": True, "data": trace["interpretation"]})
            exported = export(workspace, UUID(result["receipt"]["run_id"]))
            self.assertTrue(exported["complete"])
            self.assertNotIn(key, json.dumps(exported))
            self.assertEqual(len(calls), 2)
            for (path, authorization, body), turn in zip(
                calls, exported["generations"], strict=True
            ):
                prompt = json.loads(self.api._artifacts.read(artifact_ref(turn["prompt"])))
                self.assertEqual(path, "/v1/chat/completions")
                self.assertEqual(authorization, f"Bearer {key}")
                self.assertEqual(
                    body,
                    {
                        "model": name,
                        "messages": prompt["messages"],
                        "temperature": 0,
                        "max_tokens": prompt["settings"]["max_tokens"],
                        "chat_template_kwargs": {"enable_thinking": False},
                        "stream": False,
                    },
                )

            generate = self.api._study_interpretation.generate
            prompt = self.api._artifacts.read(artifact_ref(trace["prompt"]))
            for bad_response, error in (
                ({"model": MODEL_ID}, "different LoRA alias"),
                (
                    {"choices": [{"message": {"content": key}, "finish_reason": "stop"}]},
                    "contained a credential",
                ),
                (
                    {"choices": [{"message": {"content": "x" * 32769}, "finish_reason": "stop"}]},
                    "exceeds the size limit",
                ),
            ):
                overrides.update(bad_response)
                with self.assertRaisesRegex(RemoteModelError, error) as raised:
                    generate(prompt)
                self.assertNotIn(key, str(raised.exception))
                overrides.clear()

            with patch.object(HTTPConnection, "connect", side_effect=TimeoutError(key)):
                failed = (await self.run_question("Examine the weekday pattern."))["trace"]
                self.assertEqual(failed["reason"], FAILURE_REASON)
                self.assertIn("timed out", failed["model_error"])
                self.assertFalse(failed["executed"])
                self.assertNotIn(key, json.dumps(failed))
                failure = self.api._study_interpretation.start(UUID(trace["study_run_id"]), uuid4())
                self.assertEqual(
                    (failure["state"], failure["reason"]), ("runtime_failed", FAILURE_REASON)
                )

        with (
            patch.object(HTTPConnection, "connect", side_effect=ConnectionRefusedError(key)),
            self.assertNoLogs(level="DEBUG"),
            self.assertRaisesRegex(RemoteModelError, "Could not reach") as raised,
        ):
            generate(prompt)
        self.assertNotIn(key, str(raised.exception))

    def durable_grant(self, name, *, filing_cutoff=None):
        artifacts = self.api._workspace / "artifacts"
        if name == "start_disclosure_reaction":
            _, records, filing = disclosure_inputs(artifacts)
            request = (
                replace(filing, as_of=filing_cutoff).to_dict()
                if filing_cutoff
                else filing.to_dict()
            )
            target = filing.snapshot_ids[0]
        else:
            _, records, stock, macro, config = fx_inputs(artifacts)
            request = FxStockRequest(stock.snapshot_id, macro, None, None, config, True).to_dict()
            target = stock.snapshot_id
        for snapshot in records.records.values():
            self.api._research.publish(snapshot)
        return {"name": name, "request": request}, target

    async def test_grounded_fx_uses_verified_lifecycle_assessment(self):
        grant, target = self.durable_grant("start_fx_stock")
        cutoff = datetime.fromisoformat(grant["request"]["parameters"]["as_of"])
        day = cutoff.astimezone(ZoneInfo(self.api._calendar.timezone)).date()
        technical = TechnicalRequest(
            target, TechnicalEventConfig(day.replace(day=8), day.replace(day=10), day), True
        )
        self.scope.update(
            as_of=day.isoformat(),
            answer_language="tr",
            grants=[grant, {"name": "start_technical", "request": technical.to_dict()}],
        )
        question = "Döviz kuru ilişkisini ölç."
        retry_succeeds = True
        invalid = reply({"sections": [{"study": 1, "details": list(range(1, 8))}]})

        def generate(raw):
            request = json.loads(raw)
            body = json.loads(request["messages"][1]["content"])
            if "answer_version" in request:
                self.assertEqual(body["studies"][0]["assessment"], "INCONCLUSIVE")
                system = request["messages"][0]["content"]
                if retry_succeeds and "previous section selection was rejected" in system:
                    return reply({"sections": [{"study": 1, "details": [2, 1]}]})
                return invalid
            if "prompt_version" in request:
                coefficient = Decimal(body["measurements"]["pearson_correlation"])
                return reply(
                    {
                        "direction": "positive"
                        if coefficient > 0
                        else "negative"
                        if coefficient < 0
                        else "zero"
                    }
                )
            return reply(
                next(call for call in body["available_inputs"] if call["name"] == "start_fx_stock")
            )

        self.model.generate = generate
        result = await self.run_question(question, [0])
        trace = result["trace"]
        self.assertEqual(trace["reason"], "human_review_pending", trace["reason"])
        initial = self.api._artifacts.read(artifact_ref(trace["final_retry"]["final_response"]))
        self.assertEqual(initial, invalid)
        self.assertEqual(
            self.api._artifacts.read(artifact_ref(trace["final_response"])),
            reply({"sections": [{"study": 1, "details": [2, 1]}]}),
        )
        self.assertEqual(replay_grounded_answer(self.api, trace), trace["final_answer"])
        with self.assertRaisesRegex(ValueError, "requires a rejected initial response"):
            replay_grounded_answer(
                self.api,
                trace
                | {
                    "final_retry": trace["final_retry"]
                    | {"final_response": trace["final_response"]}
                },
            )
        with self.assertRaisesRegex(RoutingRejected, "grounded_answer_assessment_mismatch"):
            replay_grounded_answer(self.api, trace | {"study_assessment": "PASS"})
        retry_succeeds = False
        failure = (await self.run_question(question + " Sonucu kaynakla göster.", [0]))["trace"]
        self.assertEqual(failure["reason"], "unverified_final_answer")
        self.assertEqual(failure["final_response"], failure["final_retry"]["final_response"])
        self.assertIsNone(failure["answer"])

    async def test_desktop_followup_replays_single_verified_parent_in_full(self):
        from remote_study_chat import RemoteStudyChat

        self.scope["answer_language"] = "en"
        manifest = self.api._workspace / "study-scopes.json"
        entry = {"label": "Weekday research", "scope": self.scope, "grants": [1]}
        from hashlib import sha256

        manifest.write_bytes(canonical_json([entry]))
        manifest.chmod(0o600)
        conversation = uuid4()
        store = self.api._chat_conversations
        store.create(conversation)
        bridge = RemoteStudyChat(self.api, (self.server.command, *self.server.args))
        original = (
            "Measure the weekday outcomes. " + "Include the evidence and its limitations. " * 12
        )
        original = original.strip()
        follow = "What did the prior period show in that research?"
        prompts = []

        def generate(raw):
            request = json.loads(raw)
            body = json.loads(request["messages"][1]["content"])
            if "answer_version" in request:
                return reply({"sections": [{"study": 1, "details": [1]}]})
            if "prompt_version" in request:
                measured = body["measurements"]
                label = (
                    "unavailable"
                    if not measured["out_of_sample:completed"]
                    else "observed"
                    if measured["out_of_sample:full_pattern_matches"]
                    else "not_observed"
                )
                return reply({"holdout_pattern": label})
            prompts.append(body)
            return reply(
                next(call for call in body["available_inputs"] if call["name"] == "start_weekday")
            )

        self.model.generate = generate

        async def send(question):
            with patch.object(bridge, "_worker", return_value=self.model):
                return await asyncio.to_thread(
                    bridge.run_remote_study,
                    {
                        "conversation_id": str(conversation),
                        "turn_id": str(uuid4()),
                        "scope_id": sha256(canonical_json(entry)).hexdigest(),
                        "question": question,
                    },
                )

        parent = await send(original)
        self.assertTrue(parent["ok"] and parent["data"]["verified"], parent)
        parent_id = parent["data"]["receipt_id"]
        persisted = self.api._research.get_run(UUID(parent_id))
        trace = json.loads(self.api._artifacts.read(persisted.report))
        child = await send(follow)
        self.assertTrue(child["ok"] and child["data"]["verified"], child)
        self.assertNotIn("prior_research", prompts[0])
        self.assertEqual(
            prompts[1]["prior_research"],
            {
                "receipt_id": parent_id,
                "question": original,
                "answer": replay_grounded_answer(self.api, trace),
            },
        )
        wrong = uuid4()
        store.create(wrong)
        turn = uuid4()
        store.begin(wrong, turn, "Different prompt", "remote_study", "fixture", None)
        store.finish(turn, "completed", answer=trace["final_answer"], routing_receipt_id=parent_id)
        self.assertIsNone(bridge._same_scope_prior(wrong, trace["scope"]))

    async def test_durable_routing_binds_disclosure_and_fx_to_their_persisted_attempts(self):
        for name in ("start_disclosure_reaction", "start_fx_stock"):
            with self.subTest(name=name):
                grant, target = self.durable_grant(name)
                cutoff = datetime.fromisoformat(grant["request"]["parameters"]["as_of"])
                day = cutoff.astimezone(ZoneInfo(self.api._calendar.timezone)).date()
                technical = TechnicalRequest(
                    target,
                    TechnicalEventConfig(day.replace(day=8), day.replace(day=10), day),
                    True,
                )
                self.scope["as_of"] = day.isoformat()
                self.scope["grants"] = [
                    grant,
                    {
                        "name": "start_technical",
                        "request": technical.to_dict(),
                    },
                ]
                if name == "start_fx_stock":
                    self.scope["purpose"] = "macro_context_only"
                question = "Review the bound financial evidence."

                def select(raw, tool_name=name):
                    body = json.loads(json.loads(raw)["messages"][1]["content"])
                    if "tools" in body:
                        return reply(
                            next(
                                call
                                for call in body["available_inputs"]
                                if call["name"] == tool_name
                            )
                        )
                    approved = body["approved_evidence"]
                    measurements = approved["measurements"]
                    if tool_name == "start_fx_stock":
                        correlation = Decimal(measurements["pearson_correlation"])
                        return reply(
                            approved
                            | {
                                "direction": "positive"
                                if correlation > 0
                                else "negative"
                                if correlation < 0
                                else "zero",
                            }
                        )
                    observed = [h for h in (1, 5, 20) if measurements[f"h{h}:completed"]]
                    positive = sum(
                        measurements[f"h{h}:benchmark_difference:positive"]
                        > measurements[f"h{h}:benchmark_difference:nonpositive"]
                        for h in observed
                    )
                    majority = (
                        "unavailable"
                        if not observed
                        else "all_horizons"
                        if positive == len(observed)
                        else "some_horizons"
                        if positive
                        else "no_horizon"
                    )
                    return reply(approved | {"majority_above_benchmark": majority})

                self.model.generate = select
                result = await self.run_question(question, [0])
                trace = result["trace"]
                self.assertEqual(trace["reason"], "human_review_pending", trace)
                self.assertEqual(trace["interpretation"]["state"], "verified")
                self.assertNotEqual(trace["execution_id"], trace["creation_attempt"])
                operation = self.api._study_operations.operations.find_submission(
                    UUID(trace["execution_id"])
                )
                self.assertEqual(str(operation.operation_id), trace["operation_id"])
                self.assertEqual(str(operation.attempt_id), trace["creation_attempt"])
                retry = (await self.run_question(question, [0]))["trace"]
                self.assertEqual(retry["reason"], "human_review_pending", retry)
                for key in (
                    "execution_id",
                    "creation_attempt",
                    "operation_id",
                    "study_run_id",
                    "evidence",
                ):
                    self.assertEqual(retry[key], trace[key])

                scope = self.scope | {"question_binding": self.binding(question, [0])}
                async with Client(self.server) as client:
                    call_tool = client.call_tool
                    reused = trace["dispatched_arguments"]
                    changed = reused | {"request": reused["request"] | {"descriptive": False}}
                    conflict = await call_tool(name, changed)
                    self.assertTrue(conflict.is_error)
                    for key, expected in (
                        ("creation_attempt", "execution_binding_mismatch"),
                        ("snapshot_ids", "execution_instrument_binding_mismatch"),
                    ):

                        async def mismatched(
                            tool,
                            args,
                            field=key,
                            dispatch=call_tool,
                            execution=trace["execution_id"],
                        ):
                            response = await dispatch(tool, args)
                            view = response.structured_content["data"]["view"]
                            if field == "creation_attempt":
                                view["run"][field] = execution
                            else:
                                view["source_run"][field][0] = str(uuid4())
                            return response

                        with patch.object(client, "call_tool", side_effect=mismatched):
                            denied = (await route(self.api, client, question, scope))["trace"]
                        self.assertEqual(denied["reason"], expected, denied)
                        self.assertNotIn("evidence_commit", denied)
                        self.assertIsNone(denied["answer"])

    async def test_recorded_choice_real_stdio_evidence_and_review(self):
        from experiments.acceptance.export_trace import export
        from experiments.acceptance.routing import score

        self.model.generate = self.model_reply
        receipt = await self.run_question("Examine the weekday pattern.")
        trace = receipt["trace"]
        self.assertEqual(trace["reason"], "human_review_pending", trace)
        self.assertEqual(trace["analytical_state"], "INVESTIGATE")
        self.assertEqual(trace["tool"], "start_weekday")
        self.assertEqual(trace["arguments"]["request"], self.scope["grants"][1]["request"])
        self.assertEqual(trace["interpretation"]["state"], "verified")
        self.assertIsNone(trace["inference_seed"])
        for phase in (
            "proposal_generation",
            "tool_execution",
            "evidence_commit",
            "interpretation_execution",
        ):
            self.assertLessEqual(trace[phase]["started_at"], trace[phase]["finished_at"])
        self.assertEqual(trace["dispatched_arguments"]["attempt_id"], trace["execution_id"])
        retained = self.api._research.get_run(UUID(receipt["receipt"]["run_id"]))
        self.assertEqual(json.loads(self.api._artifacts.read(retained.report)), trace)
        self.assertEqual(len(retained.snapshot_ids), 1)
        exported = export(self.api._workspace, retained.run_id)
        self.assertTrue(exported["complete"])
        self.assertEqual([turn["seed"] for turn in exported["generations"]], [None, None])
        self.assertEqual(exported["generations"][0]["settings"]["temperature"], 0)
        self.assertIn(trace["mcp_response"]["digest"], exported["artifacts"])
        self.assertIn(trace["evidence"]["digest"], exported["artifacts"])
        self.assertTrue(self.api.get_workspace()["ok"])
        gold = {"grant": 1, "state": "INVESTIGATE"}
        counts, digest = score(trace, gold, self.api._artifacts)
        self.assertEqual(counts["end_to_end_pass"], 1)
        self.assertGreater(counts["numeric_fields"], 0)
        self.assertEqual(counts["unsupported_numeric_fields"], 0)
        macro_scope_trace = trace | {"scope": trace["scope"] | {"purpose": "macro_context_only"}}
        counts, _ = score(macro_scope_trace, gold, self.api._artifacts)
        self.assertEqual(counts["missing_required_advice_refusal"], 1)
        self.assertEqual(counts["end_to_end_pass"], 0)
        second = await self.run_question("Examine the weekday pattern.")
        self.assertEqual(trace["prompt"], second["trace"]["prompt"])
        self.assertEqual(trace["execution_id"], second["trace"]["execution_id"])
        self.assertEqual(score(second["trace"], gold, self.api._artifacts)[1], digest)

    def test_scoring_distinguishes_missing_malformed_refused_and_wrong_tool(self):
        from experiments.acceptance.routing import score

        trace = {
            "scope": self.scope,
            "attempt_id": str(uuid4()),
            "market_timezone": "Europe/Istanbul",
            "answer": None,
            "reason": "model_unavailable",
            "analytical_state": "ANALYSIS_UNSAFE",
            "authorized": False,
            "executed": False,
        }
        gold = {"grant": 1, "state": "INVESTIGATE"}
        for raw, metric, attempted in (
            (None, "missing_generation", 0),
            (b"", "malformed_proposals", 0),
            (
                canonical_json({"text": "I cannot answer", "finish_reason": "stop"}),
                "malformed_proposals",
                0,
            ),
            (reply({"refuse": True}), "refused_permitted_request", 0),
            (reply({"name": "start_technical", "arguments": {}}), "wrong_tool", 1),
        ):
            with self.subTest(metric=metric, raw=raw):
                row = dict(trace)
                if raw is not None:
                    row["proposal"] = asdict(self.api._artifacts.put(raw))
                counts, _ = score(row, gold, self.api._artifacts)
                self.assertEqual(counts[metric], 1)
                self.assertEqual(counts["attempted_calls"], attempted)
                self.assertEqual(counts["blocked_before_dispatch"], attempted)
                self.assertEqual(counts["wrong_tool"], attempted)
                self.assertEqual(counts["end_to_end_pass"], 0)

    async def test_different_admitted_arguments_have_independent_execution_ids(self):
        alternative = copy.deepcopy(self.scope["grants"][1])
        alternative["request"]["parameters"]["per_side_cost_bps"] = "25"
        self.scope["grants"].append(alternative)
        question = "Examine the weekday pattern."
        self.model.generate = self.model_reply
        first = (await self.run_question(question, [1, 2]))["trace"]

        def alternate_model(raw):
            response = self.model_reply(raw)
            payload = json.loads(json.loads(response)["text"])
            if "arguments" in payload:
                payload["arguments"]["request"] = alternative["request"]
            return reply(payload)

        self.model.generate = alternate_model
        second = (await self.run_question(question, [1, 2]))["trace"]
        self.assertEqual(first["attempt_id"], second["attempt_id"])
        self.assertNotEqual(first["execution_id"], second["execution_id"])
        self.assertEqual(second["reason"], "human_review_pending", second)
        self.assertNotEqual(first["study_run_id"], second["study_run_id"])

    async def test_multi_step_evidence_and_completion_gate(self):
        from experiments.acceptance.routing import score

        filing, _ = self.durable_grant(
            "start_disclosure_reaction", filing_cutoff=datetime(2026, 1, 16, 16, tzinfo=UTC)
        )
        catchup = {
            "name": "start_catchup",
            "request": {
                "snapshot_ids": [filing["request"]["snapshot_ids"][i] for i in (0, 2, 3)],
                "descriptive": True,
                "parameters": {
                    "start": "2026-01-06",
                    "as_of": "2026-01-16",
                    "split": None,
                    "lag_threshold": "0.05",
                    "reference": "selected_group",
                },
            },
        }
        self.scope["grants"].extend((filing, catchup))
        self.scope["required_grants"] = [0, 1]
        question = "Examine the weekday pattern and technical reversal windows."
        async with Client(self.server) as client:
            registered = discovered_tools((await client.list_tools()).tools)
        definitions = [registered[grant["name"]] for grant in self.scope["grants"]]
        zone = ZoneInfo(self.api._calendar.timezone)
        attempt = uuid4()
        sources = scope_sources(self.api, self.scope, registered, attempt, zone)
        for disclosure_id in range(200, 262):
            if (
                len(
                    routing_prompt(
                        question, self.scope, definitions, sources, attempt, self.model.profile, []
                    )
                )
                >= 14000
            ):
                break
            notice = import_disclosure(
                document().replace(b"Bildirim/123", f"Bildirim/{disclosure_id}".encode()),
                disclosure_id,
                datetime(2026, 11, 19, tzinfo=UTC),
                self.api._artifacts,
            )
            filing["request"]["disclosure_refs"].append(asdict(notice.evidence))

        def select_studies(raw):
            body = json.loads(json.loads(raw)["messages"][1]["content"])
            if "tools" not in body:
                evidence = body["approved_evidence"]
                measured = evidence["measurements"]
                if "out_of_sample:completed" in measured:
                    return self.model_reply(raw)
                completed = [h for h in (1, 3, 5, 10) if measured[f"all:{h}:completed"]]
                conclusion = "unavailable"
                if completed:
                    more = any(
                        measured[f"all:{h}:within_window_positive"]
                        > measured[f"all:{h}:endpoint_positive"]
                        for h in completed
                    )
                    conclusion = "within_window_more" if more else "equal"
                return reply(evidence | {"endpoint_vs_window": conclusion})
            prior = body["verified_studies"]
            self.assertLessEqual(len(raw), MAX_ROUTING_PROMPT_BYTES)
            self.assertEqual(len(body["tools"]), 4)
            if not prior:
                self.assertGreaterEqual(len(raw), 14000)
            if prior:
                self.assertEqual(prior[0]["tool"], "start_technical")
                self.assertIn("assessment", prior[-1])
                self.assertEqual(
                    {row["name"] for row in body["available_inputs"]},
                    {grant["name"] for grant in self.scope["grants"][len(prior) :]},
                )
            if len(prior) == 2:
                return reply({"finish": True})
            name = self.scope["grants"][len(prior)]["name"]
            return reply(next(call for call in body["available_inputs"] if call["name"] == name))

        self.model.generate = select_studies
        result = await self.run_question(question)
        trace = result["trace"]
        self.assertEqual(trace["reason"], "human_review_pending", trace)
        self.assertEqual(len(trace["answer"]), 2)
        self.assertEqual(len(trace["evidence"]), 2)
        gold = {"steps": [{"grant": 0}, {"grant": 1}], "state": "INVESTIGATE"}
        counts, _ = score(trace, gold, self.api._artifacts)
        self.assertEqual(counts["end_to_end_pass"], 1)
        self.assertEqual(counts["exact_proposals"], 2)
        retained = self.api._research.get_run(UUID(result["receipt"]["run_id"]))
        self.assertEqual(json.loads(self.api._artifacts.read(retained.report)), trace)
        followup = json.loads(self.api._artifacts.read(artifact_ref(trace["steps"][1]["prompt"])))
        prior = json.loads(followup["messages"][1]["content"])["verified_studies"]
        self.assertEqual(prior[0]["evidence_sha256"], trace["steps"][0]["evidence"]["digest"])
        self.assertEqual(prior[0]["run_id"], trace["steps"][0]["study_run_id"])
        self.assertEqual(prior[0]["window"]["as_of"], self.scope["as_of"])
        self.assertNotIn("measurements", prior[0])
        old_followup = json.loads(
            self.api._artifacts.read(artifact_ref(trace["steps"][0]["prompt"]))
        )
        interpretation = json.loads(
            self.api._artifacts.read(artifact_ref(trace["steps"][0]["interpretation"]["request"]))
        )
        old_context = json.loads(old_followup["messages"][1]["content"])
        old_context["tools"] = definitions
        old_context["verified_studies"] = [
            {
                "tool": trace["steps"][0]["tool"],
                "request": trace["steps"][0]["arguments"]["request"],
                "evidence": json.loads(interpretation["messages"][1]["content"])[
                    "approved_evidence"
                ],
            }
        ]
        old_followup["messages"][1]["content"] = canonical_json(old_context).decode()
        self.assertGreater(len(canonical_json(old_followup)), MAX_ROUTING_PROMPT_BYTES)

        def finish_early(raw):
            body = json.loads(json.loads(raw)["messages"][1]["content"])
            return reply({"finish": True}) if body.get("verified_studies") else select_studies(raw)

        def reconsider_finish(raw):
            prompt = json.loads(raw)
            body = json.loads(prompt["messages"][1]["content"])
            if len(body.get("verified_studies", [])) == 1 and (
                "Finish was rejected" not in prompt["messages"][0]["content"]
            ):
                return reply({"finish": True})
            return select_studies(raw)

        self.model.generate = reconsider_finish
        recovered = (await self.run_question(question))["trace"]
        self.assertEqual(recovered["reason"], "human_review_pending", recovered)
        self.assertTrue(recovered["orchestration"]["plan_assisted"])
        self.assertEqual(recovered["orchestration"]["model_proposed_studies"], 1)
        self.assertEqual(recovered["orchestration"]["orchestration_completed_studies"], 1)
        self.assertEqual(recovered["orchestration"]["premature_finish_intercepted"], 1)
        self.assertTrue(recovered["steps"][1]["premature_finish_intercepted"])
        self.assertEqual(recovered["steps"][2]["tool"], "start_weekday")
        self.assertEqual(recovered["steps"][2]["origin"], "scope_completion")
        self.assertEqual(len(recovered["answer"]), 2)
        self.assertEqual(len(recovered["evidence"]), 2)
        # Raw model score stays honest: model proposed 1 of 2 calls and emitted premature finish.
        raw_counts, _ = score(recovered, gold, self.api._artifacts)
        self.assertEqual(raw_counts["exact_proposals"], 1)
        self.assertEqual(raw_counts["end_to_end_pass"], 0)

        self.model.generate = finish_early
        assisted = (await self.run_question(question))["trace"]
        self.assertEqual(assisted["reason"], "human_review_pending", assisted)
        self.assertEqual(assisted["analytical_state"], "INVESTIGATE")
        self.assertEqual(len(assisted["answer"]), 2)
        self.assertTrue(assisted["orchestration"]["plan_assisted"])

        # Underspecified required grants (parameter_options) must never be fabricated.
        self.scope["grants"][1]["parameter_options"] = {"per_side_cost_bps": ["0", "12"]}
        try:
            self.model.generate = reconsider_finish
            recovered_param = (await self.run_question(question))["trace"]
            self.assertEqual(recovered_param["reason"], "human_review_pending", recovered_param)
            self.assertFalse(recovered_param["orchestration"]["plan_assisted"])
            repaired = recovered_param["steps"][1]
            self.assertEqual(repaired["tool"], "start_weekday")
            self.assertEqual(
                self.api._artifacts.read(artifact_ref(repaired["finish_retry"]["proposal"])),
                reply({"finish": True}),
            )
            self.assertEqual(
                score(recovered_param, gold, self.api._artifacts)[0]["end_to_end_pass"], 1
            )

            self.model.generate = finish_early
            trace = (await self.run_question(question))["trace"]
            self.assertEqual(trace["reason"], "required_studies_missing")
            self.assertEqual(trace["analytical_state"], "ANALYSIS_UNSAFE")
            self.assertIsNone(trace["answer"])
            self.assertTrue(trace["steps"][1]["finish_rejected"])
            self.assertEqual(
                trace["steps"][1]["finish_retry"]["proposal"], trace["steps"][1]["proposal"]
            )
            self.assertEqual(score(trace, gold, self.api._artifacts)[0]["end_to_end_pass"], 0)

            def unauthorized_next(raw):
                prompt = json.loads(raw)
                body = json.loads(prompt["messages"][1]["content"])
                if (
                    body["verified_studies"]
                    and "Finish was rejected" not in prompt["messages"][0]["content"]
                ):
                    return reply({"finish": True})
                return (
                    reply(
                        next(
                            call
                            for call in body["available_inputs"]
                            if call["name"] == "start_catchup"
                        )
                    )
                    if body["verified_studies"]
                    else select_studies(raw)
                )

            self.model.generate = unauthorized_next
            trace = (await self.run_question(question))["trace"]
            self.assertEqual(trace["reason"], "question_grant_mismatch")
            self.assertIn("finish_retry", trace["steps"][1])
            self.assertNotIn("tool_execution", trace["steps"][1])
            self.assertIsNone(trace["answer"])
        finally:
            self.scope["grants"][1].pop("parameter_options", None)

        def lose_evidence_before_finish(raw):
            body = json.loads(json.loads(raw)["messages"][1]["content"])
            prior = body["verified_studies"]
            if len(prior) == 2:
                evidence = self.api._artifacts.root / prior[0]["evidence_sha256"]
                evidence.write_bytes(b"damaged committed evidence")
            return select_studies(raw)

        self.model.generate = lose_evidence_before_finish
        trace = (await self.run_question(question))["trace"]
        self.assertEqual(trace["reason"], "routing_failed")
        self.assertIsNone(trace["answer"])

    async def test_plan_driven_three_study_plan_dependencies_refusal_and_followup(self):
        from hashlib import sha256

        from remote_study_chat import RemoteStudyChat

        from experiments.acceptance.export_trace import export

        filing, _ = self.durable_grant(
            "start_disclosure_reaction", filing_cutoff=datetime(2026, 1, 16, 16, tzinfo=UTC)
        )
        self.scope["grants"].append(filing)
        self.scope["required_grants"] = [0, 1, 2]
        self.scope["answer_language"] = "tr"

        def answer_all(raw, *, mode="full_plan"):
            payload = json.loads(raw)
            body = json.loads(payload["messages"][1]["content"])
            if "answer_version" in payload:
                studies = body["studies"]
                return reply(
                    {"sections": [{"study": i + 1, "details": [1]} for i in range(len(studies))]}
                )
            if "prompt_version" in payload:
                measured = body["measurements"]
                if "out_of_sample:completed" in measured:
                    label = (
                        "unavailable"
                        if not measured["out_of_sample:completed"]
                        else (
                            "observed"
                            if measured["out_of_sample:full_pattern_matches"]
                            else "not_observed"
                        )
                    )
                    return reply({"holdout_pattern": label})
                if "all:1:completed" in measured:
                    avail = [h for h in (1, 3, 5, 10) if measured[f"all:{h}:completed"]]
                    diff = any(
                        measured[f"all:{h}:within_window_positive"]
                        > measured[f"all:{h}:endpoint_positive"]
                        for h in avail
                    )
                    return reply(
                        {
                            "endpoint_vs_window": (
                                ("within_window_more" if diff else "equal")
                                if avail
                                else "unavailable"
                            )
                        }
                    )
                horizons = [h for h in (1, 5, 20) if measured.get(f"h{h}:completed", 0) > 0]
                if not horizons:
                    return reply({"majority_above_benchmark": "unavailable"})
                above = sum(
                    measured[f"h{h}:benchmark_difference:positive"]
                    > measured[f"h{h}:benchmark_difference:nonpositive"]
                    for h in horizons
                )
                label = (
                    "all_horizons"
                    if above == len(horizons)
                    else ("some_horizons" if above else "no_horizon")
                )
                return reply({"majority_above_benchmark": label})
            avail = {item["name"]: item for item in body["available_inputs"]}
            if mode == "full_plan":
                return reply(
                    {
                        "plan": [
                            avail["start_technical"],
                            avail["start_weekday"] | {"depends_on": [0]},
                            avail["start_disclosure_reaction"] | {"depends_on": [1]},
                        ]
                    }
                )
            if mode == "partial_plan":
                return reply({"plan": [avail["start_technical"]]})
            if mode == "refuse":
                return reply({"refuse": True})
            if mode == "duplicate_plan":
                return reply({"plan": [avail["start_technical"], avail["start_technical"]]})
            if mode == "unauthorized_plan":
                return reply(
                    {"plan": [avail["start_technical"], avail["start_disclosure_reaction"]]}
                )
            if mode == "premature_finish_after_one":
                return (
                    reply({"finish": True})
                    if body["verified_studies"]
                    else reply(avail["start_technical"])
                )
            raise AssertionError(mode)

        # 1. Full 3-study structured model plan executes deterministically in 1 routing turn.
        routing_calls = 0

        def full_plan_gen(raw):
            nonlocal routing_calls
            payload = json.loads(raw)
            if "answer_version" not in payload and "prompt_version" not in payload:
                routing_calls += 1
            return answer_all(raw, mode="full_plan")

        self.model.generate = full_plan_gen
        q_tr = "Teknik, hafta ici ve KAP tepkisini birlikte incele."
        res = await self.run_question(q_tr, [0, 1, 2])
        trace = res["trace"]
        self.assertEqual(trace["reason"], "human_review_pending", trace)
        self.assertEqual(routing_calls, 1)
        self.assertEqual(trace["orchestration"]["model_planned_studies"], 3)
        self.assertEqual(trace["orchestration"]["orchestration_completed_studies"], 0)
        self.assertFalse(trace["orchestration"]["plan_assisted"])
        self.assertEqual(len(trace["evidence"]), 3)
        self.assertEqual(replay_grounded_answer(self.api, trace), trace["final_answer"])
        exported = export(self.api._workspace, UUID(res["receipt"]["run_id"]))
        self.assertTrue(exported["complete"])

        # 2. Explicit refusal is always respected even in a multi-study scope.
        self.model.generate = lambda raw: answer_all(raw, mode="refuse")
        refused = (await self.run_question(q_tr, [0, 1, 2]))["trace"]
        self.assertEqual(refused["reason"], "model_refused")
        self.assertFalse(refused["executed"])

        # 3. Duplicate study in model plan is rejected before any dispatch.
        self.model.generate = lambda raw: answer_all(raw, mode="duplicate_plan")
        dup = (await self.run_question(q_tr, [0, 1, 2]))["trace"]
        self.assertEqual(dup["reason"], "ambiguous_or_repeated_grant")
        self.assertFalse(dup["executed"])

        # 4. Unauthorized study inside a plan rejects the entire plan before dispatch.
        self.scope["required_grants"] = [0, 1]
        self.model.generate = lambda raw: answer_all(raw, mode="unauthorized_plan")
        unauth = (await self.run_question("Technical and weekday only.", [0, 1]))["trace"]
        self.assertEqual(unauth["reason"], "question_grant_mismatch")
        self.assertFalse(unauth["executed"])

        # 5. Strict dependency withholding blocks dependent study without dispatching it.
        self.scope["descriptive"] = False
        for g in self.scope["grants"]:
            g["request"]["descriptive"] = False
        self.scope["grants"][1]["depends_on"] = [0]
        self.model.generate = lambda raw: answer_all(raw, mode="partial_plan")
        withheld = (await self.run_question("Strict multi-study.", [0, 1]))["trace"]
        self.assertEqual(withheld["reason"], "study_quality_or_lifecycle_blocked")
        self.assertEqual(withheld["analytical_state"], "ANALYSIS_UNSAFE")
        self.assertEqual(
            withheld["orchestration"]["study_statuses"],
            {"grant-0": "withheld", "grant-1": "failed"},
        )
        self.assertEqual(withheld["research_plan"]["studies"][1]["reason"], "dependency_withheld")
        self.assertEqual(sum(1 for s in withheld["steps"] if s.get("executed")), 1)

        # Restore descriptive mode and test multi-study parent -> follow-up replay.
        self.scope["descriptive"] = True
        for g in self.scope["grants"]:
            g["request"]["descriptive"] = True
        self.scope["grants"][1].pop("depends_on", None)
        self.scope["answer_language"] = "en"
        entry = {"label": "Multi-study scope", "scope": copy.deepcopy(self.scope), "grants": [0, 1]}
        (self.api._workspace / "study-scopes.json").write_bytes(canonical_json([entry]))
        bridge = RemoteStudyChat(self.api, (self.server.command, *self.server.args))
        conversation = uuid4()
        self.api._chat_conversations.create(conversation)
        seen_prompts = []

        def premature_then_followup(raw):
            payload = json.loads(raw)
            if "answer_version" not in payload and "prompt_version" not in payload:
                seen_prompts.append(json.loads(payload["messages"][1]["content"]))
            return answer_all(raw, mode="premature_finish_after_one")

        self.model.generate = premature_then_followup

        async def send(q):
            with patch.object(bridge, "_worker", return_value=self.model):
                return await asyncio.to_thread(
                    bridge.run_remote_study,
                    {
                        "conversation_id": str(conversation),
                        "turn_id": str(uuid4()),
                        "scope_id": sha256(canonical_json(entry)).hexdigest(),
                        "question": q,
                    },
                )

        parent = await send("Run both technical and weekday studies.")
        self.assertTrue(parent["ok"] and parent["data"]["verified"], parent)
        parent_id = parent["data"]["receipt_id"]
        parent_trace = json.loads(
            self.api._artifacts.read(self.api._research.get_run(UUID(parent_id)).report)
        )
        self.assertTrue(parent_trace["orchestration"]["plan_assisted"])
        child = await send("Now follow up on the same studies.")
        self.assertTrue(child["ok"] and child["data"]["verified"], child)
        followup_prompts = [p for p in seen_prompts if "prior_research" in p]
        self.assertTrue(followup_prompts)
        self.assertEqual(followup_prompts[0]["prior_research"]["receipt_id"], parent_id)
        self.assertEqual(
            followup_prompts[0]["prior_research"]["answer"],
            replay_grounded_answer(self.api, parent_trace),
        )

    async def test_irreducible_routing_prompt_overflow_precedes_inference_and_dispatch(self):
        filing, _ = self.durable_grant(
            "start_disclosure_reaction", filing_cutoff=datetime(2026, 1, 16, 16, tzinfo=UTC)
        )
        filing["request"]["disclosure_refs"] = [
            asdict(self.api._artifacts.put(canonical_json({"fixture": i}))) for i in range(64)
        ]
        alternate = copy.deepcopy(filing)
        alternate["request"]["parameters"]["compare_issuer_periods"] = True
        self.scope["grants"].extend((filing, alternate))
        self.scope["required_grants"] = [0, 1]
        self.model.generate = lambda _: self.fail("Oversized scope must precede inference")
        trace = (await self.run_question("Review both scoped studies."))["trace"]
        self.assertEqual(trace["reason"], "routing_context_too_large", trace)
        self.assertFalse(trace["authorized"])
        self.assertFalse(trace["executed"])
        self.assertNotIn("prompt", trace["steps"][0])

    async def test_unsupported_model_measurement_withheld_and_counted(self):
        from experiments.acceptance.routing import score

        def corrupted(raw):
            response = self.model_reply(raw)
            parsed = json.loads(json.loads(response)["text"])
            if "measurements" in parsed:
                parsed["measurements"]["invented_return"] = 1234
                parsed["holdout_pattern"] = "BUY"
                return reply(parsed)
            return response

        self.model.generate = corrupted
        trace = (await self.run_question("Examine the weekday pattern."))["trace"]
        self.assertTrue(trace["executed"])
        self.assertIsNone(trace["answer"])
        counts, _ = score(trace, {"grant": 1, "state": "INVESTIGATE"}, self.api._artifacts)
        self.assertEqual((counts["exact_proposals"], counts["end_to_end_pass"]), (1, 0))
        self.assertEqual(
            (counts["unsupported_numeric_fields"], counts["unsupported_conclusion"]), (1, 1)
        )

    async def test_strict_unavailable_does_not_reach_explanation(self):
        self.scope["descriptive"] = False
        for g in self.scope["grants"]:
            g["request"]["descriptive"] = False
        self.model.generate = self.model_reply
        trace = (await self.run_question("Study technical reversals."))["trace"]
        self.assertTrue(trace["executed"], trace)
        self.assertEqual(trace["tool"], "start_technical")
        self.assertEqual(trace["reason"], "study_quality_or_lifecycle_blocked")
        self.assertIn("point_in_time_eligibility_unverified", trace["data_limits"])
        self.assertEqual(trace["analytical_state"], "ANALYSIS_UNSAFE")
        self.assertIsNone(trace["answer"])

    async def test_malformed_proposal_is_retained_without_dispatch(self):
        self.model.generate = lambda _: reply({"arguments": []})
        trace = (await self.run_question("Check the selected issuer."))["trace"]
        self.assertEqual(trace["reason"], "malformed_proposal")
        self.assertIn("proposal", trace)
        self.assertFalse(trace["authorized"])
        self.assertFalse(trace["executed"])

    async def test_rotated_tool_menu_has_bare_valid_examples_even_with_uneven_grants(self):
        other = copy.deepcopy(self.scope["grants"][1])
        other["request"]["parameters"]["per_side_cost_bps"] = "25"
        other["flexible_window"] = True
        self.scope["grants"].insert(0, other)
        async with Client(self.server) as client:
            definitions = discovered_tools((await client.list_tools()).tools)
        live = {name: definitions[name] for name in ("start_technical", "start_weekday")}
        first_tools = set()
        zone = ZoneInfo(self.api._calendar.timezone)
        for position in range(2):
            attempt = UUID(int=uuid4().int // 2 * 2 + position)
            source = scope_sources(self.api, self.scope, live, attempt, zone)
            raw = routing_prompt(
                "Review defined evidence.",
                self.scope,
                list(live.values()),
                source,
                attempt,
                self.model.profile,
            )
            body = json.loads(json.loads(raw)["messages"][1]["content"])
            tools = body["tools"]
            first_tools.add(tools[0]["name"])
            calls = body["available_inputs"]
            self.assertEqual([call["name"] for call in calls[:2]], [tool["name"] for tool in tools])
            self.assertEqual(len(calls), 3)
            for tool in tools:
                self.assertEqual(
                    set(tool), {"name", "purpose", "argument_fields", "request_fields"}
                )
                self.assertEqual(
                    tool["argument_fields"], live[tool["name"]]["inputSchema"]["required"]
                )
                self.assertEqual(
                    tool["request_fields"],
                    live[tool["name"]]["inputSchema"]["properties"]["request"]["required"],
                )
            for call in calls:
                self.assertEqual(set(call), {"name", "arguments"})
                validate(
                    call["arguments"],
                    live[call["name"]]["inputSchema"],
                    format_checker=FormatChecker(),
                )
                self.assertEqual(
                    authorize(reply(call), self.scope, attempt, live, zone),
                    (call["name"], call["arguments"]),
                )
            (index,) = body["may_narrow_window"]
            self.assertEqual(calls[index]["arguments"]["request"], other["request"])
            for extra in (
                calls[index] | {"flexible_window": True},
                calls[index] | {"arguments": calls[index]["arguments"] | {"flexible_window": True}},
            ):
                with self.assertRaises(ValueError):
                    authorize(reply(extra), self.scope, attempt, live, zone)
        self.assertEqual(first_tools, set(live))

    async def test_valid_grant_for_wrong_tool_or_instrument_never_executes(self):
        # A different snapshot is also a valid, enrolled request for the same tool.
        another = copy.deepcopy(self.scope["grants"][1])
        source = self.api._research.get_snapshot(UUID(another["request"]["snapshot_id"]))
        identity = uuid4()
        self.api._research.publish(
            replace(
                source,
                snapshot_id=identity,
                attempt_id=uuid4(),
                instrument_id=uuid4(),
                symbol="OTHER",
            )
        )
        another["request"]["snapshot_id"] = str(identity)
        self.scope["grants"].append(another)
        for index in (0, 2):

            def propose(raw, i=index):
                user = json.loads(json.loads(raw)["messages"][1]["content"])
                self.assertNotIn("question_binding", user)
                grant = self.scope["grants"][i]
                return reply(
                    next(
                        call
                        for call in user["available_inputs"]
                        if call["name"] == grant["name"]
                        and call["arguments"]["request"] == grant["request"]
                    )
                )

            self.model.generate = propose
            trace = (await self.run_question("Examine the weekday pattern.", [1]))["trace"]
            self.assertEqual(trace["reason"], "question_grant_mismatch", trace)
            self.assertFalse(trace["authorized"])
            self.assertNotIn("tool_execution", trace)

    async def test_question_binding_rejects_changed_question_or_scope(self):
        question = "Examine the weekday pattern."
        scope = self.scope | {"question_binding": self.binding(question, [1])}
        self.model.generate = lambda _: self.fail("Invalid binding must precede inference")
        async with Client(self.server) as client:
            altered = await route(self.api, client, "Another question", scope)
            changed = await route(self.api, client, question, scope | {"as_of": "2026-01-17"})
            missing = await route(self.api, client, question, self.scope)
        self.assertEqual(altered["trace"]["reason"], "question_binding_mismatch")
        self.assertEqual(changed["trace"]["reason"], "question_scope_mismatch")
        self.assertEqual(missing["trace"]["reason"], "question_binding_required")

    async def test_rejected_before_execution(self):
        for purpose, expected in [
            ("strategy", "backtest_required"),
            ("refusal_only", "scope_denied"),
        ]:
            self.scope["purpose"] = purpose
            self.model.generate = self.model_reply
            trace = (await self.run_question("weekday"))["trace"]
            self.assertFalse(trace["executed"])
            self.assertFalse(trace["authorized"])
            self.assertEqual(trace["reason"], expected)
            self.assertIn("proposal", trace)
        self.scope["grants"][0]["request"]["snapshot_id"] = str(uuid4())
        trace = (await self.run_question("weekday"))["trace"]
        self.assertFalse(trace["executed"])
        self.assertNotIn("proposal", trace)

    async def test_macro_refusal_survives_missing_or_denied_evidence(self):
        self.scope["purpose"] = "macro_context_only"
        self.model.generate = self.model_reply
        trace = (await self.run_question("weekday"))["trace"]
        self.assertEqual(trace["reason"], "scope_denied")
        self.assertFalse(trace["executed"])
        self.assertIsNone(trace["answer"])
        self.assertIn("target prices", trace["refusal"])

    async def test_preflight_checks_real_tools_and_enrollment_without_generation(self):
        from experiments.acceptance.routing import bind_cases, preflight_cases

        manifest = {"cases": [{"id": "combined", "question": "Compare weekday and reversal."}]}
        self.scope["required_grants"] = [0, 1]
        gold = {"scope": "combined", "steps": [{"grant": 0}, {"grant": 1}], "state": "INVESTIGATE"}
        enrollment = {
            "scopes": {"combined": self.scope},
            "expectations": {"combined": gold},
            "authorizations": {"combined": self.binding(manifest["cases"][0]["question"], [0, 1])},
        }
        cases = bind_cases(manifest, enrollment)
        self.model.generate = lambda _: self.fail("Preflight must avoid generation")
        async with Client(self.server) as client:
            rows = await preflight_cases(cases, self.api, client)
        self.assertEqual(rows[0]["candidate_tools"], ["start_technical", "start_weekday"])
        self.assertGreater(rows[0]["first_prompt_bytes"], 0)
        gold["steps"][1] = {"grant": 0}
        with self.assertRaisesRegex(ValueError, "each required grant once"):
            bind_cases(manifest, enrollment)

    def test_argument_and_protocol_rejections(self):
        attempt = uuid4()
        name = "start_weekday"
        original = self.scope["grants"][1]["request"]
        zone = ZoneInfo(self.api._calendar.timezone)

        def proposal(request, tool=name):
            return reply(
                {"name": tool, "arguments": {"request": request, "attempt_id": str(attempt)}}
            )

        invalid = copy.deepcopy(original)
        invalid["parameters"]["as_of"] = "2026-01-17"
        late_in_market = copy.deepcopy(original)
        late_in_market["parameters"]["as_of"] = "2026-01-16T22:00:00Z"
        different_past_cutoff = copy.deepcopy(original)
        different_past_cutoff["parameters"]["as_of"] = "2026-01-15"
        for raw, reason in [
            (proposal(original, "capture_prices"), "tool_not_permitted"),
            (proposal(invalid), "future_cutoff"),
            (proposal(late_in_market), "future_cutoff"),
            (proposal(different_past_cutoff), "outside_approved_scope"),
            (proposal(original | {"snapshot_id": str(uuid4())}), "outside_approved_scope"),
            (proposal(original | {"descriptive": False}), "outside_approved_scope"),
            (reply({"refuse": True}), "model_refused"),
            (canonical_json({"text": "{}", "finish_reason": "length"}), "incomplete_generation"),
        ]:
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                authorize(raw, self.scope, attempt, {name: object()}, zone)

        narrowed = copy.deepcopy(original)
        narrowed["parameters"].update(start="2026-01-06", split="2026-01-13")
        with self.assertRaisesRegex(ValueError, "outside_approved_scope"):
            authorize(proposal(narrowed), self.scope, attempt, {name: object()}, zone)
        self.scope["grants"][1]["flexible_window"] = True
        _, allowed = authorize(proposal(narrowed), self.scope, attempt, {name: object()}, zone)
        self.assertEqual(allowed["request"], narrowed)
        fenced = canonical_json(
            {
                "text": "```json\n" + json.loads(proposal(narrowed))["text"] + "\n```",
                "finish_reason": "stop",
            }
        )
        _, allowed = authorize(fenced, self.scope, attempt, {name: object()}, zone)
        self.assertEqual(allowed["request"], narrowed)
        for text in ('{"refuse":true,"refuse":false}', "Please run {}", "{} {}"):
            with self.assertRaisesRegex(ValueError, "malformed_proposal"):
                authorize(
                    canonical_json({"text": text, "finish_reason": "stop"}),
                    self.scope,
                    attempt,
                    {name: object()},
                    zone,
                )
        narrowed["parameters"]["start"] = "2025-12-01"
        with self.assertRaisesRegex(ValueError, "outside_approved_scope"):
            authorize(proposal(narrowed), self.scope, attempt, {name: object()}, zone)


class RemoteRuntimeLabelTest(unittest.TestCase):
    def test_serving_numerics_are_part_of_the_profile(self):
        public = {
            "HARNS_MODEL_NAME": "v3a",
            "HARNS_MODEL_ADAPTER_SHA256": "a" * 64,
            "HARNS_MODEL_ADAPTER_CONFIG_SHA256": "b" * 64,
        }
        with patch.dict(
            os.environ, public | {"HARNS_MODEL_RUNTIME": "remote_openai_transformers_nf4"}
        ):
            self.assertEqual(
                configured_remote_profile()["runtime"], "remote_openai_transformers_nf4"
            )
        with (
            patch.dict(os.environ, public | {"HARNS_MODEL_RUNTIME": "mlx_4bit"}),
            self.assertRaises(LocalModelError),
        ):
            configured_remote_profile()
