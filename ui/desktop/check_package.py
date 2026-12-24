"""Check a frozen app from a standalone directory with an isolated workspace."""

import argparse
import asyncio
import json
import os
import subprocess
import tempfile
from pathlib import Path

from mcp import Client, StdioServerParameters
from test_mcp import weekday_request


async def verify_mcp(executable: Path, workspace: Path, env: dict[str, str]) -> None:
    source = weekday_request(workspace)
    read_only = StdioServerParameters(
        command=str(executable),
        args=["--mcp", "--workspace", str(workspace)],
        cwd=workspace.parent,
        env=env,
    )
    async with Client(read_only) as client:
        advertised = {tool.name for tool in (await client.list_tools()).tools}
        if "get_workspace" not in advertised or advertised & {
            "start_weekday",
            "capture_prices",
            "review_scenario",
        }:
            raise RuntimeError("Packaged MCP advertised incorrect default capabilities")
        workspace_result = await client.call_tool("get_workspace", {})
        if not workspace_result.structured_content["ok"]:
            raise RuntimeError("Packaged MCP could not open the seeded workspace")
    write = read_only.model_copy(update={"args": [*read_only.args, "--mcp-capability", "write"]})
    async with Client(write) as client:
        measurement = await client.call_tool(
            "measure_market_window",
            {
                "snapshot_id": str(source.snapshot_id),
                "start": "2026-01-05",
                "end": "2026-01-09",
                "descriptive": True,
                "measurement": "performance",
                "parameters": {},
            },
        )
        data = measurement.structured_content["data"]
        if data["measurements"]["price_return"] != "0":
            raise RuntimeError("Packaged deterministic measurement differs")
    review = read_only.model_copy(update={"args": [*read_only.args, "--mcp-capability", "review"]})
    async with Client(review) as client:
        advertised = {tool.name for tool in (await client.list_tools()).tools}
        if advertised & {"record_study_review", "close_study_run"}:
            raise RuntimeError("Packaged MCP advertised native device-owner review mutations")
    async with Client(read_only) as client:
        replay = await client.call_tool("replay_market_window", {"receipt_id": data["receipt_id"]})
        if replay.structured_content["data"] != data:
            raise RuntimeError("Packaged replay changed after reopening the workspace")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    executable = parser.parse_args().executable.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="HARNS package check ") as temporary:
        folder = Path(temporary)
        workspace = folder / "Research Türk # %"
        env = {"PATH": os.defpath}
        for key in ("SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "TEMP", "TMP"):
            if key in os.environ:
                env[key] = os.environ[key]
        stdout = subprocess.check_output(
            [str(executable), "--check", "--workspace", str(workspace)],
            cwd=folder,
            env=env,
            timeout=60,
        )
        result = json.loads(stdout)
        if (
            result["ok"] is not True
            or Path(result["workspace"]).resolve() != workspace.resolve()
            or result["data"]["runtime"]["model_connected"] is not False
            or result["data"]["snapshots"]
        ):
            raise RuntimeError("Packaged startup check did not report an empty offline workspace")
        asyncio.run(asyncio.wait_for(verify_mcp(executable, workspace, env), timeout=60))
        print(
            "Packaged startup, stdio authority, deterministic measurement "
            "and reopened replay passed."
        )


if __name__ == "__main__":
    main()
