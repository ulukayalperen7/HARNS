"""Retained ECB reference-rate snapshots and deterministic FX reports."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from harns.analytics.arithmetic import financial_arithmetic
from harns.application.research import CompletedRun, ResearchRepository
from harns.application.snapshots import ArtifactStore, SnapshotManifest, canonical_json
from harns.application.verification import retain_verified
from harns.data.ecb import (
    ECB_SOURCE,
    ECB_TIMEZONE,
    FX_DATASET,
    EcbDataError,
    read_ecb_rates,
    series_url,
)

_REPORT = "harns.ecb-reference-analysis/1"
_LIMITATION = (
    "ECB information-only reference rates in quote currency per euro. "
    "Changes compare observed rates. Publication timestamps and historical vintages are unverified."
)
_MAX_PARTS = 5
_MAX_DAYS = 5 * 366


@dataclass(frozen=True)
class FxHistory:
    manifest: SnapshotManifest
    currency: str
    start: date
    end: date
    retrieved_at: datetime
    observations: tuple[tuple[date, Decimal], ...]
    parts: int

    def view(self, start: date, end: date) -> dict[str, object]:
        if not self.start <= start <= end <= self.end:
            raise EcbDataError("Choose dates within the retained reference-rate range.")
        return {
            "snapshot_id": str(self.manifest.snapshot_id),
            "symbol": self.manifest.symbol,
            "currency": self.currency,
            "start": start.isoformat(),
            "end": end.isoformat(),
            "fetched_at": self.retrieved_at.isoformat(),
            "source": ECB_SOURCE,
            "rows": [
                {"day": day.isoformat(), "rate": str(rate)}
                for day, rate in self.observations
                if start <= day <= end
            ],
        }


def validate_fx_range(start: date, end: date, now: datetime) -> None:
    if now.utcoffset() is None:
        raise EcbDataError("FX capture timestamps need a UTC offset.")
    if not 0 <= (end - start).days < _MAX_DAYS:
        raise EcbDataError("Choose an ordered range of at most five years.")
    if end > now.astimezone(ZoneInfo(ECB_TIMEZONE)).date():
        raise EcbDataError("Choose dates through today in the ECB timezone.")


def _merge(
    previous: FxHistory | None,
    part: tuple[tuple[date, Decimal], ...],
    start: date,
    query_start: date,
) -> tuple[tuple[date, Decimal], ...]:
    if previous is None:
        if query_start != start:
            raise EcbDataError("The capture does not cover the start of this range.")
        return part
    if not previous.start <= start <= query_start <= previous.end:
        raise EcbDataError("An incremental capture requires overlap with retained history.")
    if not part and any(day >= query_start for day, _ in previous.observations):
        raise EcbDataError(
            "The ECB returned no data for the overlap. Saved rates are still available."
        )
    return (
        tuple((day, rate) for day, rate in previous.observations if start <= day < query_start)
        + part
    )


def publish_fx_history(
    *,
    instrument_id: UUID,
    attempt: UUID,
    currency: str,
    start: date,
    end: date,
    query_start: date,
    fetched_at: datetime,
    previous: FxHistory | None,
    raw: bytes,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
) -> FxHistory:
    validate_fx_range(start, end, fetched_at)
    part = read_ecb_rates(raw, currency, query_start, end)
    observations = _merge(previous, part, start, query_start)
    if not observations:
        raise EcbDataError("No ECB reference rate is available for these dates.")
    parts = previous.parts + 1 if previous else 1
    if parts > _MAX_PARTS:
        raise EcbDataError("Refresh the full historical interval.")
    detail = {
        "dataset_type": FX_DATASET,
        "schema_version": "1",
        "currency": currency,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "query_start": query_start.isoformat(),
        "fetched_at": fetched_at.astimezone(UTC).isoformat(),
        "parent": str(previous.manifest.snapshot_id) if previous else None,
        "source_url": series_url(currency),
        "time_zone": ECB_TIMEZONE,
        "point_in_time_eligible": False,
    }
    manifest = repository.publish(
        SnapshotManifest(
            uuid4(),
            attempt,
            instrument_id,
            f"EUR/{currency}",
            retain_verified(raw, artifacts),
            retain_verified(canonical_json(observations), artifacts),
            len(observations),
            canonical_json(detail).decode(),
        )
    )
    return FxHistory(manifest, currency, start, end, fetched_at, observations, parts)


def read_fx_history(
    identity: UUID, artifacts: ArtifactStore, repository: ResearchRepository, *, depth: int = 0
) -> FxHistory:
    if depth >= _MAX_PARTS:
        raise EcbDataError("A retained FX capture has too many incremental inputs.")
    manifest = repository.get_snapshot(identity)
    info = json.loads(manifest.details_json)
    if (
        manifest.snapshot_id != identity
        or info.get("dataset_type") != FX_DATASET
        or info.get("schema_version") != "1"
        or manifest.prices is None
        or max(manifest.prices.size, manifest.capture.size) > 1024 * 1024
    ):
        raise EcbDataError("Select a verified ECB reference-rate capture.")
    currency = str(info["currency"])
    if (manifest.symbol, info.get("source_url")) != (f"EUR/{currency}", series_url(currency)):
        raise EcbDataError("The retained FX source identity did not match.")
    start, end, query_start = (
        date.fromisoformat(info[key]) for key in ("start", "end", "query_start")
    )
    fetched_at = datetime.fromisoformat(info["fetched_at"])
    validate_fx_range(start, end, fetched_at)
    parent = info["parent"]
    previous = (
        read_fx_history(UUID(parent), artifacts, repository, depth=depth + 1) if parent else None
    )
    if previous and (
        previous.manifest.instrument_id != manifest.instrument_id
        or previous.currency != currency
        or previous.retrieved_at > fetched_at
    ):
        raise EcbDataError("The incremental FX capture does not match its retained source.")
    part = read_ecb_rates(artifacts.read(manifest.capture), currency, query_start, end)
    observations = _merge(previous, part, start, query_start)
    if (
        len(observations) != manifest.row_count
        or not observations
        or canonical_json(observations) != artifacts.read(manifest.prices)
    ):
        raise EcbDataError("The retained reference rates could not be reproduced.")
    return FxHistory(
        manifest,
        currency,
        start,
        end,
        fetched_at,
        observations,
        previous.parts + 1 if previous else 1,
    )


def use_incremental_history(history: FxHistory, start: date, end: date) -> bool:
    return history.parts < _MAX_PARTS and history.start <= start <= history.end <= end


def _calculate(history: FxHistory, start: date, end: date) -> dict[str, object]:
    if not history.start <= start <= end <= history.end:
        raise EcbDataError("Choose dates inside the saved range.")
    rows = [(day, rate) for day, rate in history.observations if start <= day <= end]
    if len(rows) < 2:
        raise EcbDataError("Choose a range with at least two published reference rates.")
    first, last = rows[0], rows[-1]
    with financial_arithmetic():
        change = (last[1] / first[1] - 1) * 100
    snapshot = history.manifest
    return {
        "schema": _REPORT,
        "snapshot_id": str(snapshot.snapshot_id),
        "symbol": snapshot.symbol,
        "currency": history.currency,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "first_day": first[0].isoformat(),
        "last_day": last[0].isoformat(),
        "first_rate": str(first[1]),
        "last_rate": str(last[1]),
        "minimum": str(min(value for _, value in rows)),
        "maximum": str(max(value for _, value in rows)),
        "change_percent": str(change),
        "observations": len(rows),
        "source": ECB_SOURCE,
        "source_url": series_url(history.currency),
        "capture": asdict(snapshot.capture),
        "limitation": _LIMITATION,
        "point_in_time_eligible": False,
    }


def save_fx_report(
    snapshot_id: UUID,
    attempt: UUID,
    start: date,
    end: date,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
) -> dict[str, object]:
    document = _calculate(read_fx_history(snapshot_id, artifacts, repository), start, end)
    report = retain_verified(canonical_json(document), artifacts)
    run = repository.save_run(CompletedRun(uuid4(), attempt, (snapshot_id,), report))
    return document | {"run_id": str(run.run_id)}


def replay_fx_report(
    run_id: UUID, artifacts: ArtifactStore, repository: ResearchRepository
) -> dict[str, object]:
    run = repository.get_run(run_id)
    if len(run.snapshot_ids) != 1 or run.report.size > 16384:
        raise EcbDataError("This saved report is outside the FX reference-rate format.")
    original = artifacts.read(run.report)
    saved = json.loads(original)
    if saved.get("schema") != _REPORT or str(run.snapshot_ids[0]) != saved.get("snapshot_id"):
        raise EcbDataError("This saved report does not match its FX input.")
    history = read_fx_history(run.snapshot_ids[0], artifacts, repository)
    document = _calculate(
        history, date.fromisoformat(saved["start"]), date.fromisoformat(saved["end"])
    )
    if canonical_json(document) != original:
        raise EcbDataError("The saved FX analysis could not be reproduced.")
    return document | {"run_id": str(run.run_id)}
