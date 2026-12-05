"""Generate bounded study responses through an explicitly configured OpenAI endpoint."""

import os
import re
import ssl
from collections.abc import Mapping
from contextlib import closing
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
CANDIDATE_PROFILE_FIELDS = frozenset(
    {
        "HARNS_MODEL_BASE_ID",
        "HARNS_MODEL_BASE_REVISION",
        "HARNS_MODEL_ADAPTER_REPO",
    }
)
# Budget for JSON escaping around the worker-compatible payload and API metadata.
_MAX_HTTP_RESPONSE = 6 * MAX_INTERPRETATION_RESPONSE_BYTES + 4096


class RemoteModelError(LocalModelError):
    """An inference error with a diagnostic safe to include in the routing trace."""


def remote_model_enabled() -> bool:
    return any(name in os.environ for name in (_ENDPOINT, _API_KEY, _NAME))


def configured_remote_profile(settings: Mapping[str, str] | None = None) -> dict[str, str] | None:
    """Read the expected public identity without opening a connection."""
    settings = os.environ if settings is None else settings
    name = settings.get(_NAME)
    if name is None:
        return None
    weights, config = settings.get(_ADAPTER, ""), settings.get(_ADAPTER_CONFIG, "")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,127}", name):
        raise LocalModelError("Set HARNS_MODEL_NAME to the served LoRA alias.")
    if not all(re.fullmatch(r"[a-f0-9]{64}", digest) for digest in (weights, config)):
        raise LocalModelError(
            "Set HARNS_MODEL_ADAPTER_SHA256 and HARNS_MODEL_ADAPTER_CONFIG_SHA256 "
            "to the lowercase PEFT file digests."
        )
    runtime = settings.get(_RUNTIME, RUNTIME)
    if runtime not in RUNTIMES:
        raise LocalModelError(f"Set HARNS_MODEL_RUNTIME to one of: {', '.join(RUNTIMES)}.")
    base, revision, adapter = MODEL_ID, MODEL_REVISION, ADAPTER_REPO
    if CANDIDATE_PROFILE_FIELDS & settings.keys():
        base = settings.get("HARNS_MODEL_BASE_ID", "")
        revision = settings.get("HARNS_MODEL_BASE_REVISION", "")
        adapter = settings.get("HARNS_MODEL_ADAPTER_REPO", "")
        repo_id = r"[A-Za-z0-9][A-Za-z0-9._-]{0,95}/[A-Za-z0-9][A-Za-z0-9._-]{0,95}"
        if (
            runtime != RUNTIME
            or not re.fullmatch(repo_id, base)
            or not re.fullmatch(repo_id, adapter)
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
    key = settings.get(_API_KEY)
    if key and any(key in value for value in profile.values()):
        raise LocalModelError("Keep the remote model API key separate from the public profile.")
    return profile


class RemoteStudyModel:
    def __init__(self, settings: Mapping[str, str] | None = None) -> None:
        settings = os.environ if settings is None else settings
        profile = configured_remote_profile(settings)
        if profile is None:
            raise LocalModelError("Configure the remote study model alias and PEFT digests.")
        self.profile = profile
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
                            "Check endpoint access and the served LoRA alias."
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
                raise RemoteModelError("Remote model reported a different LoRA alias.")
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
        return payload
