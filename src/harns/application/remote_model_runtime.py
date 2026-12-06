"""Generate bounded study responses through an explicitly configured OpenAI endpoint."""

import os
import re
import ssl
from collections.abc import Mapping
from contextlib import closing
from contextvars import ContextVar
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from urllib.parse import urlsplit

import certifi

from harns.application.local_model_install import LocalModelError
from harns.application.local_runtime import MAX_INTERPRETATION_RESPONSE_BYTES
from harns.application.snapshots import canonical_json
from harns.application.verification import read_json

# The serving numerics are part of the model identity: a PEFT adapter trained on the
# NF4 base can decide differently on another quantization of the same weights.
RUNTIMES = ("remote_openai_vllm_bf16", "remote_openai_transformers_nf4")
RUNTIME = RUNTIMES[0]
FAILURE_REASON = "remote_model_request_failed"
MODEL_ID = "Qwen/Qwen3.5-4B"
MODEL_REVISION = "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"
ADAPTER_REPO = "efekurucay/HARNS-Qwen3.5-4B-LoRA"
_ENDPOINT = "HARNS_MODEL_BASE_URL"
_API_KEY = "HARNS_MODEL_API_KEY"
_NAME = "HARNS_MODEL_NAME"
_ADAPTER = "HARNS_MODEL_ADAPTER_SHA256"
_ADAPTER_CONFIG = "HARNS_MODEL_ADAPTER_CONFIG_SHA256"
_RUNTIME = "HARNS_MODEL_RUNTIME"
_VARIANT = "HARNS_MODEL_VARIANT"
_BASE_ID = "HARNS_MODEL_BASE_ID"
_BASE_REVISION = "HARNS_MODEL_BASE_REVISION"
_MAX_MODEL_LEN = "HARNS_MODEL_MAX_LEN"
_ADAPTER_REPO = "HARNS_MODEL_ADAPTER_REPO"
REMOTE_ADAPTER_FIELDS = frozenset({_ADAPTER, _ADAPTER_CONFIG, _ADAPTER_REPO})
CANDIDATE_PROFILE_FIELDS = frozenset(
    {_BASE_ID, _BASE_REVISION, _ADAPTER_REPO, _VARIANT, _MAX_MODEL_LEN}
)
_REPO_ID = r"[A-Za-z0-9][A-Za-z0-9._-]{0,95}/[A-Za-z0-9][A-Za-z0-9._-]{0,95}"
# Budget for JSON escaping around the worker-compatible payload and API metadata.
_MAX_HTTP_RESPONSE = 6 * MAX_INTERPRETATION_RESPONSE_BYTES + 4096


class RemoteModelError(LocalModelError):
    """An inference error with a diagnostic safe to include in the routing trace."""


def remote_model_enabled() -> bool:
    return any(name in os.environ for name in (_ENDPOINT, _API_KEY, _NAME))


def pinned_base_profile(profile: Mapping[str, str]) -> bool:
    budget = profile.get("max_model_len", "")
    return (
        set(profile)
        == {
            "variant",
            "runtime",
            "model_id",
            "revision",
            "tokenizer_revision",
            "precision",
            "server_model",
            "max_model_len",
        }
        and profile["variant"] == "base"
        and profile["runtime"] == RUNTIME
        and profile["precision"] == "bfloat16"
        and profile["model_id"] == profile["server_model"]
        and bool(re.fullmatch(_REPO_ID, profile["model_id"]))
        and bool(re.fullmatch(r"[a-f0-9]{40}", profile["revision"]))
        and profile["tokenizer_revision"] == profile["revision"]
        and bool(re.fullmatch(r"[0-9]{4,5}", budget))
        and 2048 <= int(budget) <= 24576
    )


