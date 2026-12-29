"""Read exact-session screener metrics from retained daily equity snapshots."""

import json
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from harns.analytics.arithmetic import financial_arithmetic
from harns.application.asset_history import read_retained_series
from harns.application.snapshots import ArtifactStore, SnapshotManifest
from harns.application.verification import require_decimal, require_fields, require_string
from harns.domain.calendar import MarketCalendar
from harns.domain.prices import BASIS

_METRICS = ("close", "change_pct", "volume")
type Bounds = dict[str, tuple[Decimal | None, Decimal | None]]


def _read_bound(value: object) -> Decimal | None:
    if value is None:
        return None
    if len(require_string(value)) > 64:
        raise ValueError("screener bound is too long")
    return require_decimal(value)


def read_screener_bounds(value: object) -> Bounds:
    fields = require_fields(value, set(_METRICS))
    bounds = {}
    for metric in _METRICS:
        pair = require_fields(fields[metric], {"min", "max"})
        lower, upper = _read_bound(pair["min"]), _read_bound(pair["max"])
        if metric != "change_pct" and any(
            bound is not None and bound < 0 for bound in (lower, upper)
        ):
            raise ValueError("close and volume bounds must be nonnegative")
        if lower is not None and upper is not None and lower > upper:
            raise ValueError("screener minimum exceeds maximum")
        bounds[metric] = (lower, upper)
    return bounds


def _matches(value: Decimal | None, lower: Decimal | None, upper: Decimal | None) -> bool:
    if value is None:
        return lower is None and upper is None
    return (lower is None or value >= lower) and (upper is None or value <= upper)


@dataclass(frozen=True)
class _Observation:
    status: str
    previous_session: date | None = None
    values: dict[str, Decimal | None] = field(default_factory=dict)
    calendar_origin: str | None = None
    basis: str | None = None


def _measure(
    session: date,
    snapshot: SnapshotManifest,
    artifacts: ArtifactStore,
    calendar: MarketCalendar,
) -> _Observation:
    try:
        series = read_retained_series(snapshot, session, session, artifacts, calendar)
    except (ValueError, TypeError, KeyError, OSError, ArithmeticError):
        return _Observation("source_unavailable")
    if series.currency != "TRY":
        return _Observation("source_unavailable")
    if not series.sessions or series.sessions[-1] != session:
        return _Observation(
            "not_scheduled", calendar_origin=series.calendar_origin, basis=series.basis
        )

    previous_session = None
    if len(series.sessions) > 1:
        previous_session = series.sessions[-2]
    elif session > series.calendar.coverage.start:
        preceding = series.calendar.sessions(series.calendar.coverage.start, session)
        previous_session = preceding[-1] if preceding else None

    bar = series.bars.get(session)
    if bar is None:
        return _Observation(
            "missing_row",
            previous_session,
            calendar_origin=series.calendar_origin,
            basis=series.basis,
        )
    previous = series.bars.get(previous_session) if previous_session is not None else None
    change_pct = None
    if previous is not None and series.basis == BASIS:
        try:
            with financial_arithmetic():
                change_pct = (bar.close - previous.close) * 100 / previous.close
        except ValueError:
            # Keep the observed close and volume if the percentage exceeds the arithmetic range.
            pass
    return _Observation(
        "available",
        previous_session,
        {"close": bar.close, "change_pct": change_pct, "volume": bar.volume},
        series.calendar_origin,
        series.basis,
    )


def inspect_market_screener(
    session: date,
    bounds: Bounds,
    snapshots: dict[str, SnapshotManifest | None],
    artifacts: ArtifactStore,
    *,
    calendar: MarketCalendar,
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for symbol, snapshot in snapshots.items():
        source = None
        observation = _Observation("no_source")
        if snapshot is not None:
            observation = _measure(session, snapshot, artifacts, calendar)
            details = json.loads(snapshot.details_json)
            source = {
                "snapshot_id": str(snapshot.snapshot_id),
                "provider": details.get("provider"),
                "source": details.get("source"),
                "fetched_at": details.get("fetched_at"),
                "calendar_origin": observation.calendar_origin,
                "basis": observation.basis,
            }
        values = dict.fromkeys(_METRICS) | observation.values
        if all(_matches(values[metric], *bounds[metric]) for metric in _METRICS):
            rows.append(
                {
                    "symbol": symbol,
                    "previous_session": (
                        observation.previous_session.isoformat()
                        if observation.previous_session is not None
                        else None
                    ),
                    "status": observation.status,
                    "source": source,
                    **{
                        metric: str(value) if value is not None else None
                        for metric, value in values.items()
                    },
                }
            )
    return rows
