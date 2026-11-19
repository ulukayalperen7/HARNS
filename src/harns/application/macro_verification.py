"""Read-only reproduction of D and its retained structured-evidence strategy chain."""

from dataclasses import asdict
from datetime import date
from hashlib import sha256
from uuid import UUID

from harns.analytics.macro_filter import MacroEntryConfig
from harns.application.backtest_research import SmaBacktestConfig
from harns.application.backtest_verification import parse_sma_config
from harns.application.macro_research import (
    MacroBacktestConfig,
    MacroBundleBinding,
    run_macro_backtest,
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


def load_macro_backtest(
    source_run_id: UUID,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    *,
    calendar: MarketCalendar,
    descriptive: bool = False,
) -> tuple[CompletedRun, dict[str, object], SmaBacktestConfig]:
    source = repository.get_run(source_run_id)
    if source.run_id != source_run_id or not source.snapshot_ids:
        raise ValueError("macro source identity mismatch")
    ref = artifact_ref(asdict(source.report))
    if ref.size > 16 * 1024 * 1024:
        raise ValueError("macro source report size limit")
    payload = artifacts.read(ref)
    if len(payload) != ref.size or sha256(payload).hexdigest() != ref.digest:
        raise ValueError("macro source report integrity mismatch")
    report = read_json(payload)
    if (
        not isinstance(report, dict)
        or report.get("workflow") != "macro_strategy_backtest"
        or report.get("workflow_version") != "1"
    ):
        raise ValueError("unsupported macro source workflow or version")
    if report.get("mode") != ("descriptive_latest_vintage" if descriptive else "strict"):
        raise ValueError("metric mode must match macro source mode")
    if report.get("snapshot_ids") != list(map(str, source.snapshot_ids)):
        raise ValueError("macro source snapshot references mismatch")
    params = require_fields(report.get("parameters"), {"entry", "bundles"})
    fields = require_fields(
        params["entry"],
        {
            "max_fx_spread_fraction",
            "max_cbrt_percent",
            "max_fed_upper_percent",
            "max_cpi_yoy_percent",
        },
    )
    rows = params["bundles"]
    if not isinstance(rows, list) or len(rows) > 1000:
        raise ValueError("bounded macro bundle bindings required")
    bindings = []
    for raw in rows:
        row = require_fields(raw, {"session_date", "bundle_ref"})
        bindings.append(
            MacroBundleBinding(
                date.fromisoformat(require_string(row["session_date"])),
                artifact_ref(row["bundle_ref"]),
            )
        )
    config = MacroBacktestConfig(
        MacroEntryConfig(
            require_decimal(fields["max_fx_spread_fraction"]),
            require_decimal(fields["max_cbrt_percent"]),
            require_decimal(fields["max_fed_upper_percent"]),
            require_decimal(fields["max_cpi_yoy_percent"]),
        ),
        tuple(bindings),
    )
    parent = require_fields(
        report.get("source_run"), {"run_id", "attempt_id", "snapshot_ids", "report"}
    )
    readonly = ReproducedResearch(repository, source)
    run_macro_backtest(
        source.attempt_id,
        UUID(require_string(parent["run_id"])),
        config,
        RetainedArtifacts(artifacts),
        readonly,
        calendar=calendar,
        descriptive=descriptive,
    )
    if not readonly.verified:
        raise ValueError("macro source reproduction was not verified")
    return source, report, parse_sma_config(report["inherited_execution"])
