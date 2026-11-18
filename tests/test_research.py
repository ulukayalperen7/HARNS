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
from harns.storage.artifacts import ArtifactError, LocalArtifacts
from tests.test_acquisition import Simulator, setup
from tests.test_snapshots import MemorySnapshots


class MemoryResearch(MemorySnapshots):
    def __init__(self) -> None:
        super().__init__()
        self.runs: dict[object, CompletedRun] = {}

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
        uuid4(), ids, CatchUpConfig(date(2026, 11, 1), date(2026, 11, 3)), artifacts, repository
    )
    report = replay_run(run.run_id, artifacts, repository)
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    assert report["measurements"] is None
    stages = report["stages"]
    assert isinstance(stages, list)
    assert "ANALYSIS_EXECUTED" not in stages
    assert report["snapshot_ids"] == list(map(str, ids))


def test_descriptive_run_and_replay_are_repeatable(tmp_path: Path) -> None:
    artifacts, repository, ids = inputs(tmp_path)
    attempt = uuid4()
    config = CatchUpConfig(date(2026, 11, 1), date(2026, 11, 3), lookback=1)
    run = run_catchup(attempt, ids, config, artifacts, repository, descriptive=True)
    assert run_catchup(attempt, ids, config, artifacts, repository, descriptive=True) == run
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
        )


def test_corrupt_report_cannot_be_replayed(tmp_path: Path) -> None:
    artifacts, repository, ids = inputs(tmp_path)
    run = run_catchup(
        uuid4(), ids, CatchUpConfig(date(2026, 11, 1), date(2026, 11, 3)), artifacts, repository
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
    )
    payload = artifacts.read(run.report)
    assert b"987654" not in payload
    assert b"HINDSIGHT" not in payload
