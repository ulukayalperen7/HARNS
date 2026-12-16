"""Run one pinned, real client against a fresh synthetic HARNS workspace."""

import argparse
import atexit
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
VERSIONS = {
    "claude": "2.1.329 (Claude Code)",
    "codex": "codex-cli 0.171.0",
    "opencode": "opencode v2.3.2",
    "pi": "1.6.0",
}


def write(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2))


def invocation(client: str, directory: Path, command: list[str], prompt: str):
    env = {**os.environ, "PWD": str(directory.resolve())}
    spec = {"command": command[0], "args": command[1:]}
    if client == "claude":
        write(directory / "mcp.json", {"mcpServers": {"harns": spec}})
        args = [
            "claude",
            "-p",
            "--model",
            "claude-haiku-5-5",
            "--tools",
            "",
            "--allowedTools",
            "mcp__harns__*",
            "--strict-mcp-config",
            "--mcp-config",
            str(directory / "mcp.json"),
            "--no-session-persistence",
            "--disable-slash-commands",
            "--permission-mode",
            "dontAsk",
            "--setting-sources",
            "",
            "--output-format",
            "json",
            "--",
            prompt,
        ]
    elif client == "codex":
        args = [
            "codex",
            "exec",
            "--ignore-user-config",
            "--skip-git-repo-check",
            "--ephemeral",
            "--sandbox",
            "read-only",
            "--model",
            "gpt-5.6-luna",
            "-c",
            'model_reasoning_effort="low"',
            "-c",
            'approval_policy="never"',
            "-c",
            "mcp_servers.harns.command=" + json.dumps(command[0]),
            "-c",
            "mcp_servers.harns.args=" + json.dumps(command[1:]),
            "-c",
            'mcp_servers.harns.default_tools_approval_mode="approve"',
            "--json",
            prompt,
        ]
    elif client == "opencode":
        config = {
            "mcp": {"servers": {"harns": {"type": "local", "command": command, "codemode": False}}},
            "permissions": [
                {"action": "*", "resource": "*", "effect": "deny"},
                {"action": "harns_*", "resource": "*", "effect": "allow"},
            ],
        }
        write(directory / "opencode.json", config)
        env["XDG_CONFIG_HOME"] = str(directory / "xdg-config")
        args = [
            "opencode",
            "run",
            "--standalone",
            "--archived",
            "--format",
            "json",
            "--model",
            "openai/gpt-5.6-luna",
            prompt,
        ]
    else:
        profile = directory / "pi"
        profile.mkdir(exist_ok=True)
        auth = Path(os.environ.get("PI_CODING_AGENT_DIR", Path.home() / ".pi/agent")) / "auth.json"
        if not (profile / "auth.json").is_symlink() and auth.exists():
            (profile / "auth.json").symlink_to(auth)
            atexit.register((profile / "auth.json").unlink, missing_ok=True)
        write(profile / "mcp.json", {"mcpServers": {"harns": {**spec, "exposure": "direct"}}})
        env["PI_CODING_AGENT_DIR"] = str(profile)
        args = [
            "pi",
            "--model",
            "openai-codex/gpt-5.6-luna",
            "--thinking",
            "low",
            "--no-builtin-tools",
            "--no-extensions",
            "-e",
            "builtin:mcp",
            "--no-skills",
            "--no-context-files",
            "--no-prompt-templates",
            "--no-session",
            "--mode",
            "json",
            "-p",
            prompt,
        ]
    return args, env


