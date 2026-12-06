"""No network is required to validate alternate remote model identity."""

import pytest

from harns.application.local_model_install import LocalModelError
from harns.application.remote_model_runtime import (
    MODEL_ID,
    MODEL_REVISION,
    configured_remote_profile,
)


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
