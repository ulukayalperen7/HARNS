"""Reproduce supported retained Strategy B evidence without metadata writes."""

from dataclasses import asdict
from hashlib import sha256
from uuid import UUID

from harns.analytics.sector_filter import SectorEntryConfig
from harns.application.backtest_research import SmaBacktestConfig
from harns.application.backtest_verification import parse_sma_config
from harns.application.research import CompletedRun, ResearchRepository
from harns.application.run_verification import ReproducedResearch
from harns.application.sector_research import PeerBinding, SectorBacktestConfig, run_sector_backtest
from harns.application.snapshots import ArtifactStore
from harns.application.verification import (
    RetainedArtifacts,
    artifact_ref,
    read_json,
    require_decimal,
    require_fields,
    require_string,
)
from harns.domain.calendar import MarketCalendar


def load_sector_backtest(
    source_run_id: UUID,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    *,
    calendar: MarketCalendar,
    descriptive: bool = False,
) -> tuple[CompletedRun, dict[str, object], SmaBacktestConfig]:
    source = repository.get_run(source_run_id)
    if source.run_id != source_run_id or not source.snapshot_ids:
        raise ValueError("sector source identity mismatch")
    ref = artifact_ref(asdict(source.report))
    if ref.size > 16 * 1024 * 1024:
        raise ValueError("sector source report exceeds supported size")
    payload = artifacts.read(ref)
    if len(payload) != ref.size or sha256(payload).hexdigest() != ref.digest:
        raise ValueError("sector source report integrity mismatch")
    report = read_json(payload)
    if (
        not isinstance(report, dict)
        or report.get("workflow") != "sector_strategy_backtest"
        or report.get("workflow_version") != "1"
    ):
        raise ValueError("unsupported sector source workflow or version")
    if report.get("mode") != ("descriptive_latest_vintage" if descriptive else "strict"):
        raise ValueError("fundamental mode must match sector source mode")
    if report.get("snapshot_ids") != list(map(str, source.snapshot_ids)):
        raise ValueError("sector source snapshot references mismatch")
    fields = require_fields(
        report.get("parameters"), {"cohort_ref", "target_code", "peers", "entry"}
    )
    entry = require_fields(fields["entry"], {"lookback", "minimum_lag"})
    if type(entry["lookback"]) is not int or not isinstance(fields["peers"], list):
        raise ValueError("invalid sector source parameters")
    peers = []
    for item in fields["peers"]:
        peer = require_fields(item, {"code", "snapshot_id"})
        peers.append(
            PeerBinding(require_string(peer["code"]), UUID(require_string(peer["snapshot_id"])))
        )
    config = SectorBacktestConfig(
        artifact_ref(fields["cohort_ref"]),
        require_string(fields["target_code"]),
        tuple(peers),
        SectorEntryConfig(entry["lookback"], require_decimal(entry["minimum_lag"])),
    )
    parent = require_fields(
        report.get("source_run"), {"run_id", "attempt_id", "snapshot_ids", "report"}
    )
    readonly = ReproducedResearch(repository, source)
    run_sector_backtest(
        source.attempt_id,
        UUID(require_string(parent["run_id"])),
        config,
        RetainedArtifacts(artifacts),
        readonly,
        calendar=calendar,
        descriptive=descriptive,
    )
    if not readonly.verified:
        raise ValueError("sector source reproduction was not verified")
    return source, report, parse_sma_config(report["inherited_execution"])
