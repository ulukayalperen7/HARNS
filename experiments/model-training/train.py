"""Train the private one-epoch pilot using the pinned HARNS MLX installation."""

import argparse
import hashlib
import json
import platform
import shutil
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from harns.application.local_model_install import (
    _MODEL,
    _asset_digest,
    process_environment,
    stage_inference_assets,
)
from harns.application.local_runtime import (
    _installed,
    interpretation_model_profile,
    model_directory,
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(pilot, output):
    installed = _installed(model_directory())
    license_file = installed.weights / "LICENSE"
    if not license_file.exists():
        license_file = model_directory() / "runtime/Qwen-LICENSE"
    license_asset = _MODEL[0]
    license_digest = _asset_digest(license_asset)
    license_digest.update(license_file.read_bytes())
    if license_digest.hexdigest() != license_asset.digest:
        raise ValueError("Pinned upstream license differs")
    output.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(license_file, output / "LICENSE")
    source = Path(__file__).resolve().parents[1] / "dataset-baseline/supervision.py"

    with TemporaryDirectory() as temp:
        root = Path(temp)
        data = root / "data"
        subprocess.run([sys.executable, source, pilot / "dataset", data], check=True)
        for name in ("train.jsonl", "valid.jsonl"):
            if digest(data / name) != digest(pilot / "supervision" / name):
                raise ValueError("Frozen supervision differs")
        frozen = json.loads((pilot / "unchanged-base/config.json").read_bytes())
        if frozen["manifest"] != json.loads((pilot / "dataset/manifest.json").read_bytes()):
            raise ValueError("Base comparison used a different dataset")
        profile = interpretation_model_profile()
        if profile != frozen["model"]:
            raise ValueError("Installed base differs from evaluated base")
        stage_inference_assets(installed.weights, root / "model")
        command = [
            str(installed.python),
            "-IBu",
            str(Path(__file__).with_name("trainer.py").resolve()),
            "--train",
            "--model",
            str(root / "model"),
            "--data",
            str(data),
            "--adapter-path",
            str(output / "adapter"),
            "--mask-prompt",
            "--num-layers",
            "4",
            "--batch-size",
            "2",
            "--iters",
            "100",
            "--learning-rate",
            "0.0001",
            "--max-seq-length",
            "640",
            "--steps-per-report",
            "10",
            "--steps-per-eval",
            "50",
            "--val-batches",
            "-1",
            "--save-every",
            "100",
            "--seed",
            "481",
        ]
        metadata = dict(
            model=profile,
            command=command,
            manifest=digest(pilot / "dataset/manifest.json"),
            inputs={p.name: digest(p) for p in data.iterdir()},
            license_url=license_asset.url,
            license_sha256=digest(license_file),
            os=platform.platform(),
            hardware=subprocess.check_output(
                ["sysctl", "hw.memsize", "machdep.cpu.brand_string"], text=True
            ),
            commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
            launcher_sha256=digest(Path(__file__)),
            trainer_sha256=digest(Path(__file__).with_name("trainer.py")),
            started=datetime.now(UTC).isoformat(),
        )
        record = output / "run.json"
        record.write_text(json.dumps(metadata, indent=2))
        env = process_environment(root / "cache")
        start = time.monotonic()
        with (output / "train.log").open("x") as log:
            result = subprocess.run(
                command, cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT
            )
        metadata.update(
            seconds=time.monotonic() - start,
            finished=datetime.now(UTC).isoformat(),
            exit_code=result.returncode,
        )
        if result.returncode == 0:
            metadata["adapter"] = {
                p.name: digest(p) for p in (output / "adapter").iterdir() if p.is_file()
            }
        record.write_text(json.dumps(metadata, indent=2))
        result.check_returncode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("pilot", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.pilot.resolve(), args.output.resolve())
