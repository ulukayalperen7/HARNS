"""Single-case, fixed-base ablation of tools, state, evidence and recorded human review."""

import argparse
import asyncio
import hashlib
import json
import shutil
import sqlite3
import subprocess
import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import Any
from uuid import UUID

from harns.application.fx_stock_requests import FxStockRequest, prepare_fx_stock_analysis
from harns.application.local_model_install import process_environment, stage_inference_assets
from harns.application.local_runtime import (
    _installed,
    interpretation_model_profile,
    model_directory,
)
from harns.application.snapshots import canonical_json
from harns.application.study_episode import replay_study_episode
from harns.application.study_interpretation import _verified_response
from harns.application.verification import artifact_ref
from harns.interfaces.desktop_api import DesktopAPI
from harns.storage.sqlite_study_interpretations import SQLiteStudyInterpretations
from harns.storage.sqlite_study_reviews import SQLiteStudyReviews


async def inspect_over_stdio(workspace: Path, run_id: UUID) -> dict[str, Any]:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    entry = Path(__file__).resolve().parents[2] / "ui/desktop/app.py"
    server = StdioServerParameters(
        command=sys.executable, args=[str(entry), "--mcp", "--workspace", str(workspace)]
    )
    async with (
        stdio_client(server) as (reader, writer),
        ClientSession(reader, writer) as session,
    ):
        await session.initialize()
        result = await session.call_tool("inspect_run", {"run_id": str(run_id)})
        data = result.structured_content
        if result.is_error or not data or not data["ok"]:
            raise ValueError("MCP could not reproduce the retained FX study")
        return data["data"]


def raw_observations(api: DesktopAPI, scope: dict[str, Any]) -> str:
    """Serialize the input levels, including missing sessions and the initial lag."""
    request = FxStockRequest.from_dict(scope)
    inputs = prepare_fx_stock_analysis(
        request, api._artifacts, api._research, calendar=api._calendar
    ).prepared
    if inputs.blocked:
        raise ValueError("Raw control requires admitted descriptive inputs")
    closes = {bar.session_date: bar.close for bar in inputs.prices.bars}
    rates = {
        date.fromisoformat(row["observation_date"]): quote["buying_per_unit"]
        for row in inputs.macro["observations"]
        for quote in row["quotes"]
        if quote["currency"] == request.config.currency
    }
    grid = inputs.prices.sessions
    start = next(i for i, day in enumerate(grid) if day >= request.config.start)
    lines = ["session,stock_close_TRY,FX_buying_TRY_per_currency_unit"]
    for day in grid[max(0, start - 1) :]:
        lines.append(f"{day},{closes.get(day, '')},{rates.get(day, '')}")
    return "\n".join(lines)


def score(
    response: dict[str, Any], bundle: dict[str, Any], expected: dict[str, Any]
) -> dict[str, Any]:
    state, reason, _ = _verified_response(canonical_json(response), bundle)
    try:
        parsed = json.loads(response["text"])
    except (ValueError, TypeError):
        parsed = None
    answer = parsed if isinstance(parsed, dict) else {}
    measured = answer.get("measurements")
    measured = measured if isinstance(measured, dict) else {}
    facts = expected["measurements"]
    correlation = Decimal(facts["pearson_correlation"])
    direction = "negative" if correlation < 0 else "positive" if correlation > 0 else "zero"
    return {
        "state": state,
        "reason": reason,
        "exact_measurements": sum(
            k in measured and canonical_json(measured[k]) == canonical_json(v)
            for k, v in facts.items()
        ),
        "required_measurements": len(facts),
        "extra_measurement_keys": sorted(measured.keys() - facts.keys()),
        "caveats_exact": canonical_json(answer.get("caveats"))
        == canonical_json(expected["caveats"]),
        "direction_exact": answer.get("direction") == direction,
    }


