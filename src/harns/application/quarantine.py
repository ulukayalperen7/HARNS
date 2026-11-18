"""Derive explicit valid-window research inputs from archived missing-OHLC rejections."""

import json
from dataclasses import asdict
from datetime import date, datetime
from uuid import UUID

from harns.application.acquisition import Acquisition, Attempt
from harns.application.snapshots import (
    ArtifactStore,
    SnapshotManifest,
    SnapshotRepository,
    canonical_json,
    publish_acquisition,
)
from harns.data.providers import Capture
from harns.data.quarantine import quarantine_rows
from harns.data.validation import Diagnostic, validate
from harns.domain.calendar import MarketCalendar
from harns.domain.prices import PriceRequest


def quarantine_snapshot(
    parent_id: UUID,
    attempt_id: UUID,
    artifacts: ArtifactStore,
    repository: SnapshotRepository,
    *,
    calendar: MarketCalendar,
) -> SnapshotManifest:
    parent = repository.get_snapshot(parent_id)
    details = json.loads(parent.details_json)
    captured = [
        item for item in details["attempts"] if item.get("capture") == asdict(parent.capture)
    ]
    if (
        parent.prices is not None
        or not captured
        or captured[-1]["outcome"] != "invalid_response:missing_ohlc"
    ):
        raise ValueError("quarantine requires an archived missing-OHLC rejection")
    payload = artifacts.read(parent.capture)
    if details.get("venue") != calendar.venue or details["timezone"] != calendar.timezone:
        raise ValueError("calendar does not match archived source market")
    quote_asset = details.get("quote_asset")
    if not isinstance(quote_asset, str) or not quote_asset:
        raise ValueError("archived expected quote currency is required")
    request = PriceRequest(
        parent.instrument_id,
        date.fromisoformat(details["start"]),
        date.fromisoformat(details["end_exclusive"]),
        details["interval"],
        details["basis"],
    )
    expected = frozenset(calendar.sessions(request.start, request.end))
    capture = Capture(
        details["provider"],
        details["source"],
        details["adapter_version"],
        details["library_version"],
        parent.symbol,
        request,
        datetime.fromisoformat(details["fetched_at"]),
        details["currency"],
        details["timezone"],
        payload,
        tuple(sorted(details["parameters"].items())),
        details["volume_unit"],
        json.dumps(details["provider_metadata"]),
        details["price_unit"],
    )
    result = quarantine_rows(capture)
    if not result.exclusions:
        raise ValueError("no missing-OHLC exclusions found")
    diagnostics = validate(result.bars, request, quote_asset, capture.fetched_at, expected)
    if any(item.severity == "error" for item in diagnostics) or any(
        item.session_date not in expected for item in result.exclusions
    ):
        raise ValueError("invalid remaining prices or excluded session")
    diagnostics += tuple(
        Diagnostic("missing_ohlc_quarantined", "warning", item.session_date)
        for item in result.exclusions
    )
    diagnostics += (
        Diagnostic("exceptional_closures_unverified", "warning"),
        Diagnostic("session_close_time_unverified", "warning"),
    )
    derivation = {
        "policy": "quarantine_missing_ohlc",
        "policy_version": "1",
        "parent_snapshot_id": str(parent_id),
        "source_row_count": result.source_row_count,
        "usable_row_count": len(result.bars),
        "exclusions": [asdict(item) for item in result.exclusions],
    }
    acquisition = Acquisition(
        result.bars,
        capture,
        diagnostics,
        (Attempt(capture.provider, "selected_with_explicit_quarantine", capture, diagnostics),),
        venue=calendar.venue,
        quote_asset=quote_asset,
        calendar_json=canonical_json(
            {"document": calendar.to_dict(), "digest": calendar.digest}
        ).decode(),
        derivation_json=canonical_json(derivation).decode(),
    )
    return publish_acquisition(attempt_id, acquisition, artifacts, repository)
