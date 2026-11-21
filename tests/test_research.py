"""The application controls quality, pinned inputs and provider-free replay."""

import json
from dataclasses import replace
from datetime import date
from pathlib import Path
from uuid import uuid4

import pytest

from harns.analytics.catchup import CatchUpConfig
from harns.application.acquisition import acquire
from harns.application.research import CompletedRun, replay_run, run_catchup
from harns.application.snapshots import publish_acquisition
from harns.data.bist_calendar import bist_calendar
from harns.data.providers import Capture
from harns.domain.prices import PriceRequest
from harns.storage.artifacts import ArtifactError, LocalArtifacts
from tests.test_acquisition import Simulator, setup
from tests.test_snapshots import MemorySnapshots


class MemoryResearch(MemorySnapshots):
    def __init__(self) -> None:
        super().__init__()
        self.runs: dict[object, CompletedRun] = {}

    def find_run_attempt(self, attempt_id: object) -> CompletedRun | None:
        return next((run for run in self.runs.values() if run.attempt_id == attempt_id), None)

    def save_run(self, record: CompletedRun) -> CompletedRun:
        for existing in self.runs.values():
            if existing.attempt_id == record.attempt_id:
                if existing.fingerprint != record.fingerprint:
                    raise ValueError("run conflict")
                return existing
        self.runs[record.run_id] = record
        return record

    def get_run(self, run_id):  # type: ignore[no-untyped-def]
        return self.runs[run_id]


def inputs(tmp_path: Path):  # type: ignore[no-untyped-def]
    artifacts, repository = LocalArtifacts(tmp_path), MemoryResearch()
    ids = []
    for symbol in ("A", "B"):
        registry, request = setup()
        result = acquire(registry, request, (Simulator(),))
        assert result.capture is not None
        capture = replace(result.capture, symbol=symbol)
        manifest = publish_acquisition(
            uuid4(), replace(result, capture=capture), artifacts, repository
        )
        ids.append(manifest.snapshot_id)
    return artifacts, repository, tuple(ids)


def test_strict_mode_stores_blocked_report_without_calculations(tmp_path: Path) -> None:
    artifacts, repository, ids = inputs(tmp_path)
    run = run_catchup(
        uuid4(),
        ids,
        CatchUpConfig(date(2026, 11, 1), date(2026, 11, 3)),
        artifacts,
        repository,
        calendar=bist_calendar(),
    )
    report = replay_run(run.run_id, artifacts, repository)
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    assert report["measurements"] is None
    stages = report["stages"]
    assert isinstance(stages, list)
    assert "ANALYSIS_EXECUTED" not in stages
    assert report["snapshot_ids"] == list(map(str, ids))


