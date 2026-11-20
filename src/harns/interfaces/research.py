"""Local composition for explicitly configured research persistence commands."""

import argparse
import json
import os
import sqlite3
from uuid import uuid4

import psycopg

from harns.analytics.catchup import CatchUpConfig
from harns.analytics.reversal import ReversalConfig
from harns.analytics.weekday import WeekdayConfig
from harns.application.price_demo import acquire_selected_price
from harns.application.quarantine import quarantine_snapshot
from harns.application.research import replay_run, run_catchup
from harns.application.reversal_research import run_reversal
from harns.application.snapshots import publish_acquisition
from harns.application.weekday_research import run_weekday
from harns.data.bist_calendar import bist_calendar
from harns.storage.artifacts import LocalArtifacts
from harns.storage.postgres import PostgresResearchStore
from harns.storage.sqlite_lifecycle import SQLiteLifecycleStore
from harns.storage.sqlite_research import SQLiteResearchStore


def run_command(arguments: argparse.Namespace) -> int:
    dsn = os.environ.get("HARNS_DATABASE_URL")
    database = getattr(arguments, "database", None)
    if database is None and not dsn:
        print(json.dumps({"error": "missing HARNS_DATABASE_URL"}))
        return 2
    try:
        repository = (
            SQLiteResearchStore(database)
            if database is not None
            else PostgresResearchStore(dsn or "")
        )
        if arguments.command == "storage-init":
            repository.migrate()
            print(
                json.dumps(
                    {"status": "initialized", "backend": "sqlite"}
                    if database is not None
                    else {"status": "initialized", "schema": "harns"}
                )
            )
            return 0
        if (
            arguments.command
            in {"harness-history", "inspect-scenario", "analyze-weekday", "inspect-weekday"}
            and not arguments.artifacts.is_dir()
        ):
            raise ValueError("existing lifecycle artifact directory required")
        artifacts = LocalArtifacts(arguments.artifacts)
        if arguments.command in {"analyze-weekday", "inspect-weekday"}:
            from harns.interfaces.weekday_analysis import run_analysis

            if database is not None:
                return run_analysis(
                    arguments, artifacts, repository, "", lifecycle=SQLiteLifecycleStore(database)
                )
            return run_analysis(arguments, artifacts, repository, dsn or "")
        if arguments.command in {"review-scenario", "inspect-scenario"}:
            from harns.interfaces.scenario_recipes import run_recipe

            if database is not None:
                return run_recipe(
                    arguments, artifacts, repository, "", lifecycle=SQLiteLifecycleStore(database)
                )
            return run_recipe(arguments, artifacts, repository, dsn or "")
        if arguments.command == "harness-history":
            from harns.interfaces.lifecycle import run_history

            if database is not None:
                return run_history(
                    arguments, artifacts, "", lifecycle=SQLiteLifecycleStore(database)
                )
            return run_history(arguments, artifacts, dsn or "")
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
            from harns.application.portfolio_research import run_portfolio

            run = run_portfolio(
                arguments.attempt_id or uuid4(),
                tuple(arguments.source_run),
                artifacts,
                repository,
                calendar=bist_calendar(),
                descriptive=arguments.descriptive,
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
    except (ValueError, KeyError, OSError, sqlite3.Error, psycopg.Error) as error:
        # Database/SDK exception strings can include connection credentials or source text.
        print(json.dumps({"error": "storage_operation_failed", "category": type(error).__name__}))
        return 2