def run() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("client", choices=VERSIONS)
    parser.add_argument("directory", type=Path, help="new private acceptance directory")
    parser.add_argument("--server-python", type=Path, default=ROOT / "ui/desktop/.venv/bin/python")
    options = parser.parse_args()
    version = subprocess.check_output([options.client, "--version"], text=True).strip()
    if version != VERSIONS[options.client]:
        raise ValueError(f"Untested {options.client} version: {version}")
    directory = options.directory.resolve()
    if directory.is_relative_to(ROOT):
        parser.error("choose a private output directory outside the repository")
    directory.mkdir(parents=True, exist_ok=False, mode=0o700)
    workspace = directory / "workspace"
    workspace.mkdir()
    from tests.test_desktop_api import weekday_payload

    payload = weekday_payload(workspace)
    invalid = json.loads(json.dumps(payload))
    invalid["attempt_id"] = str(uuid4())
    invalid["request"]["parameters"]["as_of"] = "2099-01-01"
    write(directory / "input.json", {"valid": payload, "invalid": invalid})
    command = [
        sys.executable,
        str(Path(__file__).with_name("relay.py").resolve()),
        str(directory),
        str(options.server_python.absolute()),
        str(ROOT / "ui/desktop/app.py"),
        "--mcp",
        "--mcp-capability",
        "write",
        "--workspace",
        str(workspace),
    ]
    prompts = [
        "Use only HARNS MCP tools. Make these three separate calls serially in the given order. "
        "First get_workspace with {} to inspect the source. Second invoke start_weekday with this "
        "intentionally out-of-range date to exercise the rejection: "
        + json.dumps(invalid)
        + ". Continue after rejection. Third invoke start_weekday with this valid request: "
        + json.dumps(payload)
        + ". Stop after the third call even on transport failure. "
        "Do not retry, change arguments, or use other tools.",
        "The prior start_weekday acknowledgement was lost. Use only HARNS MCP tools. "
        "Retry start_weekday once with the exact saved identity and request "
        + json.dumps(payload)
        + ". On success call inspect_run using the returned lifecycle run UUID, "
        "then end. Never generate a new attempt or use other tools.",
    ]
    for index, prompt in enumerate(prompts):
        args, env = invocation(options.client, directory, command, prompt)
        with (
            (directory / f"client-{index}.out").open("w") as out,
            (directory / f"client-{index}.err").open("w") as err,
        ):
            try:
                proc = subprocess.run(
                    args, env=env, cwd=directory, stdout=out, stderr=err, timeout=145
                )
                print(f"session {index}: exit {proc.returncode}", flush=True)
            except subprocess.TimeoutExpired:
                print(f"session {index}: timed out", flush=True)
        if index == 0 and not (directory / "ack-discarded").exists():
            raise RuntimeError("First session did not reach the committed write")
    records = [json.loads(line) for line in (directory / "wire.jsonl").read_text().splitlines()]
    before = next(i for i, r in enumerate(records) if r.get("discarded"))
    original = records[before]
    before_write = records[:before]
    after_write = records[before + 1 :]
    assert any(
        r.get("name") == "get_workspace"
        and r["ok"]
        and payload["request"]["snapshot_id"] in r["snapshot_ids"]
        for r in before_write
    )
    assert any(
        r.get("arguments") == invalid and r["error"] == "invalid_request" for r in before_write
    )
    listings = [r for r in records if r.get("tools")]
    assert len({r["pid"] for r in listings}) >= 2
    assert {"get_workspace", "start_weekday", "inspect_run"} <= set(listings[0]["tools"])
    assert original["arguments"] == payload and original["run_id"]
    assert any(
        r.get("name") == "start_weekday"
        and r.get("arguments") == payload
        and r["ok"]
        and r["run_id"] == original["run_id"]
        and r["pid"] != original["pid"]
        for r in after_write
    )
    assert any(
        r.get("name") == "inspect_run"
        and r.get("arguments") == {"run_id": original["run_id"]}
        and r["ok"]
        for r in after_write
    )
    with sqlite3.connect(workspace / "harns.sqlite") as db:
        count = db.execute("SELECT COUNT(*) FROM harness_sessions").fetchone()[0]
        financial_count = db.execute("SELECT COUNT(*) FROM completed_runs").fetchone()[0]
    assert count == financial_count == 1
    summary = {
        "client": version,
        "discoveries": len(listings),
        "tool_count": len(listings[0]["tools"]),
        "invalid_error": "invalid_request",
        "dropped_acknowledgements": 1,
        "recovered_run": original["run_id"],
        "lifecycle_run_count": count,
        "financial_run_count": financial_count,
    }
    write(directory / "summary.json", summary)
    print(json.dumps(summary))


if __name__ == "__main__":
    run()
