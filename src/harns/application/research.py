"""Ordered deterministic catch-up workflow and immutable stored-view replay."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from hashlib import sha256
from typing import Protocol
from uuid import UUID, uuid4

from harns.analytics.catchup import CatchUpConfig, analyze_catchup
from harns.application.snapshots import (
    ArtifactRef,
    ArtifactStore,
    SnapshotRepository,
    canonical_json,
)
from harns.storage.prices import decode_prices


@dataclass(frozen=True)
class CompletedRun:
    run_id: UUID
    attempt_id: UUID
    snapshot_ids: tuple[UUID, ...]
    report: ArtifactRef

    def to_dict(self) -> dict[str, object]:
        return {
            "run_id": str(self.run_id),
            "attempt_id": str(self.attempt_id),
            "snapshot_ids": list(map(str, self.snapshot_ids)),
            "report": asdict(self.report),
        }

    @classmethod
    def from_dict(cls, document: dict[str, object]) -> CompletedRun:
        raw = json.loads(canonical_json(document))
        return cls(
            UUID(raw["run_id"]),
            UUID(raw["attempt_id"]),
            tuple(UUID(value) for value in raw["snapshot_ids"]),
            ArtifactRef(**raw["report"]),
        )

    @property
    def fingerprint(self) -> str:
        document = self.to_dict()
        document.pop("run_id")
        return sha256(canonical_json(document)).hexdigest()


class ResearchRepository(SnapshotRepository, Protocol):
    def save_run(self, record: CompletedRun) -> CompletedRun: ...

    def get_run(self, run_id: UUID) -> CompletedRun: ...


def run_catchup(
    attempt_id: UUID,
    snapshot_ids: tuple[UUID, ...],
    config: CatchUpConfig,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    *,
    descriptive: bool = False,
) -> CompletedRun:
    snapshots = tuple(repository.get_snapshot(identity) for identity in snapshot_ids)
    if (
        len(snapshots) < 2
        or len({item.symbol for item in snapshots}) != len(snapshots)
        or len({item.instrument_id for item in snapshots}) != len(snapshots)
    ):
        raise ValueError("select at least two distinct instruments as the explicit peer group")
    stages = ["QUESTION_VALIDATED", "SNAPSHOTS_LOADED", "DATA_QUALITY_CHECKED"]
    blocked = []
    if any(item.prices is None for item in snapshots):
        blocked.append("rejected_price_snapshot")
    if not descriptive and any(not item.point_in_time_eligible for item in snapshots):
        blocked.append("point_in_time_eligibility_unverified")
    metadata = [json.loads(item.details_json) for item in snapshots]
    semantics = {
        (item["currency"], item["basis"], item["price_unit"], item["timezone"], item["interval"])
        for item in metadata
    }
    if len(semantics) != 1:
        blocked.append("incompatible_price_semantics")
    measurements = None
    if not blocked:
        series = {}
        for snapshot in snapshots:
            assert snapshot.prices is not None
            bars = decode_prices(artifacts.read(snapshot.prices))
            if len(bars) != snapshot.row_count or any(
                bar.instrument_id != snapshot.instrument_id for bar in bars
            ):
                raise ValueError("snapshot price identity/count mismatch")
            series[snapshot.symbol] = {bar.session_date: bar.close for bar in bars}
            if len(series[snapshot.symbol]) != len(bars):
                raise ValueError("duplicate snapshot sessions")
        sessions = tuple(sorted({day for prices in series.values() for day in prices}))
        measurements = asdict(analyze_catchup(series, sessions, config))
        stages.extend(("ANALYSIS_EXECUTED", "HISTORICAL_EVALUATION_EXECUTED"))
    stages.extend(("EVIDENCE_ASSEMBLED", "RISK_REVIEWED", "CLOSED"))
    report = {
        "workflow": "sector_catchup_price_event_study",
        "workflow_version": "1",
        "calculation_version": "1",
        "decimal_precision": 28,
        "mode": "descriptive_latest_vintage" if descriptive else "strict",
        "snapshot_ids": list(map(str, snapshot_ids)),
        "parameters": asdict(config),
        "return_unit": "fraction",
        "peer_definition": "explicit_group_excluding_target",
        "session_policy": "union_of_provider_labels_unverified",
        "assessment": "BLOCKED_BY_DATA_QUALITY" if blocked else "INCONCLUSIVE",
        "analytical_state": "ANALYSIS_UNSAFE" if blocked else "INVESTIGATE",
        "blocked_reasons": blocked,
        "stages": stages,
        "measurements": measurements,
        "warnings": [
            "provider_labels_are_not_verified_sessions",
            "latest_vintage_not_point_in_time",
            "instrument_identity_requires_source_verification",
            "price_only_no_fundamental_or_macro_confirmation",
            "peer_median_is_not_portfolio",
            "historical_event_study_not_trading_backtest",
            "fixed_peer_group_selection_limitations",
        ],
        "source_quality": [
            {
                "snapshot_id": str(snapshot.snapshot_id),
                "details": {
                    key: detail[key]
                    for key in (
                        "provider",
                        "source",
                        "adapter_version",
                        "library_version",
                        "normalization_version",
                        "validation_version",
                        "start",
                        "end_exclusive",
                        "currency",
                        "basis",
                        "timezone",
                        "warnings",
                        "attempts",
                        "point_in_time_eligible",
                    )
                },
            }
            for snapshot, detail in zip(snapshots, metadata, strict=True)
        ],
        "skipped_stages": {
            "AI_EXPLANATION": "deterministic_slice",
            "HUMAN_REVIEW": "not_implemented",
        },
    }
    ref = artifacts.put(canonical_json(report))
    artifacts.read(ref)
    return repository.save_run(CompletedRun(uuid4(), attempt_id, snapshot_ids, ref))


def replay_run(
    run_id: UUID,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
) -> dict[str, object]:
    record = repository.get_run(run_id)
    report: dict[str, object] = json.loads(artifacts.read(record.report))
    return report
