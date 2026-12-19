"""Read-only recognition of model identities used by retired study backends."""

import re
from collections.abc import Mapping

# Canonical public profiles from archive/qwen-research-final.
LOCAL_PROFILE_DIGESTS = frozenset(
    {
        "f90e249f515c9071eda13ea467524d09a9ef4334550e094f05e90c239b0b2cb2",
        "5e614e64fdd4b3a4ab05d9b0942a38f00f4b81a6b9e91c9da3edd89a1f79314a",
        "4664eac259da024633f600c6d3ac8163382a4b36a43e6fd20a1753981e1e3f92",
        "7dd73bebb6e5df7ad11b65982bafc23fb4a13ae7b94da0351faa04a8e9e9c587",
        "b67a7dce9a8e76a2eeea7ad2acd165edad7c76a63b7da0bee9a7e1e27287a65c",
        "cad3d7394b455d96fd046464b51fe0ed58f221f8393ab0b2e529551b8b284cfc",
        "d77bcb6ab1695b728da13693de7d6c266a59b3ff12a5df601a8087145bc65687",
        "bd846f2cbeaaea4ecaab6c28330cf8fad8591bf1c5b9d29abd3c216670e2a002",
        "60dd10310ee0c8819beb675bee56af96c5c2e7953a2959cdeede0af1a128c0e0",
    }
)

REMOTE_RUNTIMES = ("remote_openai_vllm_bf16", "remote_openai_transformers_nf4")
REMOTE_FAILURE = "remote_model_request_failed"
_REPO_ID = r"[A-Za-z0-9][A-Za-z0-9._-]{0,95}/[A-Za-z0-9][A-Za-z0-9._-]{0,95}"


def _historical_base(profile: Mapping[str, str]) -> bool:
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
        and profile["runtime"] == REMOTE_RUNTIMES[0]
        and profile["precision"] == "bfloat16"
        and profile["model_id"] == profile["server_model"]
        and bool(re.fullmatch(_REPO_ID, profile["model_id"]))
        and bool(re.fullmatch(r"[a-f0-9]{40}", profile["revision"]))
        and profile["tokenizer_revision"] == profile["revision"]
        and bool(re.fullmatch(r"[0-9]{4,5}", budget))
        and 2048 <= int(budget) <= 24576
    )


def is_historical_remote_profile(profile: dict[str, str]) -> bool:
    if profile.get("variant") == "base":
        return _historical_base(profile)
    if set(profile) != {
        "runtime",
        "model_id",
        "revision",
        "adapter_repo",
        "adapter_sha256",
        "adapter_config_sha256",
        "server_model",
    }:
        return False
    identity = (profile["model_id"], profile["revision"], profile["adapter_repo"])
    original = (
        "Qwen/Qwen3.5-4B",
        "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a",
        "efekurucay/HARNS-Qwen3.5-4B-LoRA",
    )
    return (
        profile["runtime"] in REMOTE_RUNTIMES
        and (identity == original or profile["runtime"] == REMOTE_RUNTIMES[0])
        and bool(re.fullmatch(_REPO_ID, identity[0]))
        and bool(re.fullmatch(r"[a-f0-9]{40}", identity[1]))
        and bool(re.fullmatch(_REPO_ID, identity[2]))
        and all(
            re.fullmatch(r"[a-f0-9]{64}", profile[key])
            for key in ("adapter_sha256", "adapter_config_sha256")
        )
        and bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,127}", profile["server_model"]))
        and profile["server_model"] != identity[0]
    )
