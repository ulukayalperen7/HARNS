"""Explicit exclusions preserve source lineage without inventing missing prices."""

import json
from dataclasses import replace
from datetime import date
from pathlib import Path
from uuid import uuid4

import pytest

from harns.application.acquisition import acquire
from harns.application.quarantine import quarantine_snapshot
from harns.application.snapshots import publish_acquisition
from harns.data.bist_calendar import bist_calendar
from harns.data.providers import Capture
from harns.data.quarantine import quarantine_rows
from harns.domain.prices import PriceRequest
from harns.storage.artifacts import ArtifactError, LocalArtifacts
from harns.storage.prices import decode_prices
from tests.test_acquisition import Simulator, setup
from tests.test_snapshots import MemorySnapshots


def source_capture() -> Capture:
    _, request = setup()
    capture = Simulator().fetch("SYN.IS", replace(request, end=date(2026, 11, 5)), 10)
    first = json.loads(capture.payload)[0]
    return replace(
        capture,
        payload=json.dumps(
            [
                first,
                dict(first, label="2026-11-03T00:00:00+03:00", Close=None),
                dict(first, label="2026-11-04T00:00:00+03:00"),
            ]
        ).encode(),
    )


def test_only_missing_ohlc_rows_are_quarantined_with_source_positions() -> None:
    capture = source_capture()
    result = quarantine_rows(capture)
    assert [bar.session_date for bar in result.bars] == [date(2026, 11, 2), date(2026, 11, 4)]
    assert result.source_row_count == 3
    assert len(result.exclusions) == 1
    assert result.exclusions[0].source_row_index == 1
    assert result.exclusions[0].session_date == date(2026, 11, 3)
    assert result.exclusions[0].missing_fields == ("Close",)
    assert result.bars[0].close == result.bars[1].close == 11
    assert all(bar.timestamp is None and bar.known_at is None for bar in result.bars)
    assert b'"Close": null' in capture.payload


@pytest.mark.parametrize(
    "change", ["duplicate_missing", "unordered_missing", "bad_label", "bad_number"]
)
def test_invalid_source_shapes_cannot_hide_behind_quarantine(change: str) -> None:
    capture = source_capture()
    rows = json.loads(capture.payload)
    if change == "duplicate_missing":
        rows[1]["label"] = rows[0]["label"]
    elif change == "unordered_missing":
        rows[1]["label"] = "2026-11-01T00:00:00+03:00"
    elif change == "bad_label":
        rows[1]["label"] = "untrusted-invalid"
    else:
        rows[0]["Open"] = "not-a-number"
    with pytest.raises(ValueError):
        quarantine_rows(replace(capture, payload=json.dumps(rows).encode()))


def parent_snapshot(tmp_path: Path, *, invalid_price: bool = False):  # type: ignore[no-untyped-def]
    artifacts, repository = LocalArtifacts(tmp_path), MemorySnapshots()
    registry, request = setup()
    request = replace(request, end=date(2026, 11, 5))

    class Missing(Simulator):
        def fetch(self, symbol: str, request: PriceRequest, timeout: float) -> Capture:
            capture = source_capture()
            rows = json.loads(capture.payload)
            if invalid_price:
                rows[2]["Close"] = -1
            return replace(
                capture, request=request, symbol=symbol, payload=json.dumps(rows).encode()
            )

    acquired = acquire(registry, request, (Missing(),), calendar=bist_calendar())
    assert acquired.capture is None
    parent = publish_acquisition(uuid4(), acquired, artifacts, repository)
    return artifacts, repository, parent


def test_derivative_preserves_rejected_parent_and_exact_raw_capture(tmp_path: Path) -> None:
    artifacts, repository, parent = parent_snapshot(tmp_path)
    attempt = uuid4()
    derived = quarantine_snapshot(
        parent.snapshot_id, attempt, artifacts, repository, calendar=bist_calendar()
    )
    assert (
        quarantine_snapshot(
            parent.snapshot_id, attempt, artifacts, repository, calendar=bist_calendar()
        )
        == derived
    )
    assert repository.get_snapshot(parent.snapshot_id) == parent
    assert parent.prices is None
    assert derived.snapshot_id != parent.snapshot_id
    assert derived.capture == parent.capture
    assert derived.row_count == 2 and derived.prices is not None
    assert [bar.session_date for bar in decode_prices(artifacts.read(derived.prices))] == [
        date(2026, 11, 2),
        date(2026, 11, 4),
    ]
    details = json.loads(derived.details_json)
    assert details["derivation"]["parent_snapshot_id"] == str(parent.snapshot_id)
    assert details["derivation"]["source_row_count"] == 3
    assert details["derivation"]["exclusions"][0]["session_date"] == "2026-11-03"
    assert not derived.point_in_time_eligible


def test_negative_remaining_price_blocks_derivation(tmp_path: Path) -> None:
    artifacts, repository, parent = parent_snapshot(tmp_path, invalid_price=True)
    with pytest.raises(ValueError, match="invalid remaining"):
        quarantine_snapshot(
            parent.snapshot_id, uuid4(), artifacts, repository, calendar=bist_calendar()
        )
    assert len(repository.records) == 1


