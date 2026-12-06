"""Run a frozen local HARNS baseline against ephemeral BF16 vLLM on one H100."""

import json
import os
import secrets
import signal
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from time import monotonic, sleep

import modal

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "Qwen/Qwen3.5-9B"
REVISION = "c202236235762e1c871ad0ccb60c8ee5ba337b9a"
CONTEXT = 8192
TIMEOUT = 900
PORT = 8000
app = modal.App("harns-qwen35-9b-base-baseline")
image = (
    modal.Image.debian_slim(python_version="3.13")
    .pip_install("vllm==0.31.0", "transformers==5.17.0")
    .add_local_file(str(HERE / "serve.py"), "/root/harns_serve.py")
)


@app.function(gpu="H100", image=image, timeout=TIMEOUT, retries=0, memory=16384, cpu=2)
def serve(ready, stop):
    from urllib.error import URLError
    from urllib.request import Request, urlopen

    token = secrets.token_urlsafe(32)
    started = monotonic()
    deadline = monotonic() + TIMEOUT - 15
    with modal.forward(PORT) as tunnel:
        process = subprocess.Popen(
            [
                sys.executable,
                "/root/harns_serve.py",
                "--base-only",
                "--base",
                BASE,
                "--base-revision",
                REVISION,
                "--max-model-len",
                str(CONTEXT),
                "--host",
                "0.0.0.0",
                "--port",
                str(PORT),
            ],
            env={**os.environ, "VLLM_API_KEY": token, "HF_HUB_DISABLE_IMPLICIT_TOKEN": "1"},
            start_new_session=True,
        )
        try:
            req = Request(
                f"http://127.0.0.1:{PORT}/v1/models", headers={"Authorization": f"Bearer {token}"}
            )
            while process.poll() is None and monotonic() < deadline:
                try:
                    with urlopen(req, timeout=2) as response:
                        models = json.load(response)["data"]
                    if [model["id"] for model in models] != [BASE]:
                        raise ValueError("Unexpected served model")
                    ready.put((tunnel.url, token))
                    break
                except (URLError, TimeoutError):
                    sleep(1)
            else:
                raise RuntimeError("Pinned base endpoint did not start")
            peak_mib = 0
            device = None
            while process.poll() is None and monotonic() < deadline:
                gpu = subprocess.run(
                    ["nvidia-smi", "--query-gpu=name,memory.used", "--format=csv,noheader,nounits"],
                    capture_output=True,
                    text=True,
                    timeout=5,
                    check=True,
                )
                device, used = gpu.stdout.strip().rsplit(",", 1)
                peak_mib = max(peak_mib, int(used))
                if stop.get(block=False) == "done":
                    return {
                        "sampled_peak_gpu_mib": peak_mib,
                        "gpu": device,
                        "remote_wall_seconds": round(monotonic() - started, 1),
                    }
                sleep(1)
            if process.poll() is not None:
                raise RuntimeError("Pinned base endpoint exited during the baseline")
        finally:
            try:
                os.killpg(process.pid, signal.SIGTERM)
                process.wait(timeout=8)
            except ProcessLookupError:
                pass
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=2)


@app.local_entrypoint()
def main(plan: str, python: str, approve_gpu: bool = False):
    if not approve_gpu:
        raise SystemExit("GPU authorization is required before setting --approve-gpu")
    batches = json.loads(Path(plan).read_bytes())
    if not isinstance(batches, list) or not 1 <= len(batches) <= 3:
        raise ValueError("One to three locally frozen batches are required")
    commands = []
    for batch in batches:
        if set(batch) != {"workspace", "cases", "bindings", "output", "preflight"}:
            raise ValueError(
                "Each batch needs workspace, cases, bindings, preflight and output paths"
            )
        paths = {key: Path(value).resolve() for key, value in batch.items()}
        if paths["output"].exists() or not (paths["workspace"] / "harns.sqlite").is_file():
            raise ValueError("Use a disposable restored workspace and fresh output path")
        preflight = [json.loads(line) for line in paths["preflight"].read_bytes().splitlines()]
        cases = json.loads(paths["cases"].read_bytes())["cases"]
        header = preflight[0]
        profile = header["profile"]
        if (
            not header["preflight_only"]
            or [row["case"] for row in preflight[1:]] != [row["id"] for row in cases]
            or any(
                sha256(paths[key].read_bytes()).hexdigest() != header[f"{key}_sha256"]
                for key in ("cases", "bindings")
            )
            or (
                profile["variant"],
                profile["model_id"],
                profile["revision"],
                profile["max_model_len"],
            )
            != ("base", BASE, REVISION, str(CONTEXT))
        ):
            raise ValueError("Frozen case IDs, case bytes or profile differ from local preflight")
        commands.append(
            [
                str(Path(python).resolve(strict=True)),
                str(ROOT / "experiments/acceptance/routing.py"),
                str(paths["workspace"]),
                str(paths["cases"]),
                str(paths["output"]),
                "--bindings",
                str(paths["bindings"]),
                "--repeat",
                "1",
                "--desktop",
            ]
        )
    deadline = monotonic() + TIMEOUT - 25
    with modal.Queue.ephemeral() as ready, modal.Queue.ephemeral() as stop:
        call = serve.spawn(ready, stop)
        try:
            url, token = ready.get(timeout=300)
            if not url.startswith("https://") or not url.endswith(".modal.host"):
                raise ValueError("Unexpected Modal TLS tunnel")
            env = {
                key: value
                for key, value in os.environ.items()
                if not key.startswith("HARNS_MODEL_")
            }
            env.update(
                {
                    "HARNS_MODEL_VARIANT": "base",
                    "HARNS_MODEL_NAME": BASE,
                    "HARNS_MODEL_BASE_ID": BASE,
                    "HARNS_MODEL_BASE_REVISION": REVISION,
                    "HARNS_MODEL_MAX_LEN": str(CONTEXT),
                    "HARNS_MODEL_BASE_URL": f"{url}/v1",
                    "HARNS_MODEL_API_KEY": token,
                    "PYTHONPATH": str(ROOT / "src"),
                }
            )
            for command in commands:
                subprocess.run(
                    command, cwd=ROOT, env=env, check=True, timeout=max(1, deadline - monotonic())
                )
        finally:
            stop.put("done")
            try:
                print(call.get(timeout=15))
            except TimeoutError:
                call.cancel(terminate_containers=True)
