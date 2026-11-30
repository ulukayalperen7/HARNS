"""Exercise the native composer boundary without a network worker."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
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
                    "HARNS_MODEL_API_KEY": "fixture-token",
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
        location = patch("remote_study_chat.default_workspace", return_value=self.workspace)
        location.start()
        self.addCleanup(location.stop)
        self.api = DesktopAPI(self.workspace)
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

    @unittest.skipUnless(os.name == "posix", "POSIX private file permissions")
    def test_insecure_settings_have_no_public_details(self):
        self.settings.chmod(0o644)
        reply = self.chat.get_remote_study_options({})
        self.assertEqual(reply["error"]["code"], "study_configuration")
        self.assertNotIn("fixture-token", json.dumps(reply))
