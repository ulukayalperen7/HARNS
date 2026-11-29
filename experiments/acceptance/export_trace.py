"""Export a retained routing receipt and its verified trace artifacts without inference."""

import argparse
from base64 import b64encode
from datetime import datetime
from pathlib import Path
from uuid import UUID

from harns.application.snapshots import ArtifactRef, canonical_json
from harns.application.verification import artifact_ref, read_json
from harns.storage.artifacts import LocalArtifacts
from harns.storage.sqlite_research import SQLiteResearchStore


def clock(interval):
    try:
        start = datetime.fromisoformat(interval["started_at"])
        finish = datetime.fromisoformat(interval["finished_at"])
        return start.utcoffset() is not None and finish.utcoffset() is not None and start <= finish
    except (KeyError, TypeError, ValueError):
        return False


def export(workspace: Path, run_id: UUID) -> dict:
    receipt = SQLiteResearchStore(workspace / "harns.sqlite").get_run(run_id)
    store = LocalArtifacts(workspace / "artifacts", create=False)
    trace = read_json(store.read(receipt.report))
    if not isinstance(trace, dict) or trace.get("workflow") not in {
        "model_directed_event_study_v2",
        "model_directed_strategy_comparison_v1",
    }:
        raise ValueError("Use a retained model-routing receipt")
    artifacts = {}

    def retain(ref):
        # A zero-byte worker response is forensic evidence of an invalid proposal.
        checked = artifact_ref(ref) if ref.get("size") != 0 else ArtifactRef(**ref)
        payload = store.read(checked)
        try:
            artifacts[checked.digest] = {"encoding": "utf-8", "content": payload.decode()}
        except UnicodeDecodeError:
            artifacts[checked.digest] = {
                "encoding": "base64",
                "content": b64encode(payload).decode("ascii"),
            }
        return payload

    steps = trace.get("steps", [trace])
    generations = []
    complete = clock(trace) and "inference_seed" in trace
    for step in steps:
        for key in ("proposal", "tool_result", "mcp_response"):
            if key in step:
                retain(step[key])
        if "prompt" in step:
            prompt = read_json(retain(step["prompt"]))
            generations.append(
                {
                    "phase": "routing",
                    "prompt": step["prompt"],
                    "settings": prompt["settings"],
                    "seed": trace.get("inference_seed"),
                    "interval": step.get("proposal_generation"),
                }
            )
            complete &= "proposal" in step and clock(step.get("proposal_generation"))
        if "tool" in step and not trace.get("strategy_steps"):
            complete &= (
                "dispatched_arguments" in step
                and "mcp_response" in step
                and clock(step.get("tool_execution"))
            )
            if step.get("evidence"):
                retain(step["evidence"])
                complete &= clock(step.get("evidence_commit"))
        if "interpretation" in step:
            record = step["interpretation"]
            prompt = read_json(retain(record["request"]))
            generations.append(
                {
                    "phase": "interpretation",
                    "prompt": record["request"],
                    "settings": prompt["settings"],
                    "seed": trace.get("inference_seed"),
                    "interval": step.get("interpretation_execution"),
                }
            )
            result = read_json(retain(record["result"])) if record.get("result") else {}
            if result.get("response"):
                retain(result["response"])
            complete &= bool(result.get("response")) and clock(step.get("interpretation_execution"))
    for step in trace.get("strategy_steps", []):
        for key in ("result", "mcp_response"):
            if key in step:
                retain(step[key])
        complete &= {"arguments", "mcp_response"} <= step.keys() and clock(
            step.get("tool_execution")
        )
    return {
        "schema": "harns.routing-trace/1",
        "receipt": receipt.to_dict(),
        "trace": trace,
        "artifacts": artifacts,
        "generations": generations,
        "complete": complete and bool(generations),
    }


def write_new(output: Path, document: dict) -> None:
    payload = canonical_json(document) + b"\n"
    with output.open("xb") as handle:
        handle.write(payload)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    parser.add_argument("run_id", type=UUID)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    write_new(args.output, export(args.workspace, args.run_id))
