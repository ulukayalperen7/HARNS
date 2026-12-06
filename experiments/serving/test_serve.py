import sys
from types import SimpleNamespace
from unittest.mock import patch

import serve


def test_base_only_launch_uses_pinned_bf16_without_lora():
    base = "Qwen/Qwen3.5-9B"
    revision = "c" * 40
    argv = ["serve.py", "--base-only", "--base", base, "--base-revision", revision]
    with (
        patch.object(sys, "argv", argv),
        patch.dict(serve.os.environ, {"VLLM_API_KEY": "fixture-auth-key"}, clear=True),
        patch.object(serve, "version", side_effect=serve.PACKAGES.__getitem__),
        patch.object(serve.subprocess, "run", return_value=SimpleNamespace(returncode=0)) as run,
    ):
        assert serve.main() == 0
    (args,) = run.call_args.args
    assert args[:3] == ["vllm", "serve", base]
    assert args[args.index("--revision") + 1] == revision
    assert args[args.index("--tokenizer-revision") + 1] == revision
    assert args[args.index("--dtype") + 1] == "bfloat16"
    assert "--enable-lora" not in args