def configured_remote_profile(settings: Mapping[str, str] | None = None) -> dict[str, str] | None:
    """Read the expected public identity without opening a connection."""
    settings = os.environ if settings is None else settings
    name = settings.get(_NAME)
    if name is None:
        return None
    variant = settings.get(_VARIANT, "adapter")
    runtime = settings.get(_RUNTIME, RUNTIME)
    if variant == "base":
        revision = settings.get(_BASE_REVISION, "")
        profile = {
            "variant": "base",
            "runtime": runtime,
            "model_id": settings.get(_BASE_ID, ""),
            "revision": revision,
            "tokenizer_revision": revision,
            "precision": "bfloat16",
            "server_model": name,
            "max_model_len": settings.get(_MAX_MODEL_LEN, "24576"),
        }
        if REMOTE_ADAPTER_FIELDS & settings.keys() or not pinned_base_profile(profile):
            raise LocalModelError("Base-only research requires a pinned BF16 base and no adapter.")
        return _public_profile(profile, settings)
    if variant != "adapter" or _MAX_MODEL_LEN in settings:
        raise LocalModelError("Select a supported remote model profile.")
    weights, config = settings.get(_ADAPTER, ""), settings.get(_ADAPTER_CONFIG, "")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,127}", name):
        raise LocalModelError("Set HARNS_MODEL_NAME to the served LoRA alias.")
    if not all(re.fullmatch(r"[a-f0-9]{64}", digest) for digest in (weights, config)):
        raise LocalModelError(
            "Set HARNS_MODEL_ADAPTER_SHA256 and HARNS_MODEL_ADAPTER_CONFIG_SHA256 "
            "to the lowercase PEFT file digests."
        )
    if runtime not in RUNTIMES:
        raise LocalModelError(f"Set HARNS_MODEL_RUNTIME to one of: {', '.join(RUNTIMES)}.")
    base, revision, adapter = MODEL_ID, MODEL_REVISION, ADAPTER_REPO
    if {_BASE_ID, _BASE_REVISION, _ADAPTER_REPO} & settings.keys():
        base = settings.get(_BASE_ID, "")
        revision = settings.get(_BASE_REVISION, "")
        adapter = settings.get(_ADAPTER_REPO, "")
        if (
            runtime != RUNTIME
            or not re.fullmatch(_REPO_ID, base)
            or not re.fullmatch(_REPO_ID, adapter)
            or not re.fullmatch(r"[a-f0-9]{40}", revision)
        ):
            raise LocalModelError("A candidate profile requires a pinned base, adapter and BF16.")
    if name == base:
        raise LocalModelError("Set HARNS_MODEL_NAME to the served LoRA alias.")
    profile = {
        "runtime": runtime,
        "model_id": base,
        "revision": revision,
        "adapter_repo": adapter,
        "adapter_sha256": weights,
        "adapter_config_sha256": config,
        "server_model": name,
    }
    return _public_profile(profile, settings)


def _public_profile(profile: dict[str, str], settings: Mapping[str, str]) -> dict[str, str]:
    key = settings.get(_API_KEY)
    if key and any(key in value for value in profile.values()):
        raise LocalModelError("Keep the remote model API key separate from the public profile.")
    return profile


