"""Run one bounded local-model routing session against the real HARNS stdio server."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Sequence
from dataclasses import asdict
from datetime import date
from pathlib import Path
from time import monotonic
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5
from zoneinfo import ZoneInfo

from jsonschema import FormatChecker, ValidationError, validate  # type: ignore[import-untyped]
from mcp import Client, StdioServerParameters
from mcp.shared.exceptions import MCPError
from mcp.types import Tool

from harns.application.local_model_install import LocalModelError
from harns.application.model_routing import (
    STUDY_TOOLS,
    RoutingRejected,
    admitted_view,
    authorize,
    cutoff_day,
    routing_prompt,
)
from harns.application.research import CompletedRun
from harns.application.snapshots import canonical_json
from harns.application.verification import read_json, require_fields, retain_verified
from harns.interfaces.desktop_api import DesktopAPI


def discovered_tools(tools: Sequence[Tool]) -> dict[str, dict[str, Any]]:
    return {
        item.name: dict(name=item.name, description=item.description, inputSchema=item.input_schema)
        for item in tools
        if item.name in STUDY_TOOLS
    }


def scope_sources(
    api: DesktopAPI,
    scope: dict[str, Any],
    definitions: dict[str, dict[str, Any]],
    attempt: UUID,
    market_timezone: ZoneInfo,
) -> list[dict[str, str]]:
    require_fields(scope, {"as_of", "purpose", "descriptive", "grants"})
    day = date.fromisoformat(scope["as_of"])
    if scope["purpose"] not in {"event_study", "macro_context_only", "strategy", "refusal_only"}:
        raise RoutingRejected("invalid_scope_purpose")
    if type(scope["descriptive"]) is not bool or not isinstance(scope["grants"], list):
        raise RoutingRejected("invalid_scope")
    if not 2 <= len(scope["grants"]) <= 12:
        raise RoutingRejected("expected_two_to_twelve_grants")
    sources = {}
    for grant in scope["grants"]:
        keys = {"name", "request"}
        if "flexible_window" in grant:
            keys.add("flexible_window")
            if type(grant["flexible_window"]) is not bool:
                raise RoutingRejected("invalid_scope")
        require_fields(grant, keys)
        name, request = grant["name"], grant["request"]
        if name not in definitions:
            raise RoutingRejected("unregistered_grant")
        validate(
            {"attempt_id": str(attempt), "request": request},
            definitions[name]["inputSchema"],
            format_checker=FormatChecker(),
        )
        if (
            request["descriptive"] is not scope["descriptive"]
            or cutoff_day(request["parameters"]["as_of"], market_timezone) != day
        ):
            raise RoutingRejected("grant_scope_mismatch")
        ids = request["snapshot_ids"] if "snapshot_ids" in request else [request["snapshot_id"]]
        for identity in ids:
            try:
                snap = api._research.get_snapshot(UUID(identity))
            except (KeyError, ValueError) as error:
                raise RoutingRejected("ineligible_snapshot") from error
            if str(snap.snapshot_id) != identity or snap.prices is None:
                raise RoutingRejected("ineligible_snapshot")
            details = json.loads(snap.details_json)
            first = date.fromisoformat(details["start"])
            last = date.fromisoformat(details["end_exclusive"])
            start = request["parameters"].get("start", scope["as_of"])
            if not first <= date.fromisoformat(start) <= day < last:
                raise RoutingRejected("snapshot_interval_unavailable")
            sources[identity] = dict(
                snapshot_id=identity, symbol=snap.symbol, instrument_id=str(snap.instrument_id)
            )
    return list(sources.values())


async def route(
    api: DesktopAPI, client: Client, question: str, scope: dict[str, Any]
) -> dict[str, Any]:
    """Caller owns the workspace, explicit cutoff, permitted inputs and task purpose."""
    attempt = uuid5(NAMESPACE_URL, "harns:routing:1:" + canonical_json([scope, question]).decode())
    started = monotonic()
    model = api._study_interpretation
    if not model.profile.get("adapter_sha256"):
        raise ValueError("A pinned local study adapter is required")
    store = api._artifacts
    market_timezone = ZoneInfo(api._calendar.timezone)
    trace: dict[str, Any] = dict(
        workflow="model_directed_event_study_v1",
        question=question,
        scope=scope,
        attempt_id=str(attempt),
        market_timezone=market_timezone.key,
        model=model.profile,
        analytical_state="ANALYSIS_UNSAFE",
        executed=False,
        authorized=False,
        answer=None,
    )
    snapshots: tuple[UUID, ...] = ()
    try:
        definitions = discovered_tools((await client.list_tools()).tools)
        sources = scope_sources(api, scope, definitions, attempt, market_timezone)
        names = sorted({grant["name"] for grant in scope["grants"]})
        prompt = routing_prompt(
            question, scope, [definitions[name] for name in names], sources, attempt, model.profile
        )
        trace["prompt"] = asdict(retain_verified(prompt, store))
        raw = model.generate(prompt)
        trace["proposal"] = asdict(retain_verified(raw, store))
        try:
            name, args = authorize(raw, scope, attempt, definitions, market_timezone)
        except RoutingRejected:
            raise
        except (KeyError, TypeError, ValueError) as error:
            raise RoutingRejected("malformed_proposal") from error
        validate(args, definitions[name]["inputSchema"], format_checker=FormatChecker())
        execution_id = uuid5(attempt, canonical_json([name, args["request"]]).decode())
        dispatch_args = args | {"attempt_id": str(execution_id)}
        trace.update(tool=name, arguments=args, execution_id=str(execution_id), authorized=True)
        response = await asyncio.wait_for(client.call_tool(name, dispatch_args), timeout=120)
        result = response.structured_content
        trace["tool_result"] = asdict(retain_verified(canonical_json(result), store))
        if response.is_error or not isinstance(result, dict) or result.get("ok") is not True:
            raise RoutingRejected("tool_rejected")
        trace["executed"] = True
        view = result["data"]["view"]
        if view["run"]["creation_attempt"] != str(execution_id):
            raise RoutingRejected("execution_binding_mismatch")
        trace["study_run_id"] = view["run"]["run_id"]
        view = admitted_view(result["data"], args["request"])
        snapshots = tuple(UUID(v) for v in view["source_run"]["snapshot_ids"])
        run = {"run_id": view["run"]["run_id"]}
        evidence = api.commit_study_evidence(run)
        if not evidence["ok"]:
            raise RoutingRejected("registered_evidence_unavailable")
        bundle = evidence["data"]["bundle"]
        if bundle["as_of"] != args["request"]["parameters"]["as_of"]:
            raise RoutingRejected("evidence_cutoff_mismatch")
        trace["evidence"] = evidence["data"]["binding"]["evidence"]
        record = model.start(UUID(run["run_id"]), uuid4(), question=question)
        trace["interpretation"] = record
        if record["model"] != model.profile or record["state"] != "verified":
            raise RoutingRejected("unverified_interpretation")
        trace.update(
            answer=record["interpretation"],
            analytical_state="INVESTIGATE",
            reason="human_review_pending",
        )
        if scope["purpose"] == "macro_context_only":
            trace["refusal"] = "Investment recommendations and target prices are withheld."
    except TimeoutError:
        trace["reason"] = "mcp_timeout"
    except LocalModelError:
        trace["reason"] = "model_unavailable"
    except MCPError:
        trace["reason"] = "mcp_failed"
    except ValidationError:
        trace["reason"] = "invalid_argument_schema"
    except RoutingRejected as error:
        trace["reason"] = str(error)
    except (ValueError, KeyError, TypeError, OSError, RuntimeError, OverflowError):
        # Other exceptions can contain transport paths or private environment details.
        trace["reason"] = "routing_failed"
    trace["elapsed_ms"] = round(1000 * (monotonic() - started))
    ref = retain_verified(canonical_json(trace), store)
    receipt = api._research.save_run(CompletedRun(uuid4(), uuid4(), snapshots, ref))
    return {"receipt": receipt.to_dict(), "trace": trace}


async def run(args: argparse.Namespace) -> dict[str, Any]:
    workspace = args.workspace.resolve(strict=True)
    if not (workspace / "harns.sqlite").is_file():
        raise ValueError("Use an existing restored private workspace")
    scope = read_json(args.scope.read_bytes())
    if not isinstance(scope, dict):
        raise ValueError("A frozen routing scope object is required")
    api = DesktopAPI(workspace, study_runtime=args.study_runtime, study_adapter=args.study_adapter)
    params = StdioServerParameters(
        command=sys.executable,
        args=[
            str(Path(__file__).with_name("app.py").resolve()),
            "--mcp",
            "--workspace",
            str(workspace),
        ],
    )
    async with Client(params) as client:
        return await route(api, client, args.question, scope)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--scope", type=Path, required=True)
    parser.add_argument("--question", required=True)
    parser.add_argument("--study-adapter", type=Path, required=True)
    parser.add_argument("--study-runtime", type=Path)
    result = asyncio.run(run(parser.parse_args()))
    print(
        json.dumps(
            {
                key: result["trace"].get(key)
                for key in ("analytical_state", "answer", "reason", "refusal")
            }
            | {
                "receipt": result["receipt"],
                "cutoff": result["trace"]["scope"]["as_of"],
                "descriptive": result["trace"]["scope"]["descriptive"],
                "evidence": result["trace"].get("evidence"),
            },
            ensure_ascii=False,
        )
    )
