"""Submission validation and bounded model history for durable local chat."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from harns.application.chat_context import validate_selection
from harns.application.local_chat import _model, _runtime
from harns.application.verification import require_fields
from harns.domain.reference import identifier

_TURN_TEXT_LIMIT = 16 * 1024
# Reserve space in the provider request for selected evidence and pinned study settings.
_PROMPT_HISTORY_LIMIT = 44 * 1024


def _text(value: object) -> str:
    if not isinstance(value, str) or not value.strip() or len(value.encode()) > _TURN_TEXT_LIMIT:
        raise ValueError("Conversation turns require at most 16 KiB of text.")
    return value


def chat_title(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("A conversation title is required.")
    title = value.strip()
    if not 1 <= len(title) <= 120 or not title.isprintable():
        raise ValueError("Conversation titles require one line of up to 120 characters.")
    return title


def chat_context(value: object) -> dict[str, list[str]]:
    selection = validate_selection(value)
    return {
        "snapshot_ids": list(selection.snapshot_ids) if selection else [],
        "run_ids": list(selection.run_ids) if selection else [],
    }


def chat_model_preference(value: object) -> tuple[str, str | None]:
    document = require_fields(value, {"runtime", "model"})
    model = document["model"]
    return _runtime(document["runtime"]), _model(model) if model is not None else None


@dataclass(frozen=True)
class ChatSubmission:
    prompt: str
    runtime: str
    model: str
    context: dict[str, list[str]] | None
    study: dict[str, Any] | None

    @classmethod
    def parse(cls, value: object) -> "ChatSubmission":
        required = {"prompt", "runtime", "model"}
        if (
            not isinstance(value, dict)
            or not required <= value.keys()
            or value.keys() - required - {"context", "study"}
        ):
            raise ValueError("Invalid saved chat submission fields.")
        study = value.get("study")
        if study is not None and (not isinstance(study, dict) or "origin" in study):
            raise ValueError("Chat study origins are assigned by the workspace.")
        return cls(
            _text(value["prompt"]),
            _runtime(value["runtime"]),
            _model(value["model"]),
            chat_context(value["context"]) if "context" in value else None,
            study,
        )

    def model_request(
        self,
        conversation_id: UUID,
        turn_id: UUID,
        context: dict[str, list[str]],
        history: list[tuple[str, str]],
    ) -> dict[str, object]:
        size = len(self.prompt.encode())
        pairs: list[tuple[str, str]] = []
        for prompt, answer in history:
            size += len(prompt.encode()) + len(answer.encode())
            if size > _PROMPT_HISTORY_LIMIT:
                break
            pairs.append((prompt, answer))
        messages = [
            {"role": role, "content": content}
            for prompt, answer in reversed(pairs)
            for role, content in (("user", prompt), ("assistant", answer))
        ]
        messages.append({"role": "user", "content": self.prompt})
        request: dict[str, object] = {
            "runtime": self.runtime,
            "model": self.model,
            "messages": messages,
            "context": context,
        }
        if self.study is not None:
            request["study"] = {
                **self.study,
                "origin": {"conversation_id": str(conversation_id), "turn_id": str(turn_id)},
            }
        return request


class ChatGeneration:
    """Commit the terminal turn status while its workspace generation lock is held."""

    def __init__(
        self,
        save: Callable[[str, str | None, tuple[str, ...], str | None], None],
        release: Callable[[], None],
    ) -> None:
        self._save = save
        self.release = release
        self._settled = False

    def finish(self, status: str, result: dict[str, object] | None = None) -> None:
        if self._settled:
            return
        answer = None
        references: tuple[str, ...] = ()
        receipt = None
        if result is not None:
            answer = _text(result.get("message"))
            cited = result.get("cited_run_ids", [])
            if not isinstance(cited, list) or len(cited) > 8:
                raise ValueError("Invalid cited run identifiers.")
            identities = [UUID(value) for value in cited if isinstance(value, str)]
            if len(identities) != len(cited):
                raise ValueError("Invalid cited run identifiers.")
            for identity in identities:
                identifier(identity)
            references = tuple(dict.fromkeys(str(value) for value in identities))
            if result.get("research_receipt_id") is not None:
                receipt = str(UUID(_text(result["research_receipt_id"])))
        self._save(status, answer, references, receipt)
        self._settled = True