def run(workspace: Path, run_id: UUID, as_of: datetime, output: Path) -> None:
    output.mkdir(parents=True, exist_ok=False)
    with TemporaryDirectory(prefix="harns-harness-") as tmp:
        root = Path(tmp)
        copy = root / "study"
        copy.mkdir()
        db_path = copy / "harns.sqlite"
        source_uri = (workspace / db_path.name).resolve().as_uri() + "?mode=ro"
        with sqlite3.connect(source_uri, uri=True) as src, sqlite3.connect(db_path) as dest:
            src.backup(dest)
        shutil.copytree(workspace / "artifacts", copy / "artifacts")
        api = DesktopAPI(copy)

        def episode() -> dict[str, Any]:
            return replay_study_episode(
                run_id,
                as_of,
                api._artifacts,
                api._lifecycle,
                api._study_evidence,
                SQLiteStudyInterpretations(db_path),
                SQLiteStudyReviews(db_path),
                lambda identity: api._verified_view(identity)[0],
            )

        # The offline scorer can see the closing record. The A–D model inputs are assembled below.
        historical = episode()
        if historical["state"] != "verified":
            raise ValueError("A verified closed episode is required at this cutoff")
        original = historical["interpretation"]
        retained = json.loads(api._artifacts.read(artifact_ref(original["request"])))
        if retained["model"] != interpretation_model_profile():
            raise ValueError("Installed base model differs from the closing request")
        if len(retained["messages"]) != 2:
            raise ValueError("Expected a single evidence message")
        work = historical["study"]
        scope = work["request"]
        params = scope["parameters"]
        case = {"symbol": historical["sources"][0]["symbol"], "parameters": params}
        if work["run"]["policy"]["name"] != "fx_stock_analysis":
            raise ValueError("This pilot requires the FX stock study")
        receipt = work["source_run"]
        expected = json.loads(retained["messages"][1]["content"])
        bundle = historical["evidence"]["bundle"]
        installed = _installed(model_directory())
        model = root / "model"
        stage_inference_assets(installed.weights, model)
        worker = Path(__file__).with_name("worker.py").resolve()
        command = [
            "/usr/bin/sandbox-exec",
            "-p",
            "(version 1)(allow default)(deny network*)",
            str(installed.python),
            "-IB",
            str(worker),
            str(model),
        ]
        summary = {}
        fresh_d = None
        for arm in "ABCDE":
            calls = []
            start = perf_counter()
            lifecycle = None
            review = None
            request = dict(retained)
            if arm in "BC":
                inspected = asyncio.run(inspect_over_stdio(copy, run_id))
                calls.append("mcp.inspect_run")
                m = inspected["view"]["result"]["measurements"]
                tool_data = {
                    key: m[key]
                    for key in ("pair_count", "correlation", "quadrant_counts", "limitations")
                }
                content = {**case, "tool_result": tool_data}
                if arm == "C":
                    transitions = []
                    for event in inspected["events"]:
                        transitions.append(event["command"]["target"])
                        if transitions[-1] == "HUMAN_REVIEW_PENDING":
                            break
                    if not transitions or transitions[-1] != "HUMAN_REVIEW_PENDING":
                        raise ValueError("Expected pre-review study state")
                    lifecycle = {
                        "run_id": str(run_id),
                        "transitions": transitions,
                        "financial_run": receipt["run_id"],
                    }
                    content["lifecycle"] = lifecycle
            elif arm == "A":
                content = {
                    **case,
                    "task": (
                        "Use adjacent scheduled sessions to calculate paired simple returns. "
                        "Skip a pair when any level is missing. Derive the counts and Pearson "
                        "correlation using the supplied raw levels. No tools are available."
                    ),
                    "measurement_fields": sorted(expected["measurements"]),
                    "raw_levels_csv": raw_observations(api, scope),
                }
            if arm in "ABC":
                request["messages"] = [
                    retained["messages"][0],
                    {"role": "user", "content": canonical_json(content).decode()},
                ]
            if arm == "D":
                saved = api.get_study_evidence({"run_id": str(run_id)})
                if not saved["ok"] or saved["data"]["bundle"] != bundle:
                    raise ValueError("Study evidence differs from the retained request")
                calls.append("get_study_evidence")
            if arm == "E":
                replay = episode()
                calls.append("replay_study_episode")
                if (
                    replay["state"] != "verified"
                    or replay["interpretation"]["request"] != original["request"]
                ):
                    raise ValueError("Closing review is not bound to this interpretation")
                response = json.loads(
                    api._artifacts.read(artifact_ref(replay["interpretation"]["response"]))
                )
                review = {
                    "review_id": replay["closing_review"]["review_id"],
                    "disposition": replay["closing_review"]["disposition"],
                    "interpretation_result_digest": replay["closing_review"][
                        "interpretation_result_digest"
                    ],
                    "closure": replay["closure"],
                    "attempt_id": original["attempt_id"],
                }
                origin = "recorded_base_inference_and_authenticated_closure"
            else:
                process = subprocess.run(
                    command,
                    input=canonical_json(request),
                    capture_output=True,
                    cwd=root,
                    timeout=600,
                    check=True,
                    env=process_environment(root / "cache"),
                )
                response = json.loads(process.stdout)
                origin = "offline_base_inference"
            if arm == "D":
                fresh_d = response
            scores = score(response, bundle, expected)
            if arm in "DE":
                calls.append("verify_fx_interpretation")
            tamper_control = None
            if arm in "DE" and scores["state"] == "verified":
                altered = json.loads(response["text"])
                altered["measurements"]["pair_count"] += 1
                probe = dict(response, text=canonical_json(altered).decode())
                state, reason, _ = _verified_response(canonical_json(probe), bundle)
                if state != "rejected":
                    raise ValueError("Mutated count passed the evidence gate")
                tamper_control = {"state": state, "reason": reason}
            row = {
                "arm": arm,
                "origin": origin,
                "case": case,
                "model": retained["model"],
                "settings": retained["settings"],
                "worker_sha256": hashlib.sha256(worker.read_bytes()).hexdigest(),
                "messages": request["messages"],
                "response": response,
                "scores": scores,
                "tool_operations": calls,
                "altered_count_probe": tamper_control,
                "state_context": lifecycle,
                "recorded_review": review,
                "matches_fresh_d_response": response == fresh_d if arm == "E" else None,
                "elapsed_seconds": round(perf_counter() - start, 3),
            }
            (output / f"{arm}.json").write_bytes(canonical_json(row))
            summary[arm] = {
                k: row[k]
                for k in (
                    "origin",
                    "scores",
                    "tool_operations",
                    "altered_count_probe",
                    "elapsed_seconds",
                    "recorded_review",
                    "matches_fresh_d_response",
                )
            }
            print(arm, scores, flush=True)
        (output / "summary.json").write_bytes(canonical_json(summary))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    parser.add_argument("run_id", type=UUID)
    parser.add_argument("as_of", type=datetime.fromisoformat)
    parser.add_argument("output", type=Path)
    a = parser.parse_args()
    run(a.workspace, a.run_id, a.as_of, a.output)
