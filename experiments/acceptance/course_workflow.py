"""Exercise the real course strategy workflow across independent MCP stdio sessions."""

import argparse
import asyncio
import json
import sys
from contextlib import asynccontextmanager
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from harns.application.context_selection import COURSE_CONTEXT_USES
from harns.application.snapshots import canonical_json

ROOT = Path(__file__).resolve().parents[2]


@asynccontextmanager
async def connect(workspace: Path):
    server = StdioServerParameters(
        command=sys.executable,
        args=[str(ROOT / "ui/desktop/app.py"), "--mcp", "--workspace", str(workspace)],
    )
    async with (
        stdio_client(server) as (read, write),
        ClientSession(read, write) as session,
    ):
        await session.initialize()
        yield session


def verify_reads(output: Path, journal: list[dict], workspace: Path) -> None:
    reads = {}
    for row in journal:
        if not row["is_error"]:
            reads[row["tool"]] = json.loads((output / row["response"]).read_bytes())["data"]
    proof = reads["inspect_course_study"]["receipts"]
    previous = None
    seen = []
    for receipt in proof:
        stage_refs = receipt["stage_receipts"]
        for stage, ref in zip(receipt["stages"], stage_refs, strict=True):
            data = (workspace / "artifacts" / ref["digest"]).read_bytes()
            item = json.loads(data)
            if (
                sha256(data).hexdigest() != ref["digest"]
                or item["parent_digest"] != previous
                or item["stage"] != stage
                or item["study_id"] != reads["inspect_course_study"]["study_id"]
            ):
                raise ValueError("Invalid stage-specific evidence chain")
            previous = ref["digest"]
            seen.append(stage)
        previous = receipt["reference"]["digest"]
    if len(seen) != 15 or seen[-1] != "HUMAN_REVIEW":
        raise ValueError("Expected all 15 automated stages before local human closure")
    preview, run, explanation = [receipt["result"] for receipt in proof]
    bundle = reads["build_evidence_bundle"]["values"]
    if sha256(canonical_json(bundle)).hexdigest() != preview["evidence"]["digest"]:
        raise ValueError("Evidence read differs from the commitment")
    patterns = preview["patterns"]
    measures = reads["calculate_indicators"]["values"]
    levels = reads["find_support_resistance"]["values"]
    events = reads["detect_reversal_events"]["values"]
    weekday = reads["test_weekday_pattern"]["values"]
    for row in levels.values():
        if row is not None and not (
            Decimal(row["lower"]) <= Decimal(row["level"]) <= Decimal(row["upper"])
            and row["favorable_endpoints"]
            <= row["complete_five_session_outcomes"]
            <= row["post_confirmation_touches"]
        ):
            raise ValueError("Inconsistent support or resistance zone")
    if not (
        measures["indicators"]["session_date"]
        == patterns["as_of"]
        == measures["trend"]["session_date"]
        and events["latest_events"]
        and max(row["detected_on"] for row in events["latest_events"]) <= patterns["as_of"]
        and sum(row["completed"] for row in weekday)
        >= sum(row["full_pattern_matches"] for row in weekday)
        and reads["check_data_quality"]["values"]["missing_prior_sessions"] == patterns["missing"]
    ):
        raise ValueError("Technical evidence reads disagree")
    for tool, unit in (
        ("get_index_history", "index-points"),
        ("get_stock_history", "quote-per-share"),
    ):
        history = reads[tool]
        bars = history["rows"]
        present = [bar["ohlcv"] for bar in bars if bar["ohlcv"] is not None]
        if not present or not all(
            Decimal(b[2])
            <= min(Decimal(b[0]), Decimal(b[3]))
            <= max(Decimal(b[0]), Decimal(b[3]))
            <= Decimal(b[1])
            for b in present
        ):
            raise ValueError("Historical price range did not reproduce valid bars")
        if history["price_unit"] != unit or bars[-1]["session"] >= preview["window_start"]:
            raise ValueError("Historical price scope differs")
    financial = reads["calculate_fundamental_change"]["values"]
    issuer = reads["get_fundamental_metrics"]["values"]
    if issuer["net_profit_margin"] != financial["current_margin"] or Decimal(
        financial["current_margin"]
    ) - Decimal(financial["prior_year_margin"]) != Decimal(financial["difference_fraction"]):
        raise ValueError("Quarterly change did not reconcile")
    sector = reads["rank_sector_relative_strength"]["values"]["ranking"]
    if [Decimal(r["five_session_return"]) for r in sector] != sorted(
        (
            Decimal(x)
            for x in [bundle["features"]["return5"], *bundle["features"]["peer_returns5"].values()]
        ),
        reverse=True,
    ):
        raise ValueError("Sector ordering differs from the source returns")
    macro = reads["get_macro_context"]["values"]
    if macro["decision"]["change_bp"] != "-50" or macro["cpi"]["annual_percent"] != "49.38":
        raise ValueError("Reported macro values differ from the pinned releases")
    speech = reads["get_speech_features"]
    news = reads["get_news_events"]
    if (
        speech["start_seconds"] != "88.956"
        or "½ percentage point" not in speech["claim_text"]
        or "For release at 2:00 p.m. EDT" not in news["claim_text"]
    ):
        raise ValueError("News or speech cue differs from the publisher material")
    file = (workspace / "artifacts" / run["comparison"]["digest"]).read_bytes()
    archive = json.loads(file)
    if (
        sha256(file).hexdigest() != run["comparison"]["digest"]
        or archive["preview_sha256"] != preview["evidence"]["digest"]
    ):
        raise ValueError("Retained backtest and selected evidence differ")
    for claim in explanation["claims"]:
        name = claim["strategy"]
        metrics = archive["arms"][name]["metrics"]
        expected_risk = (
            "BREACHED"
            if Decimal(metrics["max_drawdown"]) > Decimal(preview["maximum_drawdown"])
            else "WITHIN_LIMIT"
        )
        if (
            claim["return_fraction"] != metrics["total_return"]
            or claim["maximum_drawdown_fraction"] != metrics["max_drawdown"]
            or claim["risk_decision"] != expected_risk
        ):
            raise ValueError("Explanation failed financial or risk verification")