class RemoteStudyModel:
    def __init__(self, settings: Mapping[str, str] | None = None) -> None:
        settings = os.environ if settings is None else settings
        profile = configured_remote_profile(settings)
        if profile is None:
            raise LocalModelError("Configure a pinned remote study model profile.")
        self.profile = profile
        self._usage: ContextVar[tuple[dict[str, int], ...]] = ContextVar("model_usage", default=())
        self._api_key = settings.get(_API_KEY, "")
        if not re.fullmatch(r"[A-Za-z0-9._~+/=-]+", self._api_key):
            raise LocalModelError("Set HARNS_MODEL_API_KEY to a valid bearer token.")
        url = settings.get(_ENDPOINT, "")
        try:
            address = urlsplit(url)
            host, port = address.hostname, address.port
            path = address.path.rstrip("/")
            loopback = host in {"localhost", "127.0.0.1", "::1"}
            if (
                not re.fullmatch(r"[!-~]+", url)
                or not host
                or port == 0
                or address.username is not None
                or address.query
                or address.fragment
                or not path.endswith("/v1")
                or (address.scheme != "https" and not (loopback and address.scheme == "http"))
            ):
                raise ValueError
        except ValueError:
            raise LocalModelError(
                "Set HARNS_MODEL_BASE_URL to an HTTPS API root ending in /v1 "
                "(HTTP is allowed on loopback)."
            ) from None
        self._host = host
        self._port = port
        self._path = path + "/chat/completions"
        self._tls = (
            ssl.create_default_context(cafile=certifi.where())
            if address.scheme == "https"
            else None
        )

    def generate(self, request: bytes) -> bytes:
        prompt = read_json(request)
        if not isinstance(prompt, dict) or prompt.get("model") != self.profile:
            raise RemoteModelError("Study request differs from the configured remote model.")
        settings = prompt["settings"]
        body = canonical_json(
            {
                "model": self.profile["server_model"],
                "messages": prompt["messages"],
                "temperature": settings["temperature"],
                "max_tokens": settings["max_tokens"],
                "chat_template_kwargs": {"enable_thinking": settings["enable_thinking"]},
                "stream": False,
            }
        )
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        try:
            connection = (
                HTTPSConnection(self._host, self._port, timeout=10, context=self._tls)
                if self._tls
                else HTTPConnection(self._host, self._port, timeout=10)
            )
            with closing(connection):
                connection.connect()
                if connection.sock is not None:
                    connection.sock.settimeout(120)
                connection.request("POST", self._path, body, headers)
                with connection.getresponse() as response:
                    if response.status != 200:
                        raise RemoteModelError(
                            f"Remote model returned HTTP {response.status}. "
                            "Check endpoint access and the served model identity."
                        )
                    raw = response.read(_MAX_HTTP_RESPONSE + 1)
        except TimeoutError:
            raise RemoteModelError("Remote model endpoint timed out.") from None
        except (OSError, HTTPException):
            raise RemoteModelError("Could not reach the remote model endpoint.") from None
        if len(raw) > _MAX_HTTP_RESPONSE:
            raise RemoteModelError("Remote model response exceeds the size limit.")
        return self._worker_response(raw)

    def _worker_response(self, raw: bytes) -> bytes:
        try:
            response = read_json(raw)
            if not isinstance(response, dict):
                raise ValueError
            # The alias is a consistency check. It cannot attest to the served weights.
            if response.get("model") != self.profile["server_model"]:
                identity = "base model" if self.profile.get("variant") == "base" else "LoRA alias"
                raise RemoteModelError(f"Remote model reported a different {identity}.")
            (choice,) = response["choices"]
            content, finish = choice["message"]["content"], choice["finish_reason"]
            if not isinstance(content, str) or not isinstance(finish, str):
                raise ValueError
            payload = canonical_json({"text": content, "finish_reason": finish})
            if any(self._api_key in item for item in (content, finish)):
                raise RemoteModelError("Remote model response contained a credential.")
        except RemoteModelError:
            raise
        except (KeyError, TypeError, ValueError):
            raise RemoteModelError("Remote model returned an invalid chat completion.") from None
        if len(payload) > MAX_INTERPRETATION_RESPONSE_BYTES:
            raise RemoteModelError("Remote model response exceeds the size limit.")
        usage = response.get("usage")
        if isinstance(usage, dict):
            prompt, completion = usage.get("prompt_tokens"), usage.get("completion_tokens")
            if type(prompt) is int and type(completion) is int and min(prompt, completion) >= 0:
                counts = {"prompt_tokens": prompt, "completion_tokens": completion}
                self._usage.set((*self._usage.get()[-15:], counts))
        return payload

    def take_usage(self) -> tuple[dict[str, int], ...]:
        usage = self._usage.get()
        self._usage.set(())
        return usage
