"""Run operator-scoped study questions from the native chat composer."""

from __future__ import annotations

import asyncio
import os
import re
import stat
from datetime import date
from hashlib import sha256
from pathlib import Path
from typing import Any
from uuid import UUID

from mcp import Client, StdioServerParameters
from route_study import route

from harns.application.local_runtime import COMPACT_STUDY_PROTOCOL
from harns.application.model_routing import question_grants, scope_digest
from harns.application.remote_model_runtime import (
    CANDIDATE_PROFILE_FIELDS,
    REMOTE_ADAPTER_FIELDS,
    RemoteStudyModel,
    remote_model_enabled,
)
from harns.application.snapshots import canonical_json
from harns.application.study_interpretation import StudyInterpretation
from harns.application.verification import read_json, require_fields
from harns.interfaces.chat_study_result import weekday_chat_result
from harns.interfaces.desktop_api import DesktopAPI
from harns.interfaces.study_evidence import build_study_interpretation

_CONFIG_FIELDS = {
    "HARNS_MODEL_BASE_URL",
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


def remote_worker(workspace: Path) -> RemoteStudyModel | None:
    try:
        raw = read_private(workspace / "remote-study.json", 8192)
    except FileNotFoundError:
        consent = os.environ.get("HARNS_REMOTE_STUDY_WORKSPACE")
        if (
            consent
            and Path(consent).is_absolute()
            and Path(consent).resolve() == workspace.resolve()
        ):
            return RemoteStudyModel() if remote_model_enabled() else None
        return None
    candidate = CANDIDATE_PROFILE_FIELDS & raw.keys() if isinstance(raw, dict) else set()
    required = _CONFIG_FIELDS | {"allow_outbound"}
    if isinstance(raw, dict) and raw.get("HARNS_MODEL_VARIANT") == "base":
        required = required - REMOTE_ADAPTER_FIELDS
    config = require_fields(raw, required | candidate)
    if config.pop("allow_outbound") is not True:
        raise ValueError("Outbound inference requires workspace consent.")
    if any(type(value) is not str for value in config.values()):
        raise ValueError("Expected string settings.")
    # Bind the operator's process credential to the operator's endpoint.
    if os.environ.get("HARNS_MODEL_BASE_URL") != config["HARNS_MODEL_BASE_URL"]:
        raise ValueError("Remote endpoint differs from the authorized process endpoint.")
    return RemoteStudyModel(
        config | {"HARNS_MODEL_API_KEY": os.environ.get("HARNS_MODEL_API_KEY", "")}
    )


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
    if verified and trace.get("final_answer"):
        rows.append(trace["final_answer"])
    elif verified:
        answers = trace["answer"]
        if not isinstance(answers, list):
            answers = [{"interpretation": answers}]
        for answer in answers:
            rows.append(answer["interpretation"]["summary"])
        rows.append("Verified against the retained evidence. Human review pending.")
    else:
        explanations = {
            "unverified_interpretation": "The verifier rejected the model’s interpretation.",
            "question_currency_mismatch": "The selected FX calculation used a different currency.",
            "required_studies_missing": "The model ended before completing the required studies.",
            "unverified_final_answer": "The verifier rejected the model’s section selection.",
            "routing_context_too_large": "The research request exceeds the routing context limit.",
            "model_refused": "The model declined to run the requested study.",
            "remote_model_request_failed": "The remote model request failed.",
            "mcp_timeout": "The tool request timed out.",
            "malformed_plan": "The model proposed an invalid research plan.",
            "invalid_plan_dependencies": "The research plan contains invalid study dependencies.",
            "cyclic_plan_dependencies": "The research plan contains circular study dependencies.",
            "unmet_study_dependency": (
                "A study was proposed before its required dependency finished."
            ),
            "dependency_failed": "A dependent study was skipped because an upstream study failed.",
            "dependency_withheld": (
                "A dependent study was skipped because upstream evidence was withheld."
            ),
            "duplicate_study_execution": "Duplicate execution of a planned study was prevented.",
            "plan_incomplete": "The research plan did not finish all scheduled studies.",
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

    def _worker(self) -> RemoteStudyModel | StudyInterpretation | None:
        configured = remote_worker(self.api._workspace)
        if configured is not None:
            return configured
        local = self.api._study_interpretation
        if local.profile.get("study_protocol") == COMPACT_STUDY_PROTOCOL:
            return local
        return None

    def get_remote_study_options(self, payload: object) -> dict[str, Any]:
        try:
            require_fields(payload, set())
            worker = self._worker()
            entries = choices(self.api._workspace) if worker else {}
            return {
                "ok": True,
                "data": {
                    "configured": worker is not None,
                    "managed_local": isinstance(worker, StudyInterpretation),
                    "model": worker.profile.get("server_model", "harns-blended")
                    if worker
                    else None,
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
                    "message": "Check the study model and workspace scope configuration.",
                },
            }

    def run_remote_study(self, payload: object) -> dict[str, Any]:
        return self._send(payload, study=True)

    def run_remote_chat(self, payload: object) -> dict[str, Any]:
        return self._send(payload, study=False)

    def _send(self, payload: object, *, study: bool) -> dict[str, Any]:
        try:
            fields = {"conversation_id", "turn_id", "question"}
            values = require_fields(payload, fields | {"scope_id"} if study else fields)
            identity, turn = UUID(values["conversation_id"]), UUID(values["turn_id"])
            question = values["question"]
            if (
                not isinstance(question, str)
                or not question.strip()
                or len(question.encode()) > 2048
            ):
                raise ValueError("Invalid chat question.")
            if study:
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
            worker = self._worker()
            if not worker:
                raise ValueError("Study model unavailable.")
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
                    identity,
                    turn,
                    question,
                    "remote_study",
                    worker.profile.get("server_model", "harns-blended"),
                    None,
                )
                try:
                    if not study:
                        reply = self._conversation_answer(identity, question, worker)
                        store.finish(turn, "completed", answer=reply)
                        return {"ok": True, "data": {"turn_id": str(turn)}}
                    prior = (
                        self._same_scope_prior(identity, scope)
                        if "answer_language" in scope
                        else None
                    )
                    result = asyncio.run(
                        self._route(question, scope, worker, followup=prior)
                        if prior
                        else self._route(question, scope, worker)
                    )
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

    @staticmethod
    def _explain_weekday(
        question: str, card: dict[str, Any], worker: RemoteStudyModel | StudyInterpretation
    ) -> str:
        tr = card["language"] == "tr"
        discovery, holdout = card["periods"]
        counts = [p["rows"][0]["value"].split(" / ") for p in (discovery, holdout)]
        figures = [[r["value"] for r in p["rows"]] for p in (discovery, holdout)]
        first, second = (p["label"].split(" · ", 1)[1] for p in (discovery, holdout))

        def tr_outcome(dates: str, tally: list[str]) -> str:
            matches, completed = tally
            if completed == "0":
                return f"{dates} döneminde tamamlanan seçili hafta yoktu."
            if matches == "0":
                return f"{dates} döneminde seçilen {completed} haftanın hiçbirinde görülmedi."
            return f"{dates} döneminde seçilen {completed} haftanın {matches} tanesinde görüldü."

        pattern = (
            "İlk üç gün üst üste düşen haftalara baktık. Perşembe ve cuma da art arda "
            f"yükseldiyse örüntüyü tamamlanmış saydık. {tr_outcome(first, counts[0])} "
            f"{tr_outcome(second, counts[1])}"
            if tr
            else "We checked weeks that fell on all three days from Monday through Wednesday. "
            "A match required both Thursday and Friday to rise. "
            f"That happened in {counts[0][0]} of {counts[0][1]} completed selected weeks "
            f"({first}) and {counts[1][0]} of {counts[1][1]} ({second})."
        )
        returns = (
            f"İki dönemde seçili haftaların ortalama brüt getirileri sırasıyla "
            f"{figures[0][1]} ve {figures[1][1]} oldu. İşlem maliyeti hesaba katılınca "
            f"bu değerler {figures[0][2]} ve {figures[1][2]} oldu."
            if tr
            else f"Mean gross returns in the two periods were {figures[0][1]} and {figures[1][1]}. "
            f"After assumed costs they were {figures[0][2]} and {figures[1][2]}."
        )
        baseline = (
            f"Haftaları bu koşula göre seçmeden bakıldığında ortalama brüt getiriler "
            f"sırasıyla {figures[0][3]} ve {figures[1][3]} oldu."
            if tr
            else f"Without the three-day selection rule, mean gross returns were "
            f"{figures[0][3]} and {figures[1][3]}."
        )
        # The model selects the level of detail; source-bound statements carry the figures.
        messages = [
            {
                "role": "system",
                "content": (
                    "Choose a focus for explaining a saved financial result to this user. "
                    'Return exactly one JSON focus: "pattern", "costs" or "comparison". '
                    'For example: {"focus":"pattern"}. '
                    "Use comparison for a general explanation of a two-period return comparison."
                ),
            },
            {
                "role": "user",
                "content": canonical_json(
                    {
                        "question": question,
                        "result": card["summary"],
                        "topics": ["pattern", "costs", "comparison"],
                    }
                ).decode(),
            },
        ]
        raw = worker.generate(
            canonical_json(
                {
                    "model": worker.profile,
                    "messages": messages,
                    "settings": {"temperature": 0, "enable_thinking": False, "max_tokens": 48},
                }
            )
        )
        packet = read_json(raw)
        try:
            decision = read_json(packet["text"].encode())
            focus = decision.get("focus") if isinstance(decision, dict) else "comparison"
        except (ValueError, KeyError, TypeError):
            focus = "comparison"
        parts = [pattern]
        if focus != "pattern":
            parts.append(returns)
        if focus not in ("pattern", "costs"):
            parts.append(baseline)
        return "\n\n".join(parts)

    def _conversation_answer(
        self, conversation: UUID, question: str, worker: RemoteStudyModel | StudyInterpretation
    ) -> str:
        turns = self.api._chat_conversations.open(conversation, None)["turns"]
        recent = [
            t for t in turns if t["status"] == "completed" and t["runtime"] == "remote_study"
        ][-3:]
        restate = len(question) < 180 and re.search(
            r"anlamadım|açıklar mısın|basitçe anlat|türkçe (?:konuş|anlat|açıkla)|"
            r"ingilizce (?:konuş|anlat|açıkla)|in (?:turkish|english)|"
            r"explain (?:that|this|the (?:result|answer))|translate (?:this|that|it)",
            question.casefold(),
        )
        if restate:
            language = (
                "en"
                if re.search(r"english|ingilizce", question.casefold())
                else ("tr" if re.search(r"turkish|[çğıöşü]", question.casefold()) else "en")
            )
            for saved in reversed(recent):
                if saved["routing_receipt_id"]:
                    card = weekday_chat_result(
                        saved, self.api._research, self.api._artifacts, language=language
                    )
                    if card:
                        return self._explain_weekday(question, card, worker)
                    break
        messages = [
            {
                "role": "system",
                "content": (
                    f"Today is {date.today().isoformat()}. Saved studies are historical evidence. "
                    "You are HARNS in ordinary conversation. Respond to the latest request in "
                    "the user's language, in plain sentences. Translate or explain the prior "
                    "answer when asked. Speak Turkish when requested. Never output tool calls, "
                    "code or JSON. Only a saved research result supplies financial evidence. "
                    "Keep its figures and periods exact. Do not invent market data, investment "
                    "advice or studies. For new financial measurements ask the user to select "
                    "a study scope. For ordinary questions respond normally. Use under 100 words."
                ),
            }
        ]
        evidence = []
        for prior in recent:
            text = prior["answer"][:1500]
            if prior["routing_receipt_id"]:
                card = weekday_chat_result(prior, self.api._research, self.api._artifacts)
                if card:
                    lines = [card["summary"]]
                    for period in card["periods"]:
                        lines.append(period["label"])
                        lines.extend(r["label"] + ": " + r["value"] for r in period["rows"])
                    lines.extend(card["limits"])
                    text = "\n".join(lines)
                else:
                    text = text.split("Routing receipt:")[0].strip()
                evidence.append(text)
            messages.extend(
                (
                    {"role": "user", "content": prior["prompt"][:1024]},
                    {"role": "assistant", "content": text},
                )
            )
        messages.append({"role": "user", "content": question})
        raw = worker.generate(
            canonical_json(
                {
                    "model": worker.profile,
                    "messages": messages,
                    "settings": {"temperature": 0, "enable_thinking": False, "max_tokens": 320},
                }
            )
        )
        packet = read_json(raw)
        if not isinstance(packet, dict) or packet.get("finish_reason") != "stop":
            raise ValueError("Incomplete chat response.")
        answer = packet["text"].strip()
        if not answer or len(answer.encode()) > 16384 or answer.startswith(("{", "[")):
            raise ValueError("Invalid conversation output.")
        # Conversation can explain existing measurements, but cannot introduce a numerical finding.
        numbers = r"(?<!\w)\d+(?:[.,]\d+)?"
        known = {v.replace(",", ".") for v in re.findall(numbers, " ".join(evidence))}
        mentioned = {v.replace(",", ".") for v in re.findall(numbers, answer)}
        financial = re.search(
            r"borsa|bist|hisse|getiri|fiyat|maliyet|mali|finans|yatırım|kâr|piyasa|"
            r"stock|ticker|price|return|earnings|market|invest|basis point|[%₺$]",
            question + " " + answer,
            re.I,
        )
        if (evidence or financial) and mentioned - known:
            return (
                "Bu yanıttaki sayıları kayıtlı bir çalışmayla doğrulayamadım. "
                "Yeni bir ölçüm için araştırma kapsamı seçebilirsin."
                if re.search(r"[çğıöşü]", question.casefold())
                else "These figures need a source. Select a study scope to measure them."
            )
        return answer

    def _same_scope_prior(self, conversation: UUID, scope: dict[str, Any]) -> dict[str, str] | None:
        for turn in reversed(self.api._chat_conversations.open(conversation, None)["turns"]):
            if turn["status"] != "completed" or turn["runtime"] != "remote_study":
                continue
            identity = turn["routing_receipt_id"]
            if not identity:
                continue
            try:
                receipt = self.api._research.get_run(UUID(identity))
                if receipt.report.size > 131072:
                    continue
                value = read_json(self.api._artifacts.read(receipt.report))
                if (
                    not isinstance(value, dict)
                    or value.get("reason") != "human_review_pending"
                    or value.get("analytical_state") != "INVESTIGATE"
                    or value.get("question") != turn["prompt"]
                    or value["scope"].get("as_of") != scope.get("as_of")
                    or scope_digest(value["scope"]) != scope_digest(scope)
                    or value["scope"]["question_binding"]["grants"]
                    != scope["question_binding"]["grants"]
                    or not value.get("final_answer")
                ):
                    continue
                executed_steps = [
                    step for step in value.get("steps", [value]) if step.get("executed")
                ]
                if not executed_steps or any(
                    not step.get("study_run_id") or not step.get("evidence")
                    for step in executed_steps
                ):
                    continue
                executed_run_ids = tuple(
                    dict.fromkeys(step["study_run_id"] for step in executed_steps)
                )
                cited = tuple(turn.get("cited_run_ids") or ())
                if cited and cited != executed_run_ids:
                    continue
                executed_snapshots = tuple(
                    dict.fromkeys(
                        UUID(snap_id)
                        for step in executed_steps
                        for snap_id in step.get("snapshots", [])
                    )
                )
                if executed_snapshots and receipt.snapshot_ids != executed_snapshots:
                    continue
                question_grants(value["question"], value["scope"])
                # Reproduce the grounded answer before allowing it into follow-up context.
                from route_study import replay_grounded_answer

                return {
                    "receipt_id": identity,
                    "question": value["question"],
                    "answer": replay_grounded_answer(self.api, value),
                }
            except (KeyError, TypeError, ValueError, OSError):
                continue
        return None

    async def _route(
        self,
        question: str,
        scope: dict[str, Any],
        worker: RemoteStudyModel | StudyInterpretation,
        *,
        followup: dict[str, str] | None = None,
    ):
        api = self.api
        model = (
            worker
            if isinstance(worker, StudyInterpretation)
            else build_study_interpretation(
                api._study_evidence, api._artifacts, api._workspace / "harns.sqlite", remote=worker
            )
        )
        params = StdioServerParameters(command=self.command[0], args=list(self.command[1:]))
        async with Client(params) as client:
            return await route(api, client, question, scope, study_model=model, followup=followup)
