"""Exercise the native composer boundary without a network worker."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch
from uuid import uuid4

from controlled_chat import ControlledStudyChat

from harns.interfaces.desktop_api import DesktopAPI


class ComposerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.workspace = Path(temp.name)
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
        self.api = DesktopAPI(
            self.workspace,
            study_model_profile={"model_id": "fixture", "revision": "test"},
            generate_study=lambda _: b'{"text":"Fixture","finish_reason":"stop"}',
        )
        self.chat = ControlledStudyChat(self.api, ("harns",))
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

    def test_default_workspace_withholds_model_actions(self):
        api = DesktopAPI(self.workspace)
        chat = ControlledStudyChat(api, ("harns",))
        self.assertFalse(chat.get_remote_study_options({})["data"]["configured"])
        self.assertEqual(chat.run_remote_chat({})["error"]["code"], "model_unavailable")
        self.assertEqual(chat.run_remote_study({})["error"]["code"], "model_unavailable")
        self.assertEqual(api._chat_conversations.open(self.conversation, None)["turns"], [])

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
        with patch.object(
            self.api._study_interpretation,
            "generate",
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
        with patch.object(
            self.api._study_interpretation,
            "generate",
            return_value=b'{"text":"The stock price is 980","finish_reason":"stop"}',
        ):
            self.assertTrue(self.chat.run_remote_chat(values)["ok"])
        reply = self.api._chat_conversations.open(self.conversation, None)["turns"][0]["answer"]
        self.assertNotIn("980", reply)
        self.assertIn("scope", reply)
