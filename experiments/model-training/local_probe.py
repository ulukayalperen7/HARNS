"""Exercise the Kaggle adapter with one offline request in the installed HARNS MLX runtime."""

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from harns.application.local_model_install import process_environment, stage_inference_assets
from harns.application.local_runtime import (
    _installed,
    interpretation_model_profile,
    model_directory,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dataset-baseline"))
from audit import load_rows  # noqa: E402
from evaluate import ROUTE, messages, parsed  # noqa: E402


def probe(dataset, run, output):
    installed = _installed(model_directory())
    profile = interpretation_model_profile()
    output.mkdir(parents=True, exist_ok=False)
    case = next(row for row in load_rows(dataset / "test.jsonl") if row["mode"] == "study")
    prompt = messages(ROUTE, {k: case[k] for k in ("kind", "symbol", "cutoff", "question")})
    with TemporaryDirectory() as temp:
        root = Path(temp)
        model = root / "model"
        adapter = output / "adapter"
        stage_inference_assets(installed.weights, model)
        env = process_environment(root / "cache")
        offline = [
            "/usr/bin/sandbox-exec",
            "-p",
            "(version 1)(allow default)(deny network*)",
            str(installed.python),
            "-IB",
        ]
        subprocess.run(
            [*offline, Path(__file__).with_name("mlx_adapter.py").resolve(), run, model, adapter],
            env=env,
            cwd=root,
            check=True,
            timeout=120,
        )
        worker = Path(__file__).resolve().parents[1] / "dataset-baseline/worker.py"
        response = subprocess.check_output(
            [*offline, worker, model, profile["runtime_version"], profile["python"], adapter],
            input=json.dumps(prompt) + "\n",
            cwd=root,
            env=env,
            text=True,
            timeout=180,
        )
        reply = json.loads(response)
        result = dict(
            model=profile,
            case=case["id"],
            prompt=prompt,
            reply=reply,
            accepted_call=parsed(reply) == case["call"],
            network="denied",
            adapter={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in adapter.iterdir()},
        )
        (output / "serving.json").write_text(json.dumps(result, indent=2))
        print(reply)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset", type=Path)
    parser.add_argument("run", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    probe(args.dataset.resolve(), args.run.resolve(), args.output.resolve())