def test_source_integrity_and_expected_currency_are_required(tmp_path: Path) -> None:
    artifacts, repository, parent = parent_snapshot(tmp_path)
    details = json.loads(parent.details_json)
    details["quote_asset"] = "USD"
    repository.records[parent.snapshot_id] = replace(parent, details_json=json.dumps(details))
    with pytest.raises(ValueError, match="invalid remaining"):
        quarantine_snapshot(
            parent.snapshot_id, uuid4(), artifacts, repository, calendar=bist_calendar()
        )
    (tmp_path / parent.capture.key).write_bytes(b"tampered")
    with pytest.raises(ArtifactError):
        quarantine_snapshot(
            parent.snapshot_id, uuid4(), artifacts, repository, calendar=bist_calendar()
        )


def test_accepted_snapshot_cannot_be_relabelled_as_quarantined(tmp_path: Path) -> None:
    artifacts, repository = LocalArtifacts(tmp_path), MemorySnapshots()
    registry, request = setup()
    parent = publish_acquisition(
        uuid4(), acquire(registry, request, (Simulator(),)), artifacts, repository
    )
    with pytest.raises(ValueError, match="missing-OHLC rejection"):
        quarantine_snapshot(
            parent.snapshot_id, uuid4(), artifacts, repository, calendar=bist_calendar()
        )


def test_descriptive_report_exposes_quarantine_and_strict_research_stays_blocked(
    tmp_path: Path,
) -> None:
    from harns.analytics.catchup import CatchUpConfig
    from harns.application.research import replay_run, run_catchup
    from tests.test_research import MemoryResearch

    artifacts, snapshots, parent = parent_snapshot(tmp_path)
    repository = MemoryResearch()
    repository.records.update(snapshots.records)
    derivative = quarantine_snapshot(
        parent.snapshot_id, uuid4(), artifacts, repository, calendar=bist_calendar()
    )
    registry, request = setup()
    peer = publish_acquisition(
        uuid4(), acquire(registry, request, (Simulator(),)), artifacts, repository
    )
    # The source records represent explicitly distinct synthetic instruments.
    peer = repository.publish(replace(peer, snapshot_id=uuid4(), attempt_id=uuid4(), symbol="PEER"))
    config = CatchUpConfig(date(2026, 11, 2), date(2026, 11, 4), lookback=1, horizons=(1,))
    for descriptive in (False, True):
        run = run_catchup(
            uuid4(),
            (derivative.snapshot_id, peer.snapshot_id),
            config,
            artifacts,
            repository,
            calendar=bist_calendar(),
            descriptive=descriptive,
        )
        report = replay_run(run.run_id, artifacts, repository)
        assert "explicit_missing_ohlc_quarantine" in report["warnings"]  # type: ignore[operator]
        quality = report["source_quality"]
        assert isinstance(quality, list)
        assert quality[0]["details"]["derivation"]["parent_snapshot_id"] == str(parent.snapshot_id)
        assert report["analytical_state"] == ("INVESTIGATE" if descriptive else "ANALYSIS_UNSAFE")


def test_other_rejection_reason_cannot_publish_derivative(
    tmp_path: Path,
) -> None:
    artifacts, repository, parent = parent_snapshot(tmp_path)
    details = json.loads(parent.details_json)
    details["attempts"][-1]["outcome"] = "capture_identity_mismatch"
    repository.records[parent.snapshot_id] = replace(parent, details_json=json.dumps(details))
    with pytest.raises(ValueError, match="missing-OHLC rejection"):
        quarantine_snapshot(
            parent.snapshot_id, uuid4(), artifacts, repository, calendar=bist_calendar()
        )
    assert len(repository.records) == 1


def test_expected_currency_cannot_be_inferred_from_source(tmp_path: Path) -> None:
    artifacts, repository, parent = parent_snapshot(tmp_path)
    details = json.loads(parent.details_json)
    del details["quote_asset"]
    repository.records[parent.snapshot_id] = replace(parent, details_json=json.dumps(details))
    with pytest.raises(ValueError, match="expected quote currency"):
        quarantine_snapshot(
            parent.snapshot_id, uuid4(), artifacts, repository, calendar=bist_calendar()
        )
    assert len(repository.records) == 1


def test_missing_row_on_non_session_cannot_be_discarded(tmp_path: Path) -> None:
    from dataclasses import asdict

    artifacts, repository, parent = parent_snapshot(tmp_path)
    rows = json.loads(artifacts.read(parent.capture))
    rows.insert(0, dict(rows[0], label="2026-11-01T00:00:00+03:00", Close=None))
    ref = artifacts.put(json.dumps(rows).encode())
    details = json.loads(parent.details_json)
    details["attempts"][-1]["capture"] = asdict(ref)
    repository.records[parent.snapshot_id] = replace(
        parent, capture=ref, details_json=json.dumps(details)
    )
    with pytest.raises(ValueError, match="excluded session"):
        quarantine_snapshot(
            parent.snapshot_id, uuid4(), artifacts, repository, calendar=bist_calendar()
        )
    assert len(repository.records) == 1


def test_empty_usable_series_cannot_be_published(tmp_path: Path) -> None:
    artifacts, repository, parent = parent_snapshot(tmp_path)
    rows = json.loads(artifacts.read(parent.capture))
    for row in rows:
        row["Close"] = None
    ref = artifacts.put(json.dumps(rows).encode())
    details = json.loads(parent.details_json)
    from dataclasses import asdict

    details["attempts"][-1]["capture"] = asdict(ref)
    parent = replace(parent, capture=ref, details_json=json.dumps(details))
    repository.records[parent.snapshot_id] = parent
    with pytest.raises(ValueError, match="invalid remaining"):
        quarantine_snapshot(
            parent.snapshot_id, uuid4(), artifacts, repository, calendar=bist_calendar()
        )
    assert len(repository.records) == 1
