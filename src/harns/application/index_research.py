"""Retain a separate index-price comparison after read-only reproduction of its strategy."""

from dataclasses import asdict
from datetime import date, timedelta
from decimal import (
    ROUND_HALF_EVEN,
    Context,
    Decimal,
    DecimalException,
    DivisionByZero,
    InvalidOperation,
    Overflow,
    Underflow,
    localcontext,
)
from hashlib import sha256
from uuid import UUID, uuid4

from harns.analytics.index_benchmark import IndexBenchmarkConfig, analyze_index_benchmark
from harns.application.backtest_research import SmaBacktestConfig, run_sma_backtest
from harns.application.price_research import load_price_research
from harns.application.research import CompletedRun, ResearchRepository
from harns.application.snapshots import ArtifactStore, SnapshotManifest, canonical_json
from harns.application.verification import (
    RetainedArtifacts,
    artifact_ref,
    read_json,
    require_fields,
    require_string,
    retain_verified,
)
from harns.domain.calendar import CalendarCoverageError, MarketCalendar
from harns.domain.reference import identifier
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


def _decimal(value: object) -> Decimal:
    try:
        number = Decimal(require_string(value))
    except DecimalException as error:
        raise ValueError("baseline configuration requires finite decimal strings") from error
    if not number.is_finite():
        raise ValueError("baseline configuration requires finite decimal strings")
    return number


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
            _decimal(execution["initial_cash"]),
            _decimal(execution["commission_bps"]),
            _decimal(execution["slippage_bps"]),
            _decimal(execution["stop_loss_fraction"])
            if execution["stop_loss_fraction"] is not None
            else None,
        ),
        date.fromisoformat(require_string(fields["split_on"])),
        fast,
        slow,
    )


def _baseline(
    source_run_id: UUID,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    calendar: MarketCalendar,
    descriptive: bool,
) -> tuple[CompletedRun, dict[str, object], SmaBacktestConfig]:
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


def _snapshot(snapshot: SnapshotManifest) -> dict[str, object]:
    return {
        "snapshot_id": str(snapshot.snapshot_id),
        "symbol": snapshot.symbol,
        "instrument_id": str(snapshot.instrument_id),
        "fingerprint": snapshot.fingerprint,
        "prices": asdict(snapshot.prices) if snapshot.prices else None,
    }


def _strings(value: object) -> list[str]:
    if not isinstance(value, list):
        raise ValueError("baseline requires a list of strings")
    return [require_string(item) for item in value]


def run_index_comparison(
    attempt_id: UUID,
    source_run_id: UUID,
    index_snapshot_id: UUID,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    *,
    calendar: MarketCalendar,
    descriptive: bool = False,
) -> CompletedRun:
    """Publish a gross index-price comparator without modifying strategy records or fills."""
    for identity in (attempt_id, source_run_id, index_snapshot_id):
        identifier(identity)
    context = Context(
        prec=28,
        rounding=ROUND_HALF_EVEN,
        Emin=-999999,
        Emax=999999,
        capitals=1,
        clamp=0,
        flags=[],
        traps=[InvalidOperation, DivisionByZero, Overflow, Underflow],
    )
    try:
        with localcontext(context):
            return _compare(
                attempt_id,
                source_run_id,
                index_snapshot_id,
                artifacts,
                repository,
                calendar=calendar,
                descriptive=descriptive,
            )
    except (DecimalException, OverflowError) as error:
        raise ValueError("index comparison exceeds supported decimal arithmetic range") from error


