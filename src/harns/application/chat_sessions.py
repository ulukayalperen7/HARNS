"""One bounded in-memory local conversation generation for the native client."""

import json
from copy import deepcopy
from threading import Lock, Thread
from typing import Any
from uuid import UUID

from harns.application.local_chat import ChatCancellation, LocalChat

_LIMIT = 4 * 1024 * 1024
_FAILURE = "The local model stream did not complete. Check the local runtime and try again."


class ChatSessions:
    def __init__(self, chat: LocalChat) -> None:
        self._chat = chat
        self._lock = Lock()
        self._identity: UUID | None = None
        self._events: list[dict[str, Any]] = []
        self._operations: dict[str, dict[str, Any]] = {}
        self._size = 0
        self._active = False
        self._stop_requested = False
        self._cancellation: ChatCancellation | None = None
        self._worker: Thread | None = None

    def start(self, identity: UUID, payload: object) -> dict[str, object]:
        with self._lock:
            if self._active:
                raise ValueError("A local model stream is already active.")
            submitted = deepcopy(payload)
            self._identity = identity
            self._events = []
            self._operations = {}
            self._size = 0
            self._active = True
            self._stop_requested = False
            cancellation = ChatCancellation()
            self._cancellation = cancellation
            self._worker = Thread(
                target=self._generate,
                args=(submitted, cancellation),
                daemon=True,
                name="harns-chat",
            )
            self._worker.start()
        return {"stream_id": str(identity)}

    def _append(self, event: dict[str, Any]) -> None:
        size = len(json.dumps(event, allow_nan=False).encode())
        if self._size + size > _LIMIT or len(self._events) >= 128:
            raise ValueError("Local stream queue exceeded its size limit.")
        if event.get("type") == "delta" and self._events and self._events[-1]["type"] == "delta":
            self._events[-1]["text"] += event["text"]
        else:
            self._events.append(event)
        self._size += size

    def _generate(self, payload: object, cancellation: ChatCancellation) -> None:
        def emit(event: dict[str, object]) -> None:
            with self._lock:
                if event.get("type") == "operation":
                    operation = deepcopy(event.get("operation"))
                    if (
                        not isinstance(operation, dict)
                        or len(json.dumps(operation, allow_nan=False).encode()) > 131072
                    ):
                        raise ValueError("Invalid bounded study operation receipt.")
                    record = operation.get("operation")
                    identity = record.get("operation_id") if isinstance(record, dict) else None
                    if not isinstance(identity, str) or not 1 <= len(identity) <= 128:
                        raise ValueError("Invalid study operation identity.")
                    if self._operations and identity not in self._operations:
                        raise ValueError("Only one study operation is allowed per message.")
                    self._operations[identity] = operation
                if not self._stop_requested:
                    self._append(deepcopy(event))

        try:
            result = self._chat.chat(payload, emit=emit, cancellation=cancellation)
            terminal: dict[str, Any] = {"type": "done", "result": result}
        except Exception:
            terminal = {"type": "error", "message": _FAILURE}
        with self._lock:
            if self._stop_requested:
                terminal = {"type": "cancelled"}
            try:
                self._append(terminal)
            except ValueError:
                self._events = [{"type": "error", "message": _FAILURE}]
                self._size = 0
            self._active = False

    def _require(self, identity: UUID) -> None:
        if self._identity != identity:
            raise ValueError("The local model stream identity is not current.")

    def read(self, identity: UUID) -> dict[str, Any]:
        with self._lock:
            self._require(identity)
            events, self._events = self._events, []
            self._size = 0
            result: dict[str, Any] = {"events": events, "active": self._active}
            if self._operations:
                result["operations"] = deepcopy(list(self._operations.values()))
            return result

    def cancel(self, identity: UUID) -> dict[str, object]:
        with self._lock:
            self._require(identity)
            self._stop_requested = True
            cancellation = self._cancellation
            if not self._active:
                self._events = [{"type": "cancelled"}]
                self._size = 0
        if cancellation is not None:
            cancellation.cancel()
        return {"stream_id": str(identity)}

    def close(self) -> None:
        with self._lock:
            self._stop_requested = True
            cancellation, worker = self._cancellation, self._worker
        if cancellation is not None:
            cancellation.cancel()
        if worker is not None:
            worker.join(timeout=3)