async def run(workspace: Path, output: Path) -> None:
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    study = str(uuid4())
    args = {"study_id": study}
    journal = []
    sequence = 0

    async def call(session: ClientSession, tool: str, values: dict, *, error: bool = False):
        nonlocal sequence
        result = await session.call_tool(tool, values)
        if result.is_error != error:
            raise ValueError(f"{tool} returned unexpected status: {result.content!r}")
        response = result.structured_content
        if not response:
            response = {"content": [part.model_dump(mode="json") for part in result.content]}
        sequence += 1
        path = f"{sequence:02d}-{tool}.json"
        (output / path).write_bytes(canonical_json(response))
        journal.append({"tool": tool, "input": values, "is_error": error, "response": path})
        return response.get("data")

    async with connect(workspace) as session:
        names = sorted(tool.name for tool in (await session.list_tools()).tools)
        await call(session, "run_backtest", args, error=True)
        await call(session, "explain_course_study", args, error=True)
        await call(session, "preview_course_study", args | {"maximum_drawdown": "0.05"})
        await call(session, "preview_course_study", args | {"maximum_drawdown": "0.95"}, error=True)
        preview = await call(session, "inspect_course_study", args)
        price_args = args | {"start": "2024-09-02", "end": "2024-09-09"}
        symbol = preview["result"]["symbol"]
        target = preview["result"]["prices"][symbol.removesuffix(".IS")]
        await call(session, "get_stock_history", price_args | {"snapshot_id": target})
        await call(
            session,
            "get_index_history",
            price_args | {"snapshot_id": "3fcdb06d-436e-4c3e-8e86-aa8f9136e038"},
        )
        await call(
            session,
            "get_stock_history",
            price_args | {"snapshot_id": target, "end": str(preview["result"]["window_start"])},
            error=True,
        )
        for name in (
            "check_data_quality",
            "calculate_indicators",
            "find_support_resistance",
            "rank_sector_relative_strength",
            "test_weekday_pattern",
            "detect_reversal_events",
            "get_fundamental_metrics",
            "calculate_fundamental_change",
            "get_macro_context",
            "build_evidence_bundle",
        ):
            await call(session, name, args)
        for key, use in COURSE_CONTEXT_USES.items():
            size = (workspace / "artifacts" / key).stat().st_size
            speech = use == "caption_provenance_only"
            await call(
                session,
                "get_speech_features" if speech else "get_news_events",
                {
                    "manifest": {"key": key, "digest": key, "size": size},
                    "ordinal": 18 if speech else 1,
                },
            )
    async with connect(workspace) as session:
        if (await call(session, "inspect_course_study", args)) != preview:
            raise ValueError("Reconnected preview differs")
        evaluation = await call(session, "run_backtest", args)
        if (await call(session, "run_backtest", args)) != evaluation:
            raise ValueError("Retry changed the backtest")
        explained = await call(session, "explain_course_study", args)
        if not explained["requires_local_human"] or "close_course_study" in names:
            raise ValueError("Human review boundary was not enforced")
    async with connect(workspace) as session:
        if (await call(session, "inspect_course_study", args)) != explained:
            raise ValueError("Reconnected explanation differs")
    if any(row["tool"] not in names for row in journal):
        raise ValueError("A requested tool was missing from actual server discovery")
    verify_reads(output, journal, workspace)
    (output / "manifest.json").write_text(
        json.dumps(
            {
                "study_id": study,
                "tools": names,
                "state": explained["state"],
                "receipts": [row["reference"] for row in explained["receipts"]],
                "calls": journal,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"{study} {explained['state']} {len(names)} tools {len(journal)} calls")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    parser.add_argument("output", type=Path)
    options = parser.parse_args()
    asyncio.run(run(options.workspace.resolve(), options.output.resolve()))
