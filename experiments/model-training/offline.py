"""Exercise the trained checkpoint on the HARNS loopback MLX server with egress denied."""

import argparse
import json
import socket
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener

from harns.application.local_model_install import process_environment, stage_inference_assets
from harns.application.local_runtime import (
    _installed,
    interpretation_model_profile,
    model_directory,
)
from harns.application.snapshots import canonical_json

# Share the frozen evaluation prompts, evidence and scorer with the unchanged baseline.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dataset-baseline"))
from corpus import freeze  # noqa: E402
from evaluate import stage_adapter  # noqa: E402
from supplied import evaluate  # noqa: E402

NETWORK = (
    "(version 1)(allow default)(deny network-outbound)"
    '(allow network-outbound (remote ip "localhost:*"))'
)


def check(directory, run, output):
    installed = _installed(model_directory())
    manifest = freeze(directory)
    profile = interpretation_model_profile()
    client = build_opener(ProxyHandler({}))
    with TemporaryDirectory() as temp:
        root = Path(temp)
        stage_inference_assets(installed.weights, root / "model")
        adapter = stage_adapter(run, root, profile, manifest)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        url = f"http://127.0.0.1:{port}/v1"
        command = [
            "/usr/bin/sandbox-exec",
            "-p",
            NETWORK,
            installed.python,
            "-IB",
            "-m",
            "mlx_lm.server",
            "--model",
            root / "model",
            "--adapter-path",
            root / "adapter",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ]
        with (
            (root / "server.log").open("wb") as log,
            subprocess.Popen(
                command,
                cwd=root,
                env=process_environment(root / "cache"),
                stdout=log,
                stderr=subprocess.STDOUT,
            ) as proc,
        ):
            try:
                deadline = time.monotonic() + 60
                while time.monotonic() < deadline:
                    if proc.poll() is not None:
                        raise RuntimeError((root / "server.log").read_text()[-3000:])
                    try:
                        with client.open(url + "/models", timeout=2) as response:
                            models = json.load(response)
                        break
                    except URLError:
                        time.sleep(0.25)
                else:
                    raise RuntimeError("Loopback MLX readiness timed out")

                def generate(raw):
                    request = json.loads(raw)
                    body = {
                        "messages": request["messages"],
                        "model": "default_model",
                        "stream": False,
                        "temperature": 0,
                        "max_tokens": 256,
                        "chat_template_kwargs": {"enable_thinking": False},
                    }
                    http = Request(
                        url + "/chat/completions",
                        data=canonical_json(body),
                        headers={"Content-Type": "application/json"},
                    )
                    with client.open(http, timeout=120) as response:
                        choice = json.load(response)["choices"][0]
                    return canonical_json(
                        {
                            "text": choice["message"]["content"],
                            "finish_reason": choice["finish_reason"],
                        }
                    )

                evaluate(directory, output, generate, adapter)
                (output / "serving.json").write_bytes(
                    canonical_json(
                        dict(
                            command=list(map(str, command)),
                            models=models,
                            adapter=adapter,
                            offline_environment=process_environment(root / "cache"),
                        )
                    )
                )
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
                if output.exists():
                    (output / "server.log").write_bytes((root / "server.log").read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("run", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    check(args.directory, args.run, args.output)
