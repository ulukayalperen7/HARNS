"""Compare offline MLX interpretations on five retained desktop evidence contracts."""

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from harns.application.local_model_install import process_environment, stage_inference_assets
from harns.application.local_runtime import (
    COURSE_ADAPTER_FILES,
    _installed,
    _stage_course_adapter,
    interpretation_model_profile,
    model_directory,
)
from harns.application.study_interpretation import _verified_response
from harns.application.verification import artifact_ref
from harns.interfaces.desktop_api import DesktopAPI

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dataset-baseline"))
from retained import extract  # noqa: E402


def compare(workspace: Path, adapter: Path, output: Path) -> None:
    """Use a restored calibration workspace. Keep input, raw output and score private."""
    output.mkdir(parents=True, exist_ok=False)
    installed = _installed(model_directory())
    profile = interpretation_model_profile()
    api = DesktopAPI(workspace)
    cases = list(extract(workspace))
    with TemporaryDirectory() as directory:
        root = Path(directory)
        local_adapter = root / "adapter"
        _stage_course_adapter(adapter, local_adapter)
        model = root / "model"
        stage_inference_assets(installed.weights, model)
        for arm in ("base", "tuned"):
            results = []
            for case in cases:
                scope = case["call"]["arguments"]
                saved = api.get_study_evidence(scope)
                if not saved["ok"] or saved["data"]["binding"]["evidence"] != case["evidence"]:
                    raise ValueError("Study evidence differs from the retained binding")
                bundle = saved["data"]["bundle"]
                request = api._artifacts.read(artifact_ref(case["request"]))
                if json.loads(request)["model"] != profile:
                    raise ValueError("Installed inference profile differs from the saved request")
                command = [
                    "/usr/bin/sandbox-exec",
                    "-p",
                    "(version 1)(allow default)(deny network*)",
                    str(installed.python),
                    "-IB",
                    str(Path(__file__).with_name("worker.py").resolve()),
                    str(model),
                ]
                if arm == "tuned":
                    command.append(str(local_adapter))
                result = subprocess.run(
                    command,
                    input=request,
                    cwd=root,
                    capture_output=True,
                    env=process_environment(root / "cache"),
                    timeout=240,
                    check=True,
                )
                state, reason, _ = _verified_response(result.stdout, bundle)
                record = {
                    "arm": arm,
                    "policy": bundle["policy_id"],
                    "attempt": case["attempt"],
                    "request": case["request"],
                    "evidence": case["evidence"],
                    "adapter": COURSE_ADAPTER_FILES if arm == "tuned" else None,
                    "model": profile,
                    "worker_sha256": hashlib.sha256(
                        Path(__file__).with_name("worker.py").read_bytes()
                    ).hexdigest(),
                    "response": json.loads(result.stdout),
                    "state": state,
                    "reason": reason,
                }
                (output / f"{arm}-{case['attempt']}.json").write_text(json.dumps(record, indent=2))
                results.append(state)
                print(arm, bundle["policy_id"], state, reason, flush=True)
            print(arm, results.count("verified"), "/", len(results), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("workspace", "adapter", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    compare(args.workspace.resolve(), args.adapter.resolve(), args.output.resolve())
