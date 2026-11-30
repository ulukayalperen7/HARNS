"""Run operator-scoped study questions from the native chat composer."""

from __future__ import annotations

import asyncio
import os
import stat
from hashlib import sha256
from pathlib import Path
from typing import Any
from uuid import UUID

from mcp import Client, StdioServerParameters
from route_study import route

from harns.application.model_routing import question_grants, scope_digest
from harns.application.remote_model_runtime import RemoteStudyModel
from harns.application.snapshots import canonical_json
from harns.application.verification import read_json, require_fields
from harns.config import default_workspace
from harns.interfaces.desktop_api import DesktopAPI
from harns.interfaces.study_evidence import build_study_interpretation

_CONFIG_FIELDS = {
    "HARNS_MODEL_BASE_URL",
    "HARNS_MODEL_API_KEY",
    "HARNS_MODEL_NAME",
    "HARNS_MODEL_ADAPTER_SHA256",
    "HARNS_MODEL_ADAPTER_CONFIG_SHA256",
    "HARNS_MODEL_RUNTIME",
}


def read_private(path: Path, limit: int) -> Any:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    if path.is_symlink():
        raise ValueError("Choose a regular private configuration file.")
    with os.fdopen(os.open(path, flags), "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or (
            os.name == "posix" and (info.st_uid != os.getuid() or info.st_mode & 0o077)
        ):
            raise ValueError("Keep the study configuration owner-readable only.")
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Study configuration exceeds its size limit.")
    return read_json(data)


def remote_worker() -> RemoteStudyModel | None:
    try:
        config = require_fields(
            read_private(default_workspace() / "remote-study.json", 8192), _CONFIG_FIELDS
        )
    except FileNotFoundError:
        return None
    if any(type(value) is not str for value in config.values()):
        raise ValueError("Expected string settings.")
    return RemoteStudyModel(config)


def choices(workspace: Path) -> dict[str, Any]:
    try:
        entries = read_private(workspace / "study-scopes.json", 512 * 1024)
    except FileNotFoundError:
        return {}
    if not isinstance(entries, list) or len(entries) > 64:
        raise ValueError("Expected a list of study scopes.")
    result = {}
    for entry in entries:
        require_fields(entry, {"label", "scope", "grants"})
        label, scope = entry["label"], entry["scope"]
        if not isinstance(label, str) or not 1 <= len(label) <= 160 or not isinstance(scope, dict):
            raise ValueError("Invalid study scope.")
        if scope.get("purpose") not in {"event_study", "macro_context_only", "refusal_only"}:
            raise ValueError("Unsupported study scope.")
        if "question_binding" in scope:
            raise ValueError("Select the permitted scope when sending a question.")
        result[sha256(canonical_json(entry)).hexdigest()] = entry
    return result


def outcome(result: dict[str, Any], label: str) -> tuple[str, bool, tuple[str, ...]]:
    trace = result["trace"]
    reason = trace["reason"]
    verified = reason == "human_review_pending" and trace["answer"] is not None
    steps = trace.get("steps", [trace])
    run_ids = tuple(
        dict.fromkeys(step["study_run_id"] for step in steps if step.get("study_run_id"))
    )
    rows = [f"{label} · {trace['scope']['as_of']}"]
    if trace.get("refusal"):
        rows.append(trace["refusal"])
    if verified:
        answers = trace["answer"]
        if not isinstance(answers, list):
            answers = [{"interpretation": answers}]
        for answer in answers:
            rows.append(answer["interpretation"]["summary"])
        rows.append("Verified against the retained evidence. Human review pending.")
    else:
        explanations = {
            "unverified_interpretation": "The verifier rejected the model’s interpretation.",
            "model_refused": "The model declined to run the requested study.",
            "remote_model_request_failed": "The remote model request failed.",
            "mcp_timeout": "The tool request timed out.",
        }
        rows.append(f"No verified answer. {explanations.get(reason, reason.replace('_', ' '))}")
    if trace["scope"]["descriptive"]:
        rows.append("Descriptive study. Historical source availability is unconfirmed.")
    rows.append(f"Routing receipt: {result['receipt']['run_id']}")
    return "\n\n".join(rows), verified, run_ids


class RemoteStudyChat:
    def __init__(self, api: DesktopAPI, command: tuple[str, ...]):
        self.api = api
        self.command = command

    def get_remote_study_options(self, payload: object) -> dict[str, Any]:
        try:
            require_fields(payload, set())
            worker = remote_worker()
            entries = choices(self.api._workspace) if worker else {}
            return {
                "ok": True,
                "data": {
                    "configured": worker is not None,
                    "model": worker.profile["server_model"] if worker else None,
                    "scopes": [
                        {
                            "id": key,
                            "label": row["label"],
                            "as_of": row["scope"]["as_of"],
                            "descriptive": row["scope"]["descriptive"],
                        }
                        for key, row in entries.items()
                    ],
                },
            }
        except Exception:
            return {
                "ok": False,
                "error": {
                    "code": "study_configuration",
                    "message": "Check the private remote model and workspace scope configuration.",
                },
            }

    def run_remote_study(self, payload: object) -> dict[str, Any]:
        try:
            values = require_fields(payload, {"conversation_id", "turn_id", "question", "scope_id"})
            identity, turn = UUID(values["conversation_id"]), UUID(values["turn_id"])
            question = values["question"]
            entry = choices(self.api._workspace)[values["scope_id"]]
            base = entry["scope"]
            scope = base | {
                "question_binding": {
                    "question": question,
                    "grants": entry["grants"],
                    "scope_sha256": scope_digest(base),
                }
            }
            question_grants(question, scope)
            worker = remote_worker()
            if not worker:
                raise ValueError("Remote study worker unavailable.")
        except Exception:
            return {
                "ok": False,
                "error": {
                    "code": "study_scope",
                    "message": "Check the question, scope and private model settings.",
                },
            }
        store = self.api._chat_conversations
        try:
            with store.generation() as acquired:
                if not acquired:
                    return {
                        "ok": False,
                        "error": {
                            "code": "study_busy",
                            "message": "A response is already running in this workspace.",
                        },
                    }
                store.interrupt_active()
                store.begin(
                    identity, turn, question, "remote_study", worker.profile["server_model"], None
                )
                try:
                    result = asyncio.run(self._route(question, scope, worker))
                    message, verified, ids = outcome(result, entry["label"])
                    receipt_id = result["receipt"]["run_id"]
                    store.finish(
                        turn,
                        "completed",
                        answer=message,
                        cited_run_ids=ids,
                        routing_receipt_id=receipt_id,
                    )
                except Exception:
                    store.finish(turn, "failed")
                    raise
                return {
                    "ok": True,
                    "data": {
                        "turn_id": str(turn),
                        "receipt_id": receipt_id,
                        "verified": verified,
                        "reason": result["trace"]["reason"],
                    },
                }
        except Exception:
            return {
                "ok": False,
                "error": {
                    "code": "study_failed",
                    "message": "Study failed. Reopen this conversation to check its status.",
                },
            }

    async def _route(self, question: str, scope: dict[str, Any], worker: RemoteStudyModel):
        api = self.api
        model = build_study_interpretation(
            api._study_evidence,
            api._artifacts,
            api._workspace / "harns.sqlite",
            remote=worker,
        )
        params = StdioServerParameters(command=self.command[0], args=list(self.command[1:]))
        async with Client(params) as client:
            return await route(api, client, question, scope, study_model=model)
