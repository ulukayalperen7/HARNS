"""Read-only reproduction of retained C studies and their complete source chain."""

from dataclasses import asdict
from datetime import datetime, time
from hashlib import sha256
from uuid import UUID

from harns.analytics.fundamental_filter import FundamentalEntryConfig
from harns.application.backtest_research import SmaBacktestConfig
from harns.application.backtest_verification import parse_sma_config
from harns.application.fundamental_research import (
    FundamentalBacktestConfig,
    IssuerReleaseBinding,
    run_fundamental_backtest,
)
from harns.application.research import CompletedRun, ResearchRepository
from harns.application.run_verification import ReproducedResearch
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


def load_fundamental_backtest(
    source_run_id: UUID,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    *,
    calendar: MarketCalendar,
    descriptive: bool = False,
) -> tuple[CompletedRun, dict[str, object], SmaBacktestConfig, FundamentalBacktestConfig]:
    source = repository.get_run(source_run_id)
    if source.run_id != source_run_id or not source.snapshot_ids:
        raise ValueError("fundamental source identity mismatch")
    ref = artifact_ref(asdict(source.report))
    if ref.size > 16 * 1024 * 1024:
        raise ValueError("fundamental source report size limit")
    payload = artifacts.read(ref)
    if len(payload) != ref.size or sha256(payload).hexdigest() != ref.digest:
        raise ValueError("fundamental source report integrity mismatch")
    report = read_json(payload)
    if (
        not isinstance(report, dict)
        or report.get("workflow") != "fundamental_strategy_backtest"
        or report.get("workflow_version") != "1"
    ):
        raise ValueError("unsupported fundamental source workflow or version")
    if report.get("mode") != ("descriptive_latest_vintage" if descriptive else "strict"):
        raise ValueError("macro mode must match fundamental source mode")
    if report.get("snapshot_ids") != list(map(str, source.snapshot_ids)):
        raise ValueError("fundamental source snapshot references mismatch")
    params = require_fields(
        report.get("parameters"),
        {"entry", "releases", "assumed_full_close_time", "assumed_half_close_time"},
    )
    entry = require_fields(
        params["entry"],
        {
            "issuer_ref",
            "scope",
            "currency",
            "margin_period_basis",
            "minimum_margin_change",
            "maximum_leverage_change",
            "max_age_days",
        },
    )
    age = entry["max_age_days"]
    if type(age) is not int or not isinstance(params["releases"], list):
        raise ValueError("invalid fundamental source parameters")
    releases = []
    for raw in params["releases"]:
        fields = require_fields(raw, {"release_id", "manifest", "assumed_available_at"})
        assumed = fields["assumed_available_at"]
        releases.append(
            IssuerReleaseBinding(
                require_string(fields["release_id"]),
                artifact_ref(fields["manifest"]),
                datetime.fromisoformat(require_string(assumed)) if assumed is not None else None,
            )
        )
    full, half = params["assumed_full_close_time"], params["assumed_half_close_time"]
    config = FundamentalBacktestConfig(
        FundamentalEntryConfig(
            require_string(entry["issuer_ref"]),
            require_string(entry["scope"]),
            require_string(entry["currency"]),
            require_string(entry["margin_period_basis"]),
            require_decimal(entry["minimum_margin_change"]),
            require_decimal(entry["maximum_leverage_change"]),
            age,
        ),
        tuple(releases),
        time.fromisoformat(require_string(full)) if full is not None else None,
        time.fromisoformat(require_string(half)) if half is not None else None,
    )
    parent = require_fields(
        report.get("source_run"), {"run_id", "attempt_id", "snapshot_ids", "report"}
    )
    readonly = ReproducedResearch(repository, source)
    run_fundamental_backtest(
        source.attempt_id,
        UUID(require_string(parent["run_id"])),
        config,
        RetainedArtifacts(artifacts),
        readonly,
        calendar=calendar,
        descriptive=descriptive,
    )
    if not readonly.verified:
        raise ValueError("fundamental source reproduction was not verified")
    return source, report, parse_sma_config(report["inherited_execution"]), config
