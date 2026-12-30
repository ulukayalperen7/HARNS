"""Compose research commands with the local SQLite workspace."""

import argparse
import json
import sqlite3
from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

from harns.analytics.catchup import CatchUpConfig
from harns.analytics.reversal import ReversalConfig
from harns.analytics.weekday import WeekdayConfig
from harns.application.price_demo import acquire_selected_price
from harns.application.quarantine import quarantine_snapshot
from harns.application.research import replay_run, run_catchup
from harns.application.reversal_research import run_reversal
from harns.application.snapshots import publish_acquisition
from harns.application.weekday_research import run_weekday
from harns.config import default_workspace
from harns.data.bist_calendar import bist_calendar
from harns.data.market_reference import MAX_REGISTRY_BYTES
from harns.storage.artifacts import LocalArtifacts
from harns.storage.sqlite_lifecycle import SQLiteLifecycleStore
from harns.storage.sqlite_market_registry import SQLiteMarketRegistry
from harns.storage.sqlite_research import SQLiteResearchStore


def run_command(arguments: argparse.Namespace) -> int:
    try:
        selected = arguments.database
        database = default_workspace() / "harns.sqlite" if selected is None else selected
        repository = SQLiteResearchStore(database)
        if arguments.command == "storage-init":
            if selected is None:
                database.parent.mkdir(parents=True, exist_ok=True)
            repository.migrate()
            print(json.dumps({"status": "initialized", "backend": "sqlite"}))
            return 0
        if arguments.command == "capture" and not repository.path.is_file():
            raise sqlite3.OperationalError("local workspace has not been initialized")
        artifact_path = arguments.artifacts
        if artifact_path is None:
            artifact_path = database.expanduser().absolute().parent / "artifacts"
        if (
            arguments.command
            in {
                "harness-history",
                "inspect-scenario",
                "analyze-weekday",
                "inspect-weekday",
                "analyze-catch-up",
                "inspect-catch-up",
                "analyze-disclosure-reaction",
                "inspect-disclosure-reaction",
                "analyze-fx-stock",
                "inspect-fx-stock",
                "select-weekday-evidence",
                "inspect-weekday-evidence",
                "verify-weekday-claims",
                "commit-study-evidence",
                "inspect-study-evidence",
                "verify-study-claims",
                "interpret-study-evidence",
                "inspect-study-interpretation",
                "replay",
                "market-window",
                "replay-market-window",
                "report-package",
            }
            and not artifact_path.is_dir()
        ):
            raise ValueError("existing artifact directory required")
        artifacts = LocalArtifacts(artifact_path)
        if arguments.command == "import-listing-updates":
            if not arguments.authorized or not repository.path.is_file():
                raise ValueError(
                    "A local initialized workspace and authorized export are required."
                )
            repository.migrate()
            with arguments.input.open("rb") as stream:
                raw = stream.read(MAX_REGISTRY_BYTES + 1)
            changed = SQLiteMarketRegistry(database).sync_export(
                raw,
                source=arguments.source,
                source_date=arguments.source_date,
                now=datetime.now(UTC),
                artifacts=artifacts,
            )
            print(json.dumps({"changed": changed}))
            return 0
        if arguments.command in {"analyze-weekday", "inspect-weekday"}:
            from harns.interfaces.weekday_analysis import run_analysis

            return run_analysis(arguments, artifacts, repository, SQLiteLifecycleStore(database))
        if arguments.command in {"analyze-catch-up", "inspect-catch-up"}:
            from harns.interfaces.catchup_analysis import run_analysis as run_catchup_analysis

            return run_catchup_analysis(arguments, artifacts, repository)
        if arguments.command in {
            "analyze-disclosure-reaction",
            "inspect-disclosure-reaction",
            "analyze-fx-stock",
            "inspect-fx-stock",
        }:
            from harns.interfaces.durable_analysis import run_analysis as run_durable_analysis

            _, kind = arguments.command.split("-", 1)
            return run_durable_analysis(arguments, artifacts, repository, kind=kind)
        if arguments.command in {"review-scenario", "inspect-scenario"}:
            from harns.interfaces.scenario_recipes import run_recipe

            return run_recipe(arguments, artifacts, repository, SQLiteLifecycleStore(database))
        if arguments.command in {
            "select-scenario-evidence",
            "inspect-scenario-evidence",
            "verify-scenario-claims",
        }:
            from harns.interfaces.scenario_evidence import run_scenario_evidence

            return run_scenario_evidence(arguments, artifacts, repository)
        if arguments.command in {
            "select-weekday-evidence",
            "inspect-weekday-evidence",
            "verify-weekday-claims",
        }:
            from harns.interfaces.weekday_evidence import run_weekday_evidence

            return run_weekday_evidence(arguments, artifacts, repository)
        if arguments.command in {
            "commit-study-evidence",
            "inspect-study-evidence",
            "verify-study-claims",
            "interpret-study-evidence",
            "inspect-study-interpretation",
        }:
            from harns.interfaces.study_evidence import run_evidence

            return run_evidence(arguments, artifacts, repository)
        if arguments.command == "harness-history":
            from harns.interfaces.lifecycle import run_history

            return run_history(arguments, artifacts, SQLiteLifecycleStore(database))
        if arguments.command == "report-package":
            from harns.interfaces.report_package import run_package

            return run_package(arguments, artifacts, repository)
        if arguments.command == "backtest-macro":
            from harns.interfaces.macro_strategy import run_macro

            return run_macro(arguments, artifacts, repository)
        if arguments.command == "backtest-fundamental":
            from harns.interfaces.fundamental import run_fundamental

            return run_fundamental(arguments, artifacts, repository)
        if arguments.command == "backtest-sector":
            from harns.interfaces.sector import run_sector

            return run_sector(arguments, artifacts, repository)
        if arguments.command == "index-comparison":
            from harns.interfaces.index import run_comparison

            return run_comparison(arguments, artifacts, repository)
        if arguments.command == "backtest-sma":
            from harns.interfaces.backtest import run_backtest

            return run_backtest(arguments, artifacts, repository)
        if arguments.command == "indicators":
            from harns.interfaces.indicators import run_indicators

            return run_indicators(arguments, artifacts, repository)
        if arguments.command == "fx-stock-relationship":
            from harns.interfaces.fx_stock import run_relationship

            return run_relationship(arguments, artifacts, repository)
        if arguments.command == "disclosure-reaction":
            from harns.interfaces.disclosure_research import run_reaction

            return run_reaction(arguments, artifacts, repository)
        if arguments.command == "quarantine":
            manifest = quarantine_snapshot(
                arguments.snapshot_id,
                arguments.attempt_id or uuid4(),
                artifacts,
                repository,
                calendar=bist_calendar(),
            )
            print(json.dumps(manifest.to_dict()))
            return 0
        if arguments.command == "capture":
            _, result = acquire_selected_price(
                arguments.symbol,
                arguments.start,
                arguments.end,
                arguments.index,
                calendar=bist_calendar(),
            )
            manifest = publish_acquisition(uuid4(), result, artifacts, repository)
            print(json.dumps(manifest.to_dict()))
            return 0 if manifest.prices is not None else 1
        if arguments.command in {"market-window", "replay-market-window"}:
            from harns.application.market_window import measure_market_window, replay_market_window
            from harns.application.verification import read_json

            if arguments.command == "market-window":
                with arguments.request.open("rb") as stream:
                    payload = stream.read(4097)
                if len(payload) > 4096:
                    raise ValueError("market window JSON request exceeds size limit")
                report = measure_market_window(
                    read_json(payload), artifacts, repository, bist_calendar()
                )
            else:
                report = replay_market_window(arguments.run_id, artifacts, repository)
            print(json.dumps(report))
            return 1 if report["blocked"] else 0
        if arguments.command == "replay":
            print(json.dumps(replay_run(arguments.run_id, artifacts, repository)))
            return 0
        if arguments.command == "strategy-metrics":
            from harns.analytics.performance import PerformanceConfig
            from harns.application.performance_research import run_performance

            run = run_performance(
                arguments.attempt_id or uuid4(),
                arguments.source_run,
                PerformanceConfig(arguments.sessions_per_year, arguments.risk_free_per_session),
                artifacts,
                repository,
                calendar=bist_calendar(),
                descriptive=arguments.descriptive,
            )
            report = replay_run(run.run_id, artifacts, repository)
            print(json.dumps({"run_id": str(run.run_id), "report": report}))
            return 1 if report["analytical_state"] == "ANALYSIS_UNSAFE" else 0
        if arguments.command == "strategy-portfolio":
            from harns.analytics.order_risk import SharedOrderRiskPolicy
            from harns.analytics.portfolio import PortfolioRiskPolicy
            from harns.application.portfolio_research import run_portfolio

            limits = (
                arguments.max_closing_positions,
                arguments.max_invested_fraction,
                arguments.max_position_fraction,
                arguments.max_drawdown_fraction,
            )

            positions = arguments.shared_max_positions
            fraction = arguments.shared_max_position_fraction
            shared = None
            if arguments.shared_order_quantity is not None:
                shared = SharedOrderRiskPolicy(
                    len(arguments.source_run) if positions is None else positions,
                    Decimal(1) if fraction is None else fraction,
                    arguments.shared_partial_fills,
                )
            elif positions is not None or fraction is not None or arguments.shared_partial_fills:
                raise ValueError("shared portfolio options require --shared-order-quantity")
            run = run_portfolio(
                arguments.attempt_id or uuid4(),
                tuple(arguments.source_run),
                artifacts,
                repository,
                calendar=bist_calendar(),
                descriptive=arguments.descriptive,
                include_holdings=arguments.include_holdings,
                shared_order_quantity=arguments.shared_order_quantity,
                shared_policy=shared,
                risk_policy=(
                    PortfolioRiskPolicy(*limits) if any(v is not None for v in limits) else None
                ),
            )
            report = replay_run(run.run_id, artifacts, repository)
            print(json.dumps({"run_id": str(run.run_id), "report": report}))
            return 1 if report["analytical_state"] == "ANALYSIS_UNSAFE" else 0
        if arguments.command == "strategy-market-regimes":
            from harns.analytics.market_regimes import MarketRegimeConfig
            from harns.application.market_regimes import run_market_regimes

            run = run_market_regimes(
                arguments.attempt_id or uuid4(),
                arguments.source_run,
                arguments.index_snapshot,
                MarketRegimeConfig(
                    arguments.lookback,
                    arguments.trend_band,
                    arguments.high_volatility,
                    arguments.sessions_per_year,
                ),
                artifacts,
                repository,
                calendar=bist_calendar(),
                descriptive=arguments.descriptive,
            )
            report = replay_run(run.run_id, artifacts, repository)
            print(json.dumps({"run_id": str(run.run_id), "report": report}))
            return 1 if report["analytical_state"] == "ANALYSIS_UNSAFE" else 0
        if arguments.command == "strategy-stability":
            from harns.analytics.stability import StabilityConfig
            from harns.application.stability_research import run_stability

            run = run_stability(
                arguments.attempt_id or uuid4(),
                arguments.source_run,
                StabilityConfig(arguments.max_lag, arguments.lookback),
                artifacts,
                repository,
                calendar=bist_calendar(),
                descriptive=arguments.descriptive,
            )
            report = replay_run(run.run_id, artifacts, repository)
            print(json.dumps({"run_id": str(run.run_id), "report": report}))
            return 1 if report["analytical_state"] == "ANALYSIS_UNSAFE" else 0
        if arguments.command == "technical-events":
            from harns.analytics.technical_events import TechnicalEventConfig
            from harns.application.technical_event_research import run_technical_events

            technical_config = TechnicalEventConfig(
                arguments.start,
                arguments.split,
                arguments.as_of,
                horizons=tuple(arguments.horizons),
                high_volume_ratio=arguments.high_volume_ratio,
                min_sample=arguments.min_sample,
                persistence=arguments.persistence,
            )
            run = run_technical_events(
                arguments.attempt_id or uuid4(),
                arguments.snapshot,
                technical_config,
                artifacts,
                repository,
                calendar=bist_calendar(),
                descriptive=arguments.descriptive,
            )
            report = replay_run(run.run_id, artifacts, repository)
            print(json.dumps({"run_id": str(run.run_id), "report": report}))
            return 1 if report["analytical_state"] == "ANALYSIS_UNSAFE" else 0
        if arguments.command == "reversal":
            reversal_config = ReversalConfig(
                arguments.start,
                arguments.as_of,
                horizons=tuple(arguments.horizons),
                high_volume_ratio=arguments.high_volume_ratio,
                min_sample=arguments.min_sample,
            )
            run = run_reversal(
                arguments.attempt_id or uuid4(),
                arguments.snapshot,
                reversal_config,
                artifacts,
                repository,
                calendar=bist_calendar(),
                descriptive=arguments.descriptive,
            )
            report = replay_run(run.run_id, artifacts, repository)
            print(json.dumps({"run_id": str(run.run_id), "report": report}))
            return 1 if report["analytical_state"] == "ANALYSIS_UNSAFE" else 0
        if arguments.command == "weekday":
            weekday_config = WeekdayConfig(
                arguments.start, arguments.split, arguments.as_of, arguments.per_side_cost_bps
            )
            run = run_weekday(
                arguments.attempt_id or uuid4(),
                arguments.snapshot,
                weekday_config,
                artifacts,
                repository,
                calendar=bist_calendar(),
                descriptive=arguments.descriptive,
            )
            report = replay_run(run.run_id, artifacts, repository)
            print(json.dumps({"run_id": str(run.run_id), "report": report}))
            return 1 if report["analytical_state"] == "ANALYSIS_UNSAFE" else 0
        config = CatchUpConfig(
            arguments.start,
            arguments.as_of,
            arguments.lookback,
            tuple(arguments.horizons),
            arguments.threshold,
            reference=arguments.reference,
        )
        run = run_catchup(
            arguments.attempt_id or uuid4(),
            tuple(arguments.snapshot),
            config,
            artifacts,
            repository,
            calendar=bist_calendar(),
            descriptive=arguments.descriptive,
            split=arguments.split,
        )
        report = replay_run(run.run_id, artifacts, repository)
        print(json.dumps({"run_id": str(run.run_id), "report": report}))
        return 1 if report["analytical_state"] == "ANALYSIS_UNSAFE" else 0
    except (ValueError, KeyError, OSError, sqlite3.Error) as error:
        # Exception strings can include local paths or source text.
        print(json.dumps({"error": "storage_operation_failed", "category": type(error).__name__}))
        return 2
