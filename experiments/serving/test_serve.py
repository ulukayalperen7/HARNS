import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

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


def test_modal_runner_imports_from_a_shallow_container_root():
    script = Path(__file__).with_name("modal_base_baseline.py").read_bytes()
    image = Mock()
    image.pip_install.return_value = image
    app = Mock()

    def decorator(**options):
        return lambda function: function

    app.function = decorator
    app.local_entrypoint = decorator
    modal = SimpleNamespace(App=Mock(return_value=app), Image=Mock())
    modal.Image.debian_slim.return_value = image
    container_file = str(Path(Path.cwd().anchor) / "root/modal_base_baseline.py")
    with patch.dict(sys.modules, modal=modal):
        exec(compile(script, container_file, "exec"), {"__file__": container_file})
    source, dest = image.add_local_file.call_args.args
    assert Path(source).name == "serve.py"
    assert dest == "/root/serve.py"
