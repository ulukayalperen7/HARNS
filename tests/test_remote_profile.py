"""No network is required to validate alternate remote model identity."""

import pytest

from harns.application.local_model_install import LocalModelError
from harns.application.remote_model_runtime import (
    MODEL_ID,
    MODEL_REVISION,
    RemoteStudyModel,
    configured_remote_profile,
    pinned_base_profile,
)
from harns.application.snapshots import canonical_json


def test_explicit_bf16_profile_does_not_change_the_existing_pin() -> None:
    base = {
        "HARNS_MODEL_NAME": "harns-fixture",
        "HARNS_MODEL_ADAPTER_SHA256": "a" * 64,
        "HARNS_MODEL_ADAPTER_CONFIG_SHA256": "b" * 64,
    }
    original = configured_remote_profile(base)
    assert original is not None
    assert (original["model_id"], original["revision"]) == (MODEL_ID, MODEL_REVISION)
    alternate = base | {
        "HARNS_MODEL_BASE_ID": "Qwen/Qwen3.5-9B",
        "HARNS_MODEL_BASE_REVISION": "c" * 40,
        "HARNS_MODEL_ADAPTER_REPO": "private/fixture",
    }
    profile = configured_remote_profile(alternate)
    assert profile is not None
    assert profile["model_id"] == "Qwen/Qwen3.5-9B"
    assert profile["revision"] == "c" * 40
    assert profile["runtime"] == "remote_openai_vllm_bf16"
    with pytest.raises(LocalModelError, match="candidate profile"):
        configured_remote_profile(alternate | {"HARNS_MODEL_BASE_REVISION": "main"})
    with pytest.raises(LocalModelError, match="candidate profile"):
        configured_remote_profile(
            alternate | {"HARNS_MODEL_RUNTIME": "remote_openai_transformers_nf4"}
        )
    assert configured_remote_profile(base) == original


def test_explicit_base_only_profile_and_usage_are_adapter_free() -> None:
    settings = {
        "HARNS_MODEL_VARIANT": "base",
        "HARNS_MODEL_NAME": "Qwen/Qwen3.5-9B",
        "HARNS_MODEL_BASE_ID": "Qwen/Qwen3.5-9B",
        "HARNS_MODEL_BASE_REVISION": "c" * 40,
        "HARNS_MODEL_MAX_LEN": "6144",
        "HARNS_MODEL_BASE_URL": "http://127.0.0.1:9/v1",
        "HARNS_MODEL_API_KEY": "test-fixture-key",
    }
    worker = RemoteStudyModel(settings)
    assert pinned_base_profile(worker.profile)
    assert worker.profile["tokenizer_revision"] == worker.profile["revision"]
    assert worker.profile["precision"] == "bfloat16"
    assert not any(name.startswith("adapter_") for name in worker.profile)
    response = canonical_json(
        {
            "model": worker.profile["server_model"],
            "choices": [{"message": {"content": '{"refuse":true}'}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 43, "completion_tokens": 6, "extra": "untrusted"},
        }
    )
    assert worker._worker_response(response) == canonical_json(
        {"text": '{"refuse":true}', "finish_reason": "stop"}
    )
    assert worker.take_usage() == ({"prompt_tokens": 43, "completion_tokens": 6},)
    assert worker.take_usage() == ()
    for invalid in (
        {"HARNS_MODEL_ADAPTER_REPO": "private/fixture"},
        {"HARNS_MODEL_BASE_REVISION": "main"},
        {"HARNS_MODEL_NAME": "harns-course-pilot"},
        {"HARNS_MODEL_MAX_LEN": "24577"},
        {"HARNS_MODEL_RUNTIME": "remote_openai_transformers_nf4"},
    ):
        with pytest.raises(LocalModelError, match="Base-only research"):
            configured_remote_profile(settings | invalid)