def test_partitioned_catchup_pins_split_without_changing_unsplit_contract(tmp_path: Path) -> None:
    artifacts, repository, ids = inputs(tmp_path)
    config = CatchUpConfig(date(2026, 11, 1), date(2026, 11, 5), lookback=1, horizons=(1,))
    run = run_catchup(
        uuid4(),
        ids,
        config,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
        split=date(2026, 11, 3),
    )
    report = replay_run(run.run_id, artifacts, repository)
    assert report["workflow_version"] == "6" and report["calculation_version"] == "4"
    document = json.loads(artifacts.read(run.report))
    assert document["parameters"]["split"] == "2026-11-03"
    assert [p["period"] for p in document["measurements"]["periods"]] == [
        "in_sample",
        "out_of_sample",
    ]
    unsplit = run_catchup(
        uuid4(),
        ids,
        config,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    original = replay_run(unsplit.run_id, artifacts, repository)
    assert original["workflow_version"] == "5"
    assert "split" not in json.loads(artifacts.read(unsplit.report))["parameters"]


def test_strict_partition_remains_blocked_and_invalid_split_cannot_publish(tmp_path: Path) -> None:
    artifacts, repository, ids = inputs(tmp_path)
    config = CatchUpConfig(date(2026, 11, 1), date(2026, 11, 5), lookback=1)
    run = run_catchup(
        uuid4(),
        ids,
        config,
        artifacts,
        repository,
        calendar=bist_calendar(),
        split=date(2026, 11, 3),
    )
    report = replay_run(run.run_id, artifacts, repository)
    assert report["measurements"] is None and report["analytical_state"] == "ANALYSIS_UNSAFE"
    before = set(repository.runs)
    with pytest.raises(ValueError, match="split"):
        run_catchup(
            uuid4(),
            ids,
            config,
            artifacts,
            repository,
            calendar=bist_calendar(),
            split=config.start,
        )
    assert set(repository.runs) == before


def test_descriptive_run_and_replay_are_repeatable(tmp_path: Path) -> None:
    artifacts, repository, ids = inputs(tmp_path)
    attempt = uuid4()
    config = CatchUpConfig(date(2026, 11, 1), date(2026, 11, 3), lookback=1)
    run = run_catchup(
        attempt, ids, config, artifacts, repository, descriptive=True, calendar=bist_calendar()
    )
    assert (
        run_catchup(
            attempt, ids, config, artifacts, repository, descriptive=True, calendar=bist_calendar()
        )
        == run
    )
    report = replay_run(run.run_id, artifacts, repository)
    assert report["analytical_state"] == "INVESTIGATE"
    assert report["mode"] == "descriptive_latest_vintage"
    warnings = report["warnings"]
    assert isinstance(warnings, list)
    assert "price_only_no_fundamental_or_macro_confirmation" in warnings
    assert report["measurements"] is not None
    assert json.loads(artifacts.read(run.report)) == report


def test_replay_needs_no_price_inputs_but_recomputation_does(tmp_path: Path) -> None:
    artifacts, repository, ids = inputs(tmp_path)
    run = run_catchup(
        uuid4(),
        ids,
        CatchUpConfig(date(2026, 11, 1), date(2026, 11, 3)),
        artifacts,
        repository,
        descriptive=True,
        calendar=bist_calendar(),
    )
    snapshot = repository.get_snapshot(ids[0])
    assert snapshot.prices is not None
    (tmp_path / snapshot.prices.key).unlink()
    assert replay_run(run.run_id, artifacts, repository)["analytical_state"] == "INVESTIGATE"
    with pytest.raises(ArtifactError):
        run_catchup(
            uuid4(),
            ids,
            CatchUpConfig(date(2026, 11, 1), date(2026, 11, 3)),
            artifacts,
            repository,
            descriptive=True,
            calendar=bist_calendar(),
        )


def test_corrupt_report_cannot_be_replayed(tmp_path: Path) -> None:
    artifacts, repository, ids = inputs(tmp_path)
    run = run_catchup(
        uuid4(),
        ids,
        CatchUpConfig(date(2026, 11, 1), date(2026, 11, 3)),
        artifacts,
        repository,
        calendar=bist_calendar(),
    )
    (tmp_path / run.report.key).write_bytes(b"{}")
    with pytest.raises(ArtifactError):
        replay_run(run.run_id, artifacts, repository)


def test_same_instrument_cannot_be_its_own_peer(tmp_path: Path) -> None:
    artifacts, repository, ids = inputs(tmp_path)
    with pytest.raises(ValueError, match="distinct"):
        run_catchup(
            uuid4(),
            (ids[0], ids[0]),
            CatchUpConfig(date(2026, 11, 1), date(2026, 11, 3)),
            artifacts,
            repository,
            calendar=bist_calendar(),
        )


def test_current_provider_metadata_cannot_enter_historical_evidence(tmp_path: Path) -> None:
    artifacts, repository, ids = inputs(tmp_path)
    original = repository.records[ids[0]]
    details = json.loads(original.details_json)
    details["provider_metadata"] = {"regularMarketPrice": 987654, "future_news": "HINDSIGHT"}
    repository.records[ids[0]] = replace(original, details_json=json.dumps(details))
    run = run_catchup(
        uuid4(),
        ids,
        CatchUpConfig(date(2026, 11, 1), date(2026, 11, 3)),
        artifacts,
        repository,
        descriptive=True,
        calendar=bist_calendar(),
    )
    payload = artifacts.read(run.report)
    assert b"987654" not in payload
    assert b"HINDSIGHT" not in payload


def calendar_inputs(tmp_path: Path, *, unexpected: bool = False):  # type: ignore[no-untyped-def]
    artifacts, repository = LocalArtifacts(tmp_path), MemoryResearch()
    identities = []
    for symbol, prices in (("A", (100, 100, 121)), ("B", (100, 110, 110))):

        class Prices(Simulator):
            def fetch(
                self,
                alias: str,
                request: PriceRequest,
                timeout: float,
                values: tuple[int, ...] = prices,
            ) -> Capture:
                capture = super().fetch(alias, request, timeout)
                rows = [
                    {
                        "label": f"2026-11-{day:02}T00:00:00+03:00",
                        "Open": value,
                        "High": value,
                        "Low": value,
                        "Close": value,
                        "Volume": 100,
                    }
                    for day, value in zip((2, 3, 5), values, strict=True)
                ]
                if unexpected:
                    rows.insert(0, dict(rows[0], label="2026-11-01T00:00:00+03:00"))
                return replace(capture, payload=json.dumps(rows).encode())

        registry, request = setup()
        request = replace(request, end=date(2026, 11, 6))
        result = acquire(registry, request, (Prices(),))
        assert result.capture is not None
        result = replace(result, capture=replace(result.capture, symbol=symbol))
        identities.append(publish_acquisition(uuid4(), result, artifacts, repository).snapshot_id)
    return artifacts, repository, tuple(identities)


def test_date_missing_from_every_peer_remains_a_session_in_forward_horizon(tmp_path: Path) -> None:
    artifacts, repository, identities = calendar_inputs(tmp_path)
    record = run_catchup(
        uuid4(),
        identities,
        CatchUpConfig(date(2026, 11, 2), date(2026, 11, 5), lookback=1, horizons=(1,)),
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    report = replay_run(record.run_id, artifacts, repository)
    measurements = report["measurements"]
    assert isinstance(measurements, dict)
    assert measurements["events"][0]["outcomes"][0]["relative_return"] is None
    assert measurements["events"][0]["outcomes"][0]["reason"] == "missing_price"
    assert measurements["excluded_signal_dates"] == ["2026-11-04", "2026-11-05"]
    assert report["calendar_coverage"][0]["missing_sessions"] == ["2026-11-04"]  # type: ignore[index]


def test_calendar_artifact_is_pinned_and_strict_mode_stays_blocked(tmp_path: Path) -> None:
    from harns.application.snapshots import ArtifactRef

    artifacts, repository, identities = calendar_inputs(tmp_path)
    record = run_catchup(
        uuid4(),
        identities,
        CatchUpConfig(date(2026, 11, 2), date(2026, 11, 5)),
        artifacts,
        repository,
        calendar=bist_calendar(),
    )
    report = replay_run(record.run_id, artifacts, repository)
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    calendar = report["calendar"]
    assert isinstance(calendar, dict)
    assert calendar["digest"] == bist_calendar().digest
    assert (
        json.loads(artifacts.read(ArtifactRef(**calendar["artifact"]))) == bist_calendar().to_dict()
    )


def test_unexpected_non_session_or_wrong_venue_blocks_descriptive_workflow(tmp_path: Path) -> None:
    artifacts, repository, identities = calendar_inputs(tmp_path, unexpected=True)
    record = run_catchup(
        uuid4(),
        identities,
        CatchUpConfig(date(2026, 11, 2), date(2026, 11, 5)),
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=True,
    )
    report = replay_run(record.run_id, artifacts, repository)
    assert "unexpected_session_labels" in report["blocked_reasons"]  # type: ignore[operator]
    assert report["measurements"] is None
    other = replace(bist_calendar(), venue="XOTHER")
    record = run_catchup(
        uuid4(),
        identities,
        CatchUpConfig(date(2026, 11, 2), date(2026, 11, 5)),
        artifacts,
        repository,
        calendar=other,
        descriptive=True,
    )
    blocked = replay_run(record.run_id, artifacts, repository)["blocked_reasons"]
    assert isinstance(blocked, list)
    assert "calendar_venue_or_timezone_mismatch" in blocked
