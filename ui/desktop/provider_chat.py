"""Native-only provider settings, consent, and saved research responses."""

from sqlite3 import Error as SQLiteError
from threading import Lock
from time import time

from provider_credentials import NativeProviderCredentials

from harns.application.chat_context import validate_selection
from harns.application.chat_conversations import ChatSubmission
from harns.application.provider_research import ProviderResearch
from harns.application.providers import (
    PROVIDERS,
    ProviderError,
    StructuredProvider,
    provider_key,
    provider_model,
    provider_name,
)
from harns.application.verification import require_fields
from harns.storage.sqlite_connection import connect

_MAX_QUESTION_BYTES = 4096


def _failure(error):
    message = "HARNS could not read or save the provider settings. Check workspace access."
    if isinstance(error, ValueError):
        message = str(error)
    return {"ok": False, "error": {"code": "provider_request", "message": message}}


class ProviderChat:
    def __init__(self, api, confirm, *, credentials=None, client=None):
        self._api = api
        self._database = api._workspace / "harns.sqlite"
        self._credentials = (
            credentials if credentials is not None else NativeProviderCredentials(api._workspace)
        )
        self._confirm = confirm
        self._client = client if client is not None else StructuredProvider()
        self._consent = Lock()
        self._settings = Lock()
        self._closed = False

    def close(self):
        with self._settings:
            self._closed = True

    def _profile(self, provider):
        with connect(self._database) as connection:
            return connection.execute(
                "SELECT model, credential_revision, retry_after FROM provider_settings "
                "WHERE provider = ?",
                (provider,),
            ).fetchone()

    def get_provider_settings(self):
        try:
            with connect(self._database) as connection:
                saved = {
                    row["provider"]: row
                    for row in connection.execute(
                        "SELECT provider, model, input_tokens, output_tokens FROM provider_settings"
                    )
                }
            data = []
            for name in PROVIDERS:
                profile = saved.get(name)
                available = True
                configured = False
                if profile is not None:
                    try:
                        configured = self._credentials.has(name)
                    except ValueError:
                        available = False
                data.append(
                    {
                        "provider": name,
                        "model": profile["model"] if profile else "",
                        "credential_configured": configured,
                        "credential_store_available": available,
                        "input_tokens": profile["input_tokens"] if profile else 0,
                        "output_tokens": profile["output_tokens"] if profile else 0,
                    }
                )
            return {"ok": True, "data": data}
        except (OSError, SQLiteError, ValueError) as error:
            return _failure(error)

    def save_provider_settings(self, payload):
        try:
            fields = require_fields(payload, {"provider", "model", "api_key"})
            provider = provider_name(fields["provider"])
            model = provider_model(fields["model"])
            key = None if fields["api_key"] is None else provider_key(fields["api_key"])
            if key is not None and key in model:
                raise ValueError("Enter the model ID separately from the API key.")
            with self._settings, connect(self._database, write=True) as connection:
                connection.execute(
                    "INSERT INTO provider_settings (provider, model) VALUES (?, ?) "
                    "ON CONFLICT(provider) DO UPDATE SET model = excluded.model",
                    (provider, model),
                )
                if key is not None:
                    self._credentials.write(provider, key)
                    connection.execute(
                        "UPDATE provider_settings "
                        "SET credential_revision = credential_revision + 1 "
                        "WHERE provider = ?",
                        (provider,),
                    )
            return self.get_provider_settings()
        except (OSError, SQLiteError, ValueError) as error:
            return _failure(error)

    def remove_provider_credential(self, payload):
        try:
            provider = provider_name(require_fields(payload, {"provider"})["provider"])
            with self._settings, connect(self._database, write=True) as connection:
                self._credentials.remove(provider)
                connection.execute(
                    "UPDATE provider_settings SET credential_revision = credential_revision + 1 "
                    "WHERE provider = ?",
                    (provider,),
                )
            return self.get_provider_settings()
        except (OSError, SQLiteError, ValueError) as error:
            return _failure(error)

    def start_provider_stream(self, payload):
        from harns.interfaces.desktop_api import _bounded_json, _uuid

        try:
            _bounded_json(payload)
            fields = require_fields(
                payload, {"conversation_id", "prompt", "provider", "model", "context"}
            )
            identity = _uuid(fields["conversation_id"])
            provider = provider_name(fields["provider"])
            model = provider_model(fields["model"])
            prompt = fields["prompt"]
            if (
                not isinstance(prompt, str)
                or not prompt.strip()
                or len(prompt.encode()) > _MAX_QUESTION_BYTES
            ):
                raise ValueError("Enter a question of up to 4 KiB.")
            selected = validate_selection(fields["context"])
            if selected is None or not selected.run_ids:
                raise ValueError(
                    "Attach a verified weekday or technical-event report before sending."
                )
            submission = ChatSubmission(
                prompt,
                provider,
                model,
                {"snapshot_ids": list(selected.snapshot_ids), "run_ids": list(selected.run_ids)},
                None,
            )

            if not self._consent.acquire(blocking=False):
                raise ValueError("A provider confirmation is already open.")
            try:
                profile = self._profile(provider)
                if (
                    profile is None
                    or profile["model"] != model
                    or not self._credentials.has(provider)
                ):
                    raise ValueError(
                        "Configure this provider and model in Settings, then try again."
                    )
                if profile["retry_after"] > time():
                    raise ProviderError("rate_limit")
                label, host, _ = PROVIDERS[provider]
                approved = self._confirm(
                    f"Send this question to {label}?",
                    f"{label} ({host}) will receive your question, selected report metadata, "
                    f"and up to 12 verified measurement rows from one report.\n\nModel: {model}\n\n"
                    "This send can make two billable requests. Continue?",
                )
                if approved is not True:
                    return {"ok": True, "data": None}
                with self._settings:
                    current = self._profile(provider)
                    if self._closed or current is None or tuple(current) != tuple(profile):
                        raise ValueError(
                            "The provider settings changed. Review them and try again."
                        )
                    key = self._credentials.read(provider)
                    if key in prompt or key in model:
                        raise ValueError(
                            "Remove the API key from the question or model ID before sending."
                        )
                    research = ProviderResearch(
                        self._client,
                        provider,
                        model,
                        key,
                        lambda incoming, outgoing: self._record_usage(provider, incoming, outgoing),
                    )

                    def answer(cancellation):
                        try:
                            return research.answer(
                                prompt, selected.run_ids, self._api._chat_tool, cancellation
                            )
                        except ProviderError as error:
                            if error.retry_after:
                                self._record_cooldown(provider, error.retry_after)
                            raise

                    data = self._api._start_conversation_stream(identity, submission, task=answer)
                return {"ok": True, "data": data}
            finally:
                self._consent.release()
        except (OSError, SQLiteError, ValueError) as error:
            return _failure(error)

    def _record_usage(self, provider, incoming, outgoing):
        with connect(self._database, write=True) as connection:
            connection.execute(
                "UPDATE provider_settings SET input_tokens = input_tokens + ?, "
                "output_tokens = output_tokens + ? WHERE provider = ?",
                (incoming, outgoing, provider),
            )

    def _record_cooldown(self, provider, seconds):
        with connect(self._database, write=True) as connection:
            connection.execute(
                "UPDATE provider_settings SET retry_after = max(retry_after, ?) WHERE provider = ?",
                (int(time()) + seconds + 1, provider),
            )