def _compare(
    attempt_id: UUID,
    source_run_id: UUID,
    index_snapshot_id: UUID,
    artifacts: ArtifactStore,
    repository: ResearchRepository,
    *,
    calendar: MarketCalendar,
    descriptive: bool,
) -> CompletedRun:
    source, baseline, config = _baseline(
        source_run_id, artifacts, repository, calendar, descriptive
    )
    stock = repository.get_snapshot(source.snapshot_ids[0])
    index = repository.get_snapshot(index_snapshot_id)
    if stock.snapshot_id == index.snapshot_id or stock.instrument_id == index.instrument_id:
        raise ValueError("stock and index require distinct identities")
    artifacts.read(index.capture)
    details = read_json(index.details_json.encode())
    if not isinstance(details, dict):
        raise ValueError("index snapshot details must be an object")
    baseline_periods = require_fields(baseline["periods"], {"full", "research", "out_of_sample"})
    periods: dict[str, object] = {}
    all_blocked: list[str] = []
    all_warnings = _strings(baseline["warnings"])
    any_executed = False
    for name in ("full", "research", "out_of_sample"):
        raw = baseline_periods[name]
        if not isinstance(raw, dict):
            raise ValueError("baseline period must be an object")
        start = date.fromisoformat(require_string(raw.get("start")))
        as_of = date.fromisoformat(require_string(raw.get("as_of")))
        if not calendar.coverage.contains(start) or not calendar.coverage.contains(as_of):
            raise CalendarCoverageError("comparison dates outside calendar coverage")
        if start > as_of or not calendar.sessions(start, as_of + timedelta(days=1)):
            raise ValueError("comparison period must contain scheduled sessions")
        inputs = load_price_research(
            index_snapshot_id,
            start,
            as_of,
            RetainedArtifacts(artifacts),
            repository,
            calendar=calendar,
            descriptive=descriptive,
        )
        blocked = _strings(raw.get("blocked_reasons")) + list(inputs.blocked)
        stock_quality = raw.get("source_quality")
        if not isinstance(stock_quality, dict):
            raise ValueError("baseline source quality must be an object")
        if (details.get("price_unit"), details.get("volume_unit")) != (
            "index-points",
            "provider-index-activity",
        ) or any(bar.volume_unit != "provider-index-activity" for bar in inputs.bars):
            blocked.append("requires_index_price_and_activity_units")
        if any(
            inputs.source_quality.get(field) != stock_quality.get(field)
            for field in ("currency", "basis", "timezone", "venue", "interval")
        ):
            blocked.append("incompatible_stock_index_semantics")
        strategy = raw.get("strategy")
        strategy_return = (
            _decimal(strategy["total_return"])
            if isinstance(strategy, dict) and strategy.get("total_return") is not None
            else None
        )
        if strategy_return is None:
            blocked.append("baseline_strategy_return_unavailable")
        measurement = None
        difference = None
        warnings = [*inputs.warnings, *_strings(raw.get("warnings"))]
        if not blocked:
            result = analyze_index_benchmark(
                {bar.session_date: bar for bar in inputs.bars},
                inputs.sessions,
                IndexBenchmarkConfig(start, as_of),
            )
            measurement = asdict(result)
            any_executed = True
            warnings.extend(result.warnings)
            if result.endpoint_return is None:
                blocked.append("index_endpoint_return_unavailable")
            elif strategy_return is not None:
                difference = strategy_return - result.endpoint_return
        all_blocked.extend(blocked)
        all_warnings.extend(warnings)
        periods[name] = {
            "start": start,
            "as_of": as_of,
            "index": measurement,
            "strategy_total_return": strategy_return,
            "strategy_minus_index_return": difference,
            "blocked_reasons": list(dict.fromkeys(blocked)),
            "calendar_coverage": inputs.coverage,
            "quality_diagnostics": [asdict(item) for item in inputs.diagnostics],
            "source_quality": inputs.source_quality,
            "warnings": list(dict.fromkeys(warnings)),
        }
    stages = ["QUESTION_VALIDATED", "SNAPSHOTS_LOADED", "DATA_QUALITY_CHECKED"]
    if any_executed:
        stages.extend(("ANALYSIS_EXECUTED", "HISTORICAL_EVALUATION_EXECUTED"))
    stages.extend(("EVIDENCE_ASSEMBLED", "RISK_REVIEWED", "CLOSED"))
    report = {
        "workflow": "strategy_index_price_comparison",
        "workflow_version": "1",
        "decimal_precision": 28,
        "mode": baseline["mode"],
        "snapshot_ids": [str(stock.snapshot_id), str(index.snapshot_id)],
        "source_run": source.to_dict(),
        "source_warnings": _strings(baseline["warnings"]),
        "stock_snapshot": _snapshot(stock),
        "index_snapshot": _snapshot(index),
        "parameters": asdict(config),
        "calendar": baseline["calendar"],
        "return_unit": "fraction",
        "cost_policy": "strategy_net_minus_gross_index_price_return",
        "periods": periods,
        "assessment": "BLOCKED_BY_DATA_QUALITY" if all_blocked else "INCONCLUSIVE",
        "analytical_state": "ANALYSIS_UNSAFE" if all_blocked else "INVESTIGATE",
        "blocked_reasons": list(dict.fromkeys(all_blocked)),
        "stages": stages,
        "warnings": list(
            dict.fromkeys(
                [
                    *all_warnings,
                    "strategy_net_minus_gross_index_does_not_equal_cost_matched_excess_return",
                    "index_comparison_does_not_change_strategy_trades",
                    "not_an_executable_index_investment_or_certified_total_return",
                    "not_a_recommendation_or_course_backtest_completion",
                ]
            )
        ),
        "skipped_stages": {
            "AI_EXPLANATION": "deterministic_slice",
            "HUMAN_REVIEW": "not_implemented",
        },
    }
    ref = retain_verified(canonical_json(report), artifacts)
    return repository.save_run(
        CompletedRun(uuid4(), attempt_id, (stock.snapshot_id, index.snapshot_id), ref)
    )
