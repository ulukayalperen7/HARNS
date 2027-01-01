"""Ordered deterministic catch-up workflow and immutable stored-view replay."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from decimal import Decimal
from hashlib import sha256
from typing import Any, Protocol
from uuid import UUID, uuid4

from harns.analytics.catchup import (
    PARTITION_WARNINGS,
    CatchUpConfig,
    analyze_catchup,
    analyze_catchup_partitions,
)
from harns.application.snapshots import (
    ArtifactRef,
    ArtifactStore,
    SnapshotManifest,
    SnapshotRepository,
    canonical_json,
)
from harns.domain.calendar import CalendarCoverageError, MarketCalendar
from harns.domain.prices import BASIS
from harns.domain.reference import calendar_date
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


@dataclass(frozen=True)
class CatchUpInput:
    snapshots: tuple[SnapshotManifest, ...]
    calendar_ref: ArtifactRef
    sessions: tuple[date, ...]
    series: dict[str, dict[date, Decimal]]
    metadata: list[dict[str, Any]]
    coverage: list[dict[str, object]]
    blocked: tuple[str, ...]
    warnings: tuple[str, ...]


def prepare_catchup_inputs(
    snapshots: tuple[SnapshotManifest, ...],
    config: CatchUpConfig,
    artifacts: ArtifactStore,
    *,
    calendar: MarketCalendar,
    descriptive: bool,
    require_equity_semantics: bool = False,
) -> CatchUpInput:
    if (
        len(snapshots) < 2
        or len({item.symbol for item in snapshots}) != len(snapshots)
        or len({item.instrument_id for item in snapshots}) != len(snapshots)
    ):
        raise ValueError("select at least two distinct instruments as the explicit peer group")
    blocked = []
    if any(item.prices is None for item in snapshots):
        blocked.append("rejected_price_snapshot")
    if not descriptive and any(not item.point_in_time_eligible for item in snapshots):
        blocked.append("point_in_time_eligibility_unverified")
    metadata = [json.loads(item.details_json) for item in snapshots]
    if require_equity_semantics and any(
        item.get("dataset_type") != "daily_prices"
        or item.get("interval") != "1d"
        or item.get("basis") != BASIS
        or item.get("price_unit") != "quote-per-share"
        or not isinstance(item.get("currency"), str)
        or not item["currency"].strip()
        or item.get("quote_asset") != item["currency"]
        or not isinstance(item.get("timezone"), str)
        or not item["timezone"].strip()
        for item in metadata
    ):
        raise ValueError("controlled catch-up requires canonical daily equity price semantics")
    if not calendar.coverage.contains(config.as_of):
        raise CalendarCoverageError("analysis date outside calendar coverage")
    session_start = min(config.start, *(date.fromisoformat(item["start"]) for item in metadata))
    sessions = calendar.sessions(session_start, config.as_of + timedelta(days=1))
    calendar_ref = artifacts.put(canonical_json(calendar.to_dict()))
    artifacts.read(calendar_ref)
    if any(
        item.get("venue") != calendar.venue or item["timezone"] != calendar.timezone
        for item in metadata
    ):
        blocked.append("calendar_venue_or_timezone_mismatch")
    semantics = {
        (item["currency"], item["basis"], item["price_unit"], item["timezone"], item["interval"])
        for item in metadata
    }
    if len(semantics) != 1:
        blocked.append("incompatible_price_semantics")
    series = {}
    coverage: list[dict[str, object]] = []
    expected = frozenset(sessions)
    for snapshot, details in zip(snapshots, metadata, strict=True):
        if snapshot.prices is None:
            coverage.append(
                {
                    "snapshot_id": str(snapshot.snapshot_id),
                    "symbol": snapshot.symbol,
                    "source_rejected": True,
                    "missing_sessions": None,
                    "unexpected_sessions": None,
                }
            )
            continue
        bars = decode_prices(artifacts.read(snapshot.prices))
        if len(bars) != snapshot.row_count or any(
            bar.instrument_id != snapshot.instrument_id for bar in bars
        ):
            raise ValueError("snapshot price identity/count mismatch")
        if require_equity_semantics and any(
            (bar.currency, bar.basis, bar.price_unit, bar.timezone)
            != (details["currency"], details["basis"], details["price_unit"], details["timezone"])
            for bar in bars
        ):
            raise ValueError("catch-up price bars differ from their snapshot semantics")
        series[snapshot.symbol] = {bar.session_date: bar.close for bar in bars}
        if len(series[snapshot.symbol]) != len(bars):
            raise ValueError("duplicate snapshot sessions")
        observed = frozenset(day for day in series[snapshot.symbol] if day <= config.as_of)
        unexpected = sorted(observed - expected)
        if unexpected and "unexpected_session_labels" not in blocked:
            blocked.append("unexpected_session_labels")
        coverage.append(
            {
                "snapshot_id": str(snapshot.snapshot_id),
                "symbol": snapshot.symbol,
                "source_rejected": False,
                "missing_sessions": sorted(expected - observed),
                "unexpected_sessions": unexpected,
            }
        )
    warnings: tuple[str, ...] = (
        "exceptional_closures_unverified",
        "session_close_and_publication_time_unverified",
        "latest_vintage_not_point_in_time",
        "instrument_identity_requires_source_verification",
        "price_only_no_fundamental_or_macro_confirmation",
        "peer_median_is_not_portfolio",
        "historical_event_study_not_trading_backtest",
        "fixed_peer_group_selection_limitations",
    )
    if any(item.get("derivation") for item in metadata):
        warnings += ("explicit_missing_ohlc_quarantine",)
    return CatchUpInput(
        snapshots, calendar_ref, sessions, series, metadata, coverage, tuple(blocked), warnings
    )


def run_catchup(
    attempt_id: UUID,
    snapshot_ids: tuple[UUID, ...],
    config: CatchUpConfig,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    *,
    calendar: MarketCalendar,
    descriptive: bool = False,
    split: date | None = None,
) -> CompletedRun:
    if split is not None:
        calendar_date(split)
        if not config.start < split <= config.as_of:
            raise ValueError("require start < split <= as_of")
    snapshots = tuple(repository.get_snapshot(identity) for identity in snapshot_ids)
    inputs = prepare_catchup_inputs(
        snapshots, config, artifacts, calendar=calendar, descriptive=descriptive
    )
    stages = ["QUESTION_VALIDATED", "SNAPSHOTS_LOADED", "DATA_QUALITY_CHECKED"]
    measurements = None
    if not inputs.blocked:
        measurements = asdict(
            analyze_catchup(inputs.series, inputs.sessions, config)
            if split is None
            else analyze_catchup_partitions(inputs.series, inputs.sessions, config, split)
        )
        stages.extend(("ANALYSIS_EXECUTED", "HISTORICAL_EVALUATION_EXECUTED"))
    stages.extend(("EVIDENCE_ASSEMBLED", "RISK_REVIEWED", "CLOSED"))
    report = {
        "workflow": "sector_catchup_price_event_study",
        "workflow_version": "5",
        "calculation_version": "3",
        "decimal_precision": 28,
        "mode": "descriptive_latest_vintage" if descriptive else "strict",
        "snapshot_ids": list(map(str, snapshot_ids)),
        "parameters": asdict(config),
        "return_unit": "fraction",
        "reference_definition": (
            "explicit_group_including_target"
            if config.reference == "selected_group"
            else "explicit_group_excluding_target"
        ),
        "session_policy": "official_annual_scheduled_sessions",
        "calendar": {
            "calendar_id": calendar.calendar_id,
            "digest": calendar.digest,
            "artifact": asdict(inputs.calendar_ref),
        },
        "calendar_coverage": inputs.coverage,
        "assessment": "BLOCKED_BY_DATA_QUALITY" if inputs.blocked else "INCONCLUSIVE",
        "analytical_state": "ANALYSIS_UNSAFE" if inputs.blocked else "INVESTIGATE",
        "blocked_reasons": inputs.blocked,
        "stages": stages,
        "measurements": measurements,
        "warnings": list(inputs.warnings),
        "source_quality": [
            {
                "snapshot_id": str(snapshot.snapshot_id),
                "details": {
                    key: detail.get(key)
                    for key in (
                        "provider",
                        "venue",
                        "quote_asset",
                        "derivation",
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
            for snapshot, detail in zip(snapshots, inputs.metadata, strict=True)
        ],
        "skipped_stages": {
            "AI_EXPLANATION": "deterministic_slice",
            "HUMAN_REVIEW": "not_implemented",
        },
    }
    if split is not None:
        report["workflow_version"] = "6"
        report["calculation_version"] = "4"
        report["parameters"] = {**asdict(config), "split": split}
        report["partition_policy"] = (
            "independent_selection_with_historical_warmup_and_censored_in_sample_outcomes"
        )
        source_warnings = report["warnings"]
        assert isinstance(source_warnings, list)
        report["warnings"] = [
            *source_warnings,
            *PARTITION_WARNINGS,
        ]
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
    if report.get("schema") == "harns.ecb-reference-analysis/1":
        from harns.application.fx_reference import replay_fx_report

        return replay_fx_report(run_id, artifacts, repository)
    return report
