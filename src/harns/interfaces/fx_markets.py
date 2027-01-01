"""Desktop composition for public ECB discovery and immutable reference-rate research."""

import json
from datetime import UTC, date, datetime, time, timedelta
from threading import RLock
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from harns.application.fx_reference import (
    FxHistory,
    publish_fx_history,
    read_fx_history,
    replay_fx_report,
    save_fx_report,
    use_incremental_history,
    validate_fx_range,
)
from harns.application.snapshots import ArtifactStore
from harns.application.verification import require_fields, require_string, retain_verified
from harns.data.ecb import ECB_TIMEZONE, EcbDataError, EcbReferenceRates, read_ecb_catalog
from harns.domain.reference import identifier
from harns.storage.errors import PublicationConflict
from harns.storage.sqlite_market_registry import SQLiteMarketRegistry
from harns.storage.sqlite_research import SQLiteResearchStore
from harns.storage.sqlite_workspace import SQLiteWorkspaceCatalog

_PRICE_TTL = timedelta(hours=4)
_DIRECTORY_TTL = timedelta(hours=12)


def _date(value: object) -> date:
    raw = require_string(value)
    day = date.fromisoformat(raw)
    if raw != day.isoformat():
        raise EcbDataError("Choose an ISO calendar date.")
    return day


def _uuid(value: object) -> UUID:
    identity = UUID(require_string(value))
    identifier(identity)
    return identity


def _refresh_flag(value: object) -> bool:
    if type(value) is not bool:
        raise EcbDataError("Choose whether to refresh from the ECB.")
    return value


def _fresh(now: datetime, saved: datetime, ttl: timedelta, *, current: bool) -> bool:
    if not timedelta(0) <= now - saved < ttl:
        return False
    if current:
        local = now.astimezone(ZoneInfo(ECB_TIMEZONE))
        check_after_release = datetime.combine(local.date(), time(16, 30), local.tzinfo)
        if local.weekday() < 5 and saved < check_after_release <= now:
            return False
    return True


class FxMarkets:
    def __init__(
        self,
        directory: SQLiteMarketRegistry,
        catalog: SQLiteWorkspaceCatalog,
        repository: SQLiteResearchStore,
        artifacts: ArtifactStore,
    ) -> None:
        self._directory = directory
        self._catalog = catalog
        self._repository = repository
        self._artifacts = artifacts
        self._provider = EcbReferenceRates()
        self._lock = RLock()

    def catalog(self, payload: object) -> dict[str, object]:
        refresh = _refresh_flag(require_fields(payload, {"refresh"})["refresh"])
        now = datetime.now(UTC)
        today = now.astimezone(ZoneInfo(ECB_TIMEZONE)).date()
        warning = None
        with self._lock:
            listings, observed = self._directory.fx_directory()
            if refresh and (
                not observed
                or not _fresh(now, datetime.fromisoformat(observed), _DIRECTORY_TTL, current=True)
            ):
                try:
                    raw = self._provider.discover()
                    discovered = read_ecb_catalog(raw, today)
                    capture = retain_verified(raw, self._artifacts)
                    self._directory.sync_fx_directory(
                        discovered,
                        now=datetime.now(UTC),
                        payload_digest=capture.digest,
                    )
                    listings, observed = self._directory.fx_directory()
                except EcbDataError as error:
                    if not listings:
                        raise
                    warning = str(error)
        return {
            "listings": [
                {
                    "symbol": item.symbol,
                    "currency": item.spec.quote_asset,
                    "name": item.name,
                    "latest": last.isoformat() if last else None,
                }
                for item, last in listings
            ],
            "fetched_at": observed,
            "today": today.isoformat(),
            "warning": warning,
        }

    def prices(self, payload: object) -> dict[str, object]:
        args = require_fields(payload, {"currency", "start", "end", "attempt_id", "refresh"})
        currency = require_string(args["currency"])
        first, last = _date(args["start"]), _date(args["end"])
        attempt = _uuid(args["attempt_id"])
        refresh = _refresh_flag(args["refresh"])
        now = datetime.now(UTC)
        validate_fx_range(first, last, now)
        with self._lock:
            listings, _ = self._directory.fx_directory()
            listing = next(
                (item for item, _ in listings if item.spec.quote_asset == currency), None
            )
            if listing is None:
                raise EcbDataError("Choose a reference-rate pair from the ECB directory.")
            saved = self._catalog.capture_attempt(attempt)
            if saved is not None:
                previously = read_fx_history(saved.snapshot_id, self._artifacts, self._repository)
                if (saved.instrument_id, previously.start, previously.end) != (
                    listing.identity,
                    first,
                    last,
                ):
                    raise PublicationConflict("FX capture attempt conflict")
                return self._price_result(previously, first, last, reused=True)
            previous = self._catalog.fx_snapshot(listing.identity, first, last)
            history = (
                read_fx_history(previous.snapshot_id, self._artifacts, self._repository)
                if previous
                else None
            )
            if not refresh:
                return self._price_result(history, first, last, reused=True)
            if (
                history
                and history.start <= first
                and last <= history.end
                and _fresh(
                    now,
                    history.retrieved_at,
                    _PRICE_TTL,
                    current=last == now.astimezone(ZoneInfo(ECB_TIMEZONE)).date(),
                )
            ):
                return self._price_result(history, first, last, reused=True)
            parent = history if history and use_incremental_history(history, first, last) else None
            query_start = max(first, parent.end - timedelta(days=6)) if parent else first
            try:
                raw = self._provider.fetch(currency, query_start, last)
                result = publish_fx_history(
                    instrument_id=listing.identity,
                    attempt=attempt,
                    currency=currency,
                    start=first,
                    end=last,
                    query_start=query_start,
                    fetched_at=datetime.now(UTC),
                    previous=parent,
                    raw=raw,
                    artifacts=self._artifacts,
                    repository=self._repository,
                )
            except EcbDataError as error:
                if history is None:
                    raise
                return self._price_result(history, first, last, reused=True, warning=str(error))
            return self._price_result(result, first, last, reused=False)

    @staticmethod
    def _price_result(
        history: FxHistory | None,
        start: date,
        end: date,
        *,
        reused: bool,
        warning: str | None = None,
    ) -> dict[str, object]:
        view = history.view(max(history.start, start), min(history.end, end)) if history else None
        if warning is None and history is not None and (start < history.start or end > history.end):
            warning = "Showing only the portion of this range saved in the workspace."
        return {"history": view, "reused": reused, "warning": warning}

    def analyze(self, payload: object) -> dict[str, object]:
        args = require_fields(payload, {"attempt_id", "snapshot_id", "start", "end"})
        return save_fx_report(
            _uuid(args["snapshot_id"]),
            _uuid(args["attempt_id"]),
            _date(args["start"]),
            _date(args["end"]),
            self._artifacts,
            self._repository,
        )

    def replay(self, payload: object) -> dict[str, object]:
        run = _uuid(require_fields(payload, {"run_id"})["run_id"])
        return replay_fx_report(run, self._artifacts, self._repository)

    def reports(self) -> list[dict[str, Any]]:
        reports = []
        for run in self._catalog.fx_runs():
            if run.report.size <= 16384:
                try:
                    saved = json.loads(self._artifacts.read(run.report))
                    reports.append(
                        {key: saved[key] for key in ("symbol", "first_day", "last_day")}
                        | {"run_id": str(run.run_id)}
                    )
                except (OSError, ValueError, KeyError, TypeError):
                    continue
        return reports
