"""Read-only reproduction of supported retained SMA strategy evidence."""

from dataclasses import asdict
from datetime import date
from hashlib import sha256
from uuid import UUID

from harns.application.backtest_research import SmaBacktestConfig, run_sma_backtest
from harns.application.research import CompletedRun, ResearchRepository
from harns.application.snapshots import ArtifactStore, SnapshotManifest
from harns.application.verification import (
    RetainedArtifacts,
    artifact_ref,
    read_json,
    require_decimal,
    require_fields,
    require_string,
)
from harns.domain.calendar import MarketCalendar
from harns.domain.strategies import DailyBacktestConfig


class _ReadOnlyResearch:
    def __init__(self, repository: ResearchRepository, source: CompletedRun) -> None:
        self.repository = repository
        self.source = source
        self.verified = False

    def publish(self, manifest: SnapshotManifest) -> SnapshotManifest:
        raise ValueError("baseline verification cannot publish snapshots")

    def get_snapshot(self, snapshot_id: UUID) -> SnapshotManifest:
        return self.repository.get_snapshot(snapshot_id)

    def get_run(self, run_id: UUID) -> CompletedRun:
        return self.repository.get_run(run_id)

    def save_run(self, record: CompletedRun) -> CompletedRun:
        if (
            self.verified
            or record.fingerprint != self.source.fingerprint
            or record.snapshot_ids != self.source.snapshot_ids
            or record.report != self.source.report
        ):
            raise ValueError("baseline reproduction does not match retained source run")
        self.verified = True
        return self.source


def _config(value: object) -> SmaBacktestConfig:
    fields = require_fields(value, {"execution", "split_on", "fast_period", "slow_period"})
    execution = require_fields(
        fields["execution"],
        {"start", "as_of", "initial_cash", "commission_bps", "slippage_bps", "stop_loss_fraction"},
    )
    fast, slow = fields["fast_period"], fields["slow_period"]
    if type(fast) is not int or type(slow) is not int:
        raise ValueError("baseline SMA periods require integers")
    return SmaBacktestConfig(
        DailyBacktestConfig(
            date.fromisoformat(require_string(execution["start"])),
            date.fromisoformat(require_string(execution["as_of"])),
            require_decimal(execution["initial_cash"]),
            require_decimal(execution["commission_bps"]),
            require_decimal(execution["slippage_bps"]),
            require_decimal(execution["stop_loss_fraction"])
            if execution["stop_loss_fraction"] is not None
            else None,
        ),
        date.fromisoformat(require_string(fields["split_on"])),
        fast,
        slow,
    )


def load_sma_backtest(
    source_run_id: UUID,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    *,
    calendar: MarketCalendar,
    descriptive: bool = False,
) -> tuple[CompletedRun, dict[str, object], SmaBacktestConfig]:
    """Reproduce pinned SMA evidence through read-only artifact and repository ports."""
    source = repository.get_run(source_run_id)
    if source.run_id != source_run_id or len(source.snapshot_ids) != 1:
        raise ValueError("baseline requires one pinned stock snapshot and matching run identity")
    ref = artifact_ref(asdict(source.report))
    if ref.size > 16 * 1024 * 1024:
        raise ValueError("baseline report exceeds supported size")
    payload = artifacts.read(ref)
    if len(payload) != ref.size or sha256(payload).hexdigest() != ref.digest:
        raise ValueError("baseline report integrity mismatch")
    document = read_json(payload)
    if not isinstance(document, dict):
        raise ValueError("baseline report must be an object")
    fields = {
        "workflow",
        "workflow_version",
        "strategy",
        "strategy_version",
        "engine_version",
        "formula_version",
        "trend_version",
        "decimal_precision",
        "mode",
        "snapshot_ids",
        "snapshot",
        "symbol",
        "capital_currency",
        "parameters",
        "config_artifact",
        "session_policy",
        "availability_policy",
        "calendar",
        "return_unit",
        "cost_policy",
        "terminal_policy",
        "out_of_sample_policy",
        "partition_policy",
        "benchmark_policy",
        "strategy_responsibilities",
        "periods",
        "assessment",
        "analytical_state",
        "blocked_reasons",
        "stages",
        "warnings",
        "skipped_stages",
    }
    if "measurements" in document:
        fields.add("measurements")
    report = require_fields(document, fields)
    if report["workflow"] != "sma_strategy_backtest" or report["workflow_version"] != "1":
        raise ValueError("unsupported baseline workflow or version")
    if report["mode"] != ("descriptive_latest_vintage" if descriptive else "strict"):
        raise ValueError("comparison mode must match baseline mode")
    if report["snapshot_ids"] != [str(source.snapshot_ids[0])]:
        raise ValueError("baseline snapshot references differ from retained run")
    calendar_fields = require_fields(report["calendar"], {"calendar_id", "digest", "artifact"})
    if (calendar_fields["calendar_id"], calendar_fields["digest"]) != (
        calendar.calendar_id,
        calendar.digest,
    ):
        raise ValueError("comparison calendar must match baseline calendar")
    config = _config(report["parameters"])
    stock = repository.get_snapshot(source.snapshot_ids[0])
    artifacts.read(stock.capture)
    readonly = _ReadOnlyResearch(repository, source)
    run_sma_backtest(
        source.attempt_id,
        stock.snapshot_id,
        config,
        RetainedArtifacts(artifacts),
        readonly,
        calendar=calendar,
        descriptive=descriptive,
    )
    if not readonly.verified:
        raise ValueError("baseline reproduction was not verified")
    return source, report, config
