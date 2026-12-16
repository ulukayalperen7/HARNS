"""Exercise the native composer boundary without a network worker."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch
from uuid import uuid4

from remote_study_chat import RemoteStudyChat

from harns.application.remote_model_runtime import RUNTIME
from harns.interfaces.desktop_api import DesktopAPI


class ComposerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.workspace = Path(temp.name)
        self.settings = self.workspace / "remote-study.json"
        self.settings.write_text(
            json.dumps(
                {
                    "allow_outbound": True,
                    "HARNS_MODEL_NAME": "fixture",
                    "HARNS_MODEL_BASE_URL": "https://example.test/v1",
                    "HARNS_MODEL_RUNTIME": RUNTIME,
                    "HARNS_MODEL_ADAPTER_SHA256": "1" * 64,
                    "HARNS_MODEL_ADAPTER_CONFIG_SHA256": "2" * 64,
                }
            )
        )
        self.settings.chmod(0o600)
        self.scope = {
            "as_of": "2026-01-02",
            "descriptive": True,
            "purpose": "refusal_only",
            "grants": [],
        }
        manifest = self.workspace / "study-scopes.json"
        manifest.write_text(
            json.dumps([{"label": "Restricted", "scope": self.scope, "grants": []}])
        )
        manifest.chmod(0o600)
        credentials = patch.dict(
            os.environ,
            {
                "HARNS_MODEL_API_KEY": "fixture-token",
                "HARNS_MODEL_BASE_URL": "https://example.test/v1",
            },
        )
        credentials.start()
        self.addCleanup(credentials.stop)
        self.api = DesktopAPI(self.workspace, allow_environment_remote=False)
        self.chat = RemoteStudyChat(self.api, ("harns",))
        self.conversation, self.turn, self.receipt = (uuid4() for _ in range(3))
        self.api._chat_conversations.create(self.conversation)

    def test_selected_scope_binds_exact_question_and_saves_receipt(self):
        options = self.chat.get_remote_study_options({})
        self.assertNotIn("fixture-token", json.dumps(options))
        self.assertNotIn("example.test", json.dumps(options))
        selection = options["data"]["scopes"][0]["id"]
        values = dict(
            conversation_id=str(self.conversation),
            turn_id=str(self.turn),
            question="Submit an order?",
            scope_id=selection,
        )
        trace = {"scope": self.scope, "reason": "model_refused", "answer": None}
        route = AsyncMock(return_value={"trace": trace, "receipt": {"run_id": str(self.receipt)}})
        with patch.object(self.chat, "_route", route):
            self.assertFalse(self.chat.run_remote_study(values | {"scope_id": "unavailable"})["ok"])
            route.assert_not_called()
            result = self.chat.run_remote_study(values)
            self.assertTrue(result["ok"])
            self.assertFalse(result["data"]["verified"])
            self.assertEqual(
                route.await_args.args[1]["question_binding"]["question"], values["question"]
            )
            self.assertFalse(self.chat.run_remote_study(values)["ok"])
            route.assert_awaited_once()
        saved = self.api._chat_conversations.open(self.conversation, None)["turns"][0]
        self.assertEqual(saved["routing_receipt_id"], str(self.receipt))
        self.assertIn("No verified answer", saved["answer"])
        self.assertEqual(saved["cited_run_ids"], [])

    def test_candidate_configuration_is_explicit_and_keeps_private_settings_out_of_ui(self):
        config = json.loads(self.settings.read_text(encoding="utf-8"))
        config.update(
            HARNS_MODEL_BASE_ID="Qwen/Qwen3.5-9B",
            HARNS_MODEL_BASE_REVISION="a" * 40,
            HARNS_MODEL_ADAPTER_REPO="private/candidate",
        )
        self.settings.write_text(json.dumps(config), encoding="utf-8")
        self.assertEqual(self.chat._worker().profile["revision"], "a" * 40)
        options = self.chat.get_remote_study_options({})
        self.assertTrue(options["ok"])
        self.assertTrue(options["data"]["configured"])
        self.assertNotIn("fixture-token", json.dumps(options))
        self.assertNotIn("example.test", json.dumps(options))

    def test_controlled_composer_can_use_operator_environment_without_private_file(self):
        config = json.loads(self.settings.read_text(encoding="utf-8"))
        self.settings.unlink()
        config.pop("allow_outbound")
        config["HARNS_MODEL_API_KEY"] = "fixture-token"
        with patch.dict(os.environ, config, clear=True):
            self.assertFalse(self.chat.get_remote_study_options({})["data"]["configured"])
            with patch.dict(os.environ, {"HARNS_REMOTE_STUDY_WORKSPACE": str(self.workspace)}):
                reply = self.chat.get_remote_study_options({})
        self.assertTrue(reply["ok"])
        self.assertEqual(reply["data"]["model"], "fixture")
        self.assertNotIn("fixture-token", json.dumps(reply))

    def test_conversation_needs_no_scope_and_sends_only_recent_remote_turns(self):
        (self.workspace / "study-scopes.json").unlink()
        for runtime, prompt in [("mlx", "Private local message"), ("remote_study", "Hello")]:
            identity = uuid4()
            store = self.api._chat_conversations
            store.begin(self.conversation, identity, prompt, runtime, "fixture", None)
            store.finish(identity, "completed", answer="Hello again")
        payload = {
            "conversation_id": str(self.conversation),
            "turn_id": str(self.turn),
            "question": "anlamadım türkçe konuş",
        }
        with patch(
            "remote_study_chat.RemoteStudyModel.generate",
            return_value=b'{"text":"Merhaba","finish_reason":"stop"}',
        ) as generate:
            self.assertTrue(self.chat.run_remote_chat(payload)["ok"])
        sent = json.loads(generate.call_args.args[0])["messages"]
        self.assertEqual(
            [m["content"] for m in sent[1:]], ["Hello", "Hello again", payload["question"]]
        )
        saved = store.open(self.conversation, None)["turns"][-1]
        self.assertEqual(saved["answer"], "Merhaba")
        self.assertIsNone(saved["routing_receipt_id"])
        self.assertEqual(saved["cited_run_ids"], [])

    def test_restatement_uses_only_source_numbers_even_if_worker_writes_free_text(self):
        card = {
            "language": "tr",
            "summary": "Test döneminde örüntü yok.",
            "periods": [
                {"label": f"Dönem · {year}", "rows": [{"value": v} for v in values]}
                for year, values in [
                    ("2019", ["2 / 9", "+%1,25", "+%0,75", "+%0,28"]),
                    ("2020", ["0 / 4", "−%0,11", "−%0,30", "+%0,80"]),
                ]
            ],
        }
        model = Mock(profile={})
        model.generate.return_value = b'{"text":"Unknown figures 999","finish_reason":"stop"}'
        answer = self.chat._explain_weekday("Could you explain?", card, model)
        self.assertNotIn("999", answer)
        self.assertIn("9 haftanın 2 tanesinde", answer)
        self.assertIn("4 haftanın hiçbirinde", answer)
        self.assertIn("+%0,75", answer)
        self.assertIn("−%0,30", answer)

    def test_conversation_withholds_unsubstantiated_price(self):
        values = dict(
            conversation_id=str(self.conversation),
            turn_id=str(self.turn),
            question="What is the price?",
        )
        with patch(
            "remote_study_chat.RemoteStudyModel.generate",
            return_value=b'{"text":"The stock price is 980","finish_reason":"stop"}',
        ):
            self.assertTrue(self.chat.run_remote_chat(values)["ok"])
        reply = self.api._chat_conversations.open(self.conversation, None)["turns"][0]["answer"]
        self.assertNotIn("980", reply)
        self.assertIn("scope", reply)

    def test_workspace_requires_consent_and_rejects_file_credentials_and_endpoint_changes(self):
        initial = json.loads(self.settings.read_text())
        for change in (
            {"allow_outbound": False},
            {"HARNS_MODEL_API_KEY": "fixture-file-token"},
            {"HARNS_MODEL_BASE_URL": "https://other.example.test/v1"},
        ):
            with self.subTest(change=change):
                self.settings.write_text(json.dumps(initial | change))
                reply = self.chat.get_remote_study_options({})
                self.assertEqual(reply["error"]["code"], "study_configuration")
                self.assertNotIn("fixture", json.dumps(reply))

    @unittest.skipUnless(os.name == "posix", "POSIX private file permissions")
    def test_insecure_settings_have_no_public_details(self):
        self.settings.chmod(0o644)
        reply = self.chat.get_remote_study_options({})
        self.assertEqual(reply["error"]["code"], "study_configuration")
        self.assertNotIn("fixture-token", json.dumps(reply))
