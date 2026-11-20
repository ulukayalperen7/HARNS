"""Bounded local desktop operations backed by the financial application."""

import json
import re
from datetime import date
from pathlib import Path
from threading import Lock
from typing import Any
from uuid import UUID

from harns.application.price_demo import acquire_selected_price
from harns.application.snapshots import publish_acquisition
from harns.application.verification import require_fields, require_string
from harns.application.weekday_analysis import inspect_weekday_analysis, start_weekday_analysis
from harns.application.weekday_requests import WeekdayRequest
from harns.data.bist_calendar import bist_calendar
from harns.data.providers import ProviderError
from harns.domain.reference import identifier
from harns.interfaces.weekday_report import render_weekday_report
from harns.storage.artifacts import LocalArtifacts
from harns.storage.errors import PublicationConflict
from harns.storage.sqlite_lifecycle import SQLiteLifecycleStore
from harns.storage.sqlite_research import SQLiteResearchStore
from harns.storage.sqlite_workspace import SQLiteWorkspaceCatalog, snapshot_projection


def _bounded_json(value: object) -> None:
    def check(item: object) -> None:
        if type(item) is dict:
            for key, child in item.items():
                if type(key) is not str:
                    raise ValueError("JSON keys required")
                check(child)
        elif type(item) is list:
            for child in item:
                check(child)
        elif item is not None and type(item) not in (str, int, float, bool):
            raise ValueError("JSON values required")

    check(value)
    if len(json.dumps(value, allow_nan=False).encode("utf-8")) > 65536:
        raise ValueError("payload size limit")


def _uuid(value: object) -> UUID:
    result = UUID(require_string(value))
    identifier(result)
    return result


def _date(value: object) -> date:
    text = require_string(value)
    result = date.fromisoformat(text)
    if result.isoformat() != text:
        raise ValueError("ISO date required")
    return result


def _error(error: Exception) -> dict[str, Any]:
    if isinstance(error, PublicationConflict) or (
        isinstance(error, ValueError) and "conflict" in str(error)
    ):
        code, message = (
            "conflict",
            "Bu işlem kimliği farklı bir isteğe ait. Yeni bir işlem başlatın.",
        )
    elif isinstance(error, ProviderError):
        code, message = (
            "provider_error",
            "Fiyat verisi alınamadı. Aynı isteği daha sonra yeniden deneyebilirsiniz.",
        )
    elif isinstance(error, KeyError):
        code, message = "not_found", "İstenen yerel kayıt bulunamadı. Kayıt listesini yenileyin."
    elif isinstance(error, (ValueError, TypeError, RecursionError, OverflowError)):
        code, message = (
            "invalid_request",
            "İstek veya kayıtlı veri geçersiz. Tarihleri ve maliyeti kontrol edin.",
        )
    else:
        code, message = (
            "workspace_error",
            "Yerel işlem tamamlanamadı. Kayıtlar korunur; aynı isteği yeniden deneyin.",
        )
    return {"ok": False, "error": {"code": code, "message": message}}


class DesktopAPI:
    def __init__(self, workspace: Path) -> None:
        self._workspace = workspace.resolve()
        self._workspace.mkdir(parents=True, exist_ok=True)
        self._artifacts = LocalArtifacts(self._workspace / "artifacts")
        database = self._workspace / "harns.sqlite"
        self._research = SQLiteResearchStore(database)
        self._research.migrate()
        self._lifecycle = SQLiteLifecycleStore(database)
        self._catalog = SQLiteWorkspaceCatalog(database)
        self._calendar = bist_calendar()
        self._capture_lock = Lock()

    def get_workspace(self) -> dict[str, Any]:
        try:
            return {
                "ok": True,
                "data": {
                    "snapshots": self._catalog.snapshots(),
                    "runs": self._catalog.runs(),
                    "runtime": {"local": True, "model_connected": False},
                },
            }
        except Exception as error:
            return _error(error)

    def _inspection(self, run_id: UUID) -> dict[str, Any]:
        view = inspect_weekday_analysis(
            run_id, self._artifacts, self._research, self._lifecycle, calendar=self._calendar
        )
        return {"ok": True, "data": {"view": view, "report_html": render_weekday_report(view)}}

    def start_weekday(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            document = require_fields(payload, {"attempt_id", "request"})
            attempt = _uuid(document["attempt_id"])
            request = WeekdayRequest.from_dict(document["request"])
            run = start_weekday_analysis(
                attempt,
                request,
                self._artifacts,
                self._research,
                self._lifecycle,
                calendar=self._calendar,
            )
            return self._inspection(run.run_id)
        except Exception as error:
            return _error(error)

    def inspect_weekday(self, run_id: object) -> dict[str, Any]:
        try:
            _bounded_json(run_id)
            return self._inspection(_uuid(run_id))
        except Exception as error:
            return _error(error)

    def capture_prices(self, payload: object) -> dict[str, Any]:
        try:
            _bounded_json(payload)
            document = require_fields(payload, {"attempt_id", "symbol", "start", "end"})
            attempt = _uuid(document["attempt_id"])
            symbol = require_string(document["symbol"])
            if re.fullmatch(r"[A-Z0-9]{2,12}\.IS", symbol) is None:
                raise ValueError("BIST equity alias required")
            start, end = _date(document["start"]), _date(document["end"])
            self._calendar.sessions(start, end)
            with self._capture_lock:
                saved = self._catalog.capture_attempt(attempt)
                if saved is not None:
                    projection = snapshot_projection(saved)
                    if (saved.symbol, projection["start"], projection["end_exclusive"]) != (
                        symbol,
                        start.isoformat(),
                        end.isoformat(),
                    ):
                        raise PublicationConflict("capture attempt conflict")
                else:
                    _, result = acquire_selected_price(symbol, start, end, calendar=self._calendar)
                    if result.capture is None and not any(a.capture for a in result.attempts):
                        raise ProviderError("no source capture", retryable=True)
                    saved = publish_acquisition(attempt, result, self._artifacts, self._research)
                    projection = snapshot_projection(saved)
            return {"ok": True, "data": {"snapshot": projection}}
        except Exception as error:
            return _error(error)
