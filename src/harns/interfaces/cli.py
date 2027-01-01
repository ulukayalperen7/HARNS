"""Minimal application composition and command-line smoke check."""

import argparse
import json
import logging
from collections.abc import Sequence
from datetime import date, datetime, time
from decimal import Decimal, DecimalException
from importlib.metadata import version
from pathlib import Path
from uuid import UUID

from harns.application.reference_demo import run_reference_demo
from harns.config import ConfigurationError, LogLevel, load_settings
from harns.logging import configure_logging


def _media_duration(value: str) -> Decimal:
    try:
        result = Decimal(value)
    except DecimalException as error:
        raise argparse.ArgumentTypeError(
            "media duration must be positive finite decimal seconds"
        ) from error
    if not result.is_finite() or result <= 0:
        raise argparse.ArgumentTypeError("media duration must be positive finite decimal seconds")
    return result


def _finite_decimal(value: str) -> Decimal:
    try:
        result = Decimal(value)
    except DecimalException as error:
        raise argparse.ArgumentTypeError("finite decimal required") from error
    if not result.is_finite():
        raise argparse.ArgumentTypeError("finite decimal required")
    return result


def _workspace_artifacts(command: argparse.ArgumentParser) -> None:
    command.add_argument(
        "--artifacts", type=Path, help="Artifact directory beside the database by default"
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="harns", description="HARNS research platform")
    parser.add_argument("--version", action="version", version=f"%(prog)s {version('harns')}")
    parser.add_argument(
        "--database", type=Path, help="Select a SQLite file (defaults to the HARNS workspace)"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser(
        "smoke", help="Validate local application startup without external services"
    )
    commands.add_parser(
        "reference-demo", help="Exercise instrument and universe rules with synthetic data"
    )
    readiness = commands.add_parser(
        "context-readiness", help="Inspect retained source coverage without granting approval"
    )
    readiness.add_argument("--selection-ref", type=Path, required=True)
    readiness.add_argument("--artifacts", type=Path, required=True)
    admission = commands.add_parser(
        "audit-context", help="Reproduce retained context and check evidence admission gates"
    )
    admission.add_argument("--selection-ref", type=Path, required=True)
    admission.add_argument("--artifacts", type=Path, required=True)
    fx_stock = commands.add_parser(
        "fx-stock-relationship",
        help="Store descriptive paired FX/stock returns from pinned evidence",
    )
    fx_stock.add_argument("--snapshot", type=UUID, required=True)
    fx_stock.add_argument("--macro-report", type=Path, required=True)
    fx_stock.add_argument("--start", type=date.fromisoformat, required=True)
    fx_stock.add_argument("--as-of", type=datetime.fromisoformat, required=True)
    fx_stock.add_argument("--currency", choices=("USD", "EUR"), default="USD")
    fx_stock.add_argument("--minimum-pairs", type=int, default=20)
    fx_stock.add_argument("--descriptive", action="store_true")
    fx_stock.add_argument("--assumed-full-close-time", type=time.fromisoformat)
    fx_stock.add_argument("--assumed-half-close-time", type=time.fromisoformat)
    fx_stock.add_argument("--attempt-id", type=UUID)
    _workspace_artifacts(fx_stock)
    indicators = commands.add_parser(
        "indicators", help="Store a pinned daily technical indicator study"
    )
    indicators.add_argument("--snapshot", type=UUID, required=True)
    indicators.add_argument("--start", type=date.fromisoformat, required=True)
    indicators.add_argument("--as-of", type=date.fromisoformat, required=True)
    indicators.add_argument("--descriptive", action="store_true")
    indicators.add_argument("--attempt-id", type=UUID)
    _workspace_artifacts(indicators)
    backtest = commands.add_parser(
        "backtest-sma", help="Store a declared next-open SMA strategy evaluation"
    )
    backtest.add_argument("--snapshot", type=UUID, required=True)
    backtest.add_argument("--start", type=date.fromisoformat, required=True)
    backtest.add_argument("--split", type=date.fromisoformat, required=True)
    backtest.add_argument("--as-of", type=date.fromisoformat, required=True)
    backtest.add_argument("--fast", type=int, required=True)
    backtest.add_argument("--slow", type=int, required=True)
    backtest.add_argument("--initial-cash", type=_finite_decimal, required=True)
    backtest.add_argument("--commission-bps", type=_finite_decimal, required=True)
    backtest.add_argument("--slippage-bps", type=_finite_decimal, required=True)
    backtest.add_argument("--stop-loss-fraction", type=_finite_decimal)
    backtest.add_argument("--descriptive", action="store_true")
    backtest.add_argument("--attempt-id", type=UUID)
    _workspace_artifacts(backtest)
    cohort = commands.add_parser(
        "course-cohort", help="Freeze the declared reference study selection"
    )
    cohort.add_argument("--start", type=date.fromisoformat, required=True)
    cohort.add_argument("--as-of", type=date.fromisoformat, required=True)
    cohort.add_argument("--frozen-at", type=datetime.fromisoformat, required=True)
    cohort.add_argument("--symbol")
    cohort.add_argument("--artifacts", type=Path, required=True)
    comparison = commands.add_parser(
        "index-comparison", help="Compare a retained SMA evaluation with explicit index prices"
    )
    comparison.add_argument("--source-run", type=UUID, required=True)
    comparison.add_argument("--index-snapshot", type=UUID, required=True)
    comparison.add_argument("--descriptive", action="store_true")
    comparison.add_argument("--attempt-id", type=UUID)
    _workspace_artifacts(comparison)
    macro_strategy = commands.add_parser(
        "backtest-macro", help="Derive decision-bound macro Strategy D from a retained C run"
    )
    macro_strategy.add_argument("--source-run", type=UUID, required=True)
    macro_strategy.add_argument("--bundle-index", type=Path, required=True)
    macro_strategy.add_argument("--max-fx-spread-fraction", type=_finite_decimal, required=True)
    macro_strategy.add_argument("--max-cbrt-percent", type=_finite_decimal, required=True)
    macro_strategy.add_argument("--max-fed-upper-percent", type=_finite_decimal, required=True)
    macro_strategy.add_argument("--max-cpi-yoy-percent", type=_finite_decimal, required=True)
    macro_strategy.add_argument("--descriptive", action="store_true")
    macro_strategy.add_argument("--attempt-id", type=UUID)
    _workspace_artifacts(macro_strategy)
    fundamental = commands.add_parser(
        "backtest-fundamental", help="Derive temporal fundamental Strategy C from a retained B run"
    )
    fundamental.add_argument("--source-run", type=UUID, required=True)
    fundamental.add_argument("--issuer-ref", required=True)
    fundamental.add_argument("--scope", required=True)
    fundamental.add_argument("--currency", required=True)
    fundamental.add_argument(
        "--margin-period-basis",
        choices=("quarter", "year_to_date", "annual", "trailing_twelve_months"),
        required=True,
    )
    fundamental.add_argument("--minimum-margin-change", type=_finite_decimal, required=True)
    fundamental.add_argument("--maximum-leverage-change", type=_finite_decimal, required=True)
    fundamental.add_argument("--max-statement-age-days", type=int, required=True)
    fundamental.add_argument(
        "--issuer-release",
        nargs=3,
        action="append",
        default=[],
        metavar=("ID", "ASSUMED_AT_OR_UNKNOWN", "MANIFEST"),
    )
    fundamental.add_argument("--assumed-full-close-time", type=time.fromisoformat)
    fundamental.add_argument("--assumed-half-close-time", type=time.fromisoformat)
    fundamental.add_argument("--descriptive", action="store_true")
    fundamental.add_argument("--attempt-id", type=UUID)
    _workspace_artifacts(fundamental)
    sector = commands.add_parser(
        "backtest-sector", help="Derive course-peer Strategy B from a retained SMA run"
    )
    sector.add_argument("--source-run", type=UUID, required=True)
    sector.add_argument("--cohort-ref", type=Path, required=True)
    sector.add_argument("--target-code", required=True)
    sector.add_argument("--peer", action="append", default=[])
    sector.add_argument("--lookback", type=int, required=True)
    sector.add_argument("--minimum-lag", type=_finite_decimal, required=True)
    sector.add_argument("--descriptive", action="store_true")
    sector.add_argument("--attempt-id", type=UUID)
    _workspace_artifacts(sector)
    prices = commands.add_parser("prices", help="Acquire and validate daily Yahoo history")
    prices.add_argument("symbol")
    prices.add_argument("--start", type=date.fromisoformat, required=True)
    prices.add_argument("--end", type=date.fromisoformat, required=True)
    prices.add_argument("--index", action="store_true")
    calendar = commands.add_parser("calendar", help="Inspect scheduled BIST sessions for 2024–2026")
    calendar.add_argument("--start", type=date.fromisoformat, required=True)
    calendar.add_argument("--end", type=date.fromisoformat, required=True)
    commands.add_parser("storage-init", help="Initialize the selected research metadata database")
    listing_update = commands.add_parser(
        "import-listing-updates", help="Synchronize an authorized BIST listing export"
    )
    listing_update.add_argument("--input", type=Path, required=True)
    listing_update.add_argument("--source", required=True, help="Exchange or licensed publication")
    listing_update.add_argument("--source-date", type=date.fromisoformat, required=True)
    listing_update.add_argument("--authorized", action="store_true", required=True)
    _workspace_artifacts(listing_update)
    capture = commands.add_parser("capture", help="Persist a selected daily price acquisition")
    capture.add_argument("symbol")
    capture.add_argument("--start", type=date.fromisoformat, required=True)
    capture.add_argument("--end", type=date.fromisoformat, required=True)
    capture.add_argument("--index", action="store_true")
    _workspace_artifacts(capture)
    quarantine = commands.add_parser(
        "quarantine", help="Explicitly exclude archived null-OHLC rows"
    )
    quarantine.add_argument("snapshot_id", type=UUID)
    quarantine.add_argument("--attempt-id", type=UUID)
    _workspace_artifacts(quarantine)
    catchup = commands.add_parser("catch-up", help="Run a pinned price-only catch-up event study")
    catchup.add_argument("--snapshot", type=UUID, action="append", required=True)
    catchup.add_argument("--start", type=date.fromisoformat, required=True)
    catchup.add_argument("--as-of", type=date.fromisoformat, required=True)
    catchup.add_argument("--split", type=date.fromisoformat)
    catchup.add_argument("--lookback", type=int, default=20)
    catchup.add_argument("--horizons", type=int, nargs="+", default=[5, 10, 20])
    catchup.add_argument("--threshold", type=Decimal, default=Decimal("0.05"))
    catchup.add_argument(
        "--reference",
        choices=("other_peers", "selected_group"),
        default="other_peers",
        help="Median of other peers or all selected stocks including the target",
    )
    catchup.add_argument("--descriptive", action="store_true")
    catchup.add_argument("--attempt-id", type=UUID)
    _workspace_artifacts(catchup)
    analyze_catchup = commands.add_parser(
        "analyze-catch-up", help="Start a durable multi-source catch-up study"
    )
    analyze_catchup.add_argument("--snapshot", type=UUID, action="append", required=True)
    analyze_catchup.add_argument("--start", type=date.fromisoformat, required=True)
    analyze_catchup.add_argument("--as-of", type=date.fromisoformat, required=True)
    analyze_catchup.add_argument("--split", type=date.fromisoformat)
    analyze_catchup.add_argument("--threshold", type=Decimal, default=Decimal("0.05"))
    analyze_catchup.add_argument(
        "--reference", choices=("selected_group", "other_peers"), required=True
    )
    analyze_catchup.add_argument("--descriptive", action="store_true")
    analyze_catchup.add_argument(
        "--attempt-id", type=UUID, help="Reuse this submission UUID to retry unchanged inputs"
    )
    analyze_catchup.add_argument("--output", type=Path)
    _workspace_artifacts(analyze_catchup)
    inspect_catchup = commands.add_parser(
        "inspect-catch-up", help="Verify a retained multi-source catch-up study"
    )
    inspect_catchup.add_argument("--run-id", type=UUID, required=True)
    inspect_catchup.add_argument("--output", type=Path)
    _workspace_artifacts(inspect_catchup)
    analyze_disclosure = commands.add_parser(
        "analyze-disclosure-reaction", help="Start a durable disclosure reaction study"
    )
    analyze_disclosure.add_argument("--request", type=Path, required=True)
    analyze_disclosure.add_argument("--attempt-id", type=UUID)
    analyze_disclosure.add_argument("--output", type=Path)
    _workspace_artifacts(analyze_disclosure)
    inspect_disclosure = commands.add_parser(
        "inspect-disclosure-reaction", help="Verify a retained disclosure reaction study"
    )
    inspect_disclosure.add_argument("--run-id", type=UUID, required=True)
    inspect_disclosure.add_argument("--output", type=Path)
    inspect_disclosure.add_argument(
        "--overlap-sensitivity", action="store_true", help="Compare overlapping return windows"
    )
    _workspace_artifacts(inspect_disclosure)
    analyze_fx = commands.add_parser("analyze-fx-stock", help="Start a durable stock and FX study")
    analyze_fx.add_argument("--request", type=Path, required=True)
    analyze_fx.add_argument("--attempt-id", type=UUID)
    analyze_fx.add_argument("--output", type=Path)
    _workspace_artifacts(analyze_fx)
    episode = commands.add_parser(
        "replay-study-episode", help="Replay a closed study episode visible at an explicit cutoff"
    )
    episode.add_argument("--run-id", type=UUID, required=True)
    episode.add_argument("--as-of", type=datetime.fromisoformat, required=True)
    episode.add_argument("--memory", choices=("temporal", "episodic", "procedural"))
    _workspace_artifacts(episode)
    episode_list = commands.add_parser(
        "list-study-episodes", help="List verified closed study episodes visible at a cutoff"
    )
    episode_list.add_argument("--as-of", type=datetime.fromisoformat, required=True)
    episode_list.add_argument("--limit", type=int, default=10)
    episode_list.add_argument("--offset", type=int, default=0)
    episode_list.add_argument("--closed-since", type=datetime.fromisoformat)
    episode_list.add_argument("--symbol")
    episode_list.add_argument("--policy", help="Registered lifecycle policy name")
    _workspace_artifacts(episode_list)

    inspect_fx = commands.add_parser(
        "inspect-fx-stock", help="Verify a retained stock and FX study"
    )
    inspect_fx.add_argument("--run-id", type=UUID, required=True)
    inspect_fx.add_argument("--output", type=Path)
    _workspace_artifacts(inspect_fx)
    for command in (
        "select-scenario-evidence",
        "inspect-scenario-evidence",
        "verify-scenario-claims",
    ):
        evidence = commands.add_parser(
            command, help="Retain or verify complete descriptive scenario evidence"
        )
        evidence.add_argument("--run-id", type=UUID, required=True)
        evidence.add_argument(
            "--kind", choices=("technical-events", "catch-up", "disclosure-reaction"), required=True
        )
        evidence.add_argument("--family")
        evidence.add_argument("--cohort")
        evidence.add_argument("--horizon", type=int)
        if command == "verify-scenario-claims":
            evidence.add_argument("--proposal", type=Path, required=True)
        _workspace_artifacts(evidence)
    for command in ("select-weekday-evidence", "inspect-weekday-evidence", "verify-weekday-claims"):
        evidence = commands.add_parser(command, help="Select or verify retained weekday evidence")
        evidence.add_argument("--run-id", type=UUID, required=True)
        if command == "verify-weekday-claims":
            evidence.add_argument("--proposal", type=Path, required=True)
        _workspace_artifacts(evidence)
    for command, help_text in (
        ("commit-study-evidence", "Commit the registered evidence for a verified study"),
        ("inspect-study-evidence", "Verify and display committed study evidence"),
        ("verify-study-claims", "Check a structured claim proposal against committed evidence"),
        ("interpret-study-evidence", "Generate and verify a local study interpretation"),
        ("inspect-study-interpretation", "Replay a retained study interpretation without a model"),
    ):
        evidence = commands.add_parser(command, help=help_text)
        evidence.add_argument("--run-id", type=UUID, required=True)
        if command == "verify-study-claims":
            evidence.add_argument("--proposal", type=Path, required=True)
        if command in {"interpret-study-evidence", "inspect-study-interpretation"}:
            evidence.add_argument(
                "--attempt-id", type=UUID, required=command == "inspect-study-interpretation"
            )
        _workspace_artifacts(evidence)
    weekday = commands.add_parser("weekday", help="Run a pinned weekday pattern event study")
    weekday.add_argument("--snapshot", type=UUID, required=True)
    weekday.add_argument("--start", type=date.fromisoformat, required=True)
    weekday.add_argument("--split", type=date.fromisoformat, required=True)
    weekday.add_argument("--as-of", type=date.fromisoformat, required=True)
    weekday.add_argument("--per-side-cost-bps", type=Decimal, required=True)
    weekday.add_argument("--descriptive", action="store_true")
    weekday.add_argument("--attempt-id", type=UUID)
    _workspace_artifacts(weekday)
    technical = commands.add_parser(
        "technical-events", help="Run a causal multi-family technical study with separate samples"
    )
    technical.add_argument("--snapshot", type=UUID, required=True)
    technical.add_argument("--start", type=date.fromisoformat, required=True)
    technical.add_argument("--split", type=date.fromisoformat, required=True)
    technical.add_argument("--as-of", type=date.fromisoformat, required=True)
    technical.add_argument("--horizons", type=int, nargs="+", default=[1, 3, 5, 10])
    technical.add_argument("--high-volume-ratio", type=_finite_decimal, default=Decimal("1.5"))
    technical.add_argument("--min-sample", type=int, default=20)
    technical.add_argument("--persistence", type=int, default=3)
    technical.add_argument("--descriptive", action="store_true")
    technical.add_argument("--attempt-id", type=UUID)
    _workspace_artifacts(technical)
    history = commands.add_parser(
        "harness-history", help="Inspect a verified durable lifecycle journal"
    )
    history.add_argument("--run-id", type=UUID, required=True)
    _workspace_artifacts(history)
    scenario = commands.add_parser(
        "review-scenario", help="Verify a retained financial study through a registered recipe"
    )
    scenario.add_argument(
        "--scenario",
        choices=("catch-up", "weekday", "technical-events", "disclosure-reaction", "fx-stock"),
        required=True,
    )
    scenario.add_argument("--source-run", type=UUID, required=True)
    scenario.add_argument("--as-of", required=True)
    scenario.add_argument("--descriptive", action="store_true")
    scenario.add_argument("--attempt-id", type=UUID)
    _workspace_artifacts(scenario)
    inspect = commands.add_parser(
        "inspect-scenario", help="Verify a retained scenario review without lifecycle writes"
    )
    inspect.add_argument("--run-id", type=UUID, required=True)
    _workspace_artifacts(inspect)
    analysis = commands.add_parser(
        "analyze-weekday", help="Start a controlled weekday analysis and export a local report"
    )
    analysis.add_argument("--snapshot", type=UUID, required=True)
    analysis.add_argument("--start", type=date.fromisoformat, required=True)
    analysis.add_argument("--split", type=date.fromisoformat, required=True)
    analysis.add_argument("--as-of", type=date.fromisoformat, required=True)
    analysis.add_argument("--per-side-cost-bps", type=_finite_decimal, required=True)
    analysis.add_argument("--descriptive", action="store_true")
    analysis.add_argument("--attempt-id", type=UUID, required=True)
    _workspace_artifacts(analysis)
    analysis.add_argument("--output", type=Path, help="Create a standalone HTML report")
    inspection = commands.add_parser(
        "inspect-weekday", help="Verify a controlled weekday analysis and export its report"
    )
    inspection.add_argument("--run-id", type=UUID, required=True)
    _workspace_artifacts(inspection)
    inspection.add_argument("--output", type=Path)
    metrics = commands.add_parser(
        "strategy-metrics", help="Measure reproduced A-D ledgers under explicit risk conventions"
    )
    metrics.add_argument("--source-run", type=UUID, required=True)
    metrics.add_argument("--sessions-per-year", type=int, required=True)
    metrics.add_argument("--risk-free-per-session", type=_finite_decimal)
    metrics.add_argument("--descriptive", action="store_true")
    metrics.add_argument("--attempt-id", type=UUID)
    _workspace_artifacts(metrics)
    portfolio = commands.add_parser(
        "strategy-portfolio", help="Sum verified equal-capital single-stock sleeves"
    )
    portfolio.add_argument("--source-run", type=UUID, action="append", required=True)
    portfolio.add_argument("--descriptive", action="store_true")
    portfolio.add_argument("--attempt-id", type=UUID)
    portfolio.add_argument("--include-holdings", action="store_true")
    portfolio.add_argument("--max-closing-positions", type=int)
    portfolio.add_argument("--max-invested-fraction", type=_finite_decimal)
    portfolio.add_argument("--max-position-fraction", type=_finite_decimal)
    portfolio.add_argument("--max-drawdown-fraction", type=_finite_decimal)
    portfolio.add_argument("--shared-order-quantity", type=int)
    portfolio.add_argument("--shared-max-positions", type=int)
    portfolio.add_argument("--shared-max-position-fraction", type=_finite_decimal)
    portfolio.add_argument("--shared-partial-fills", action="store_true")
    _workspace_artifacts(portfolio)
    stability = commands.add_parser(
        "strategy-stability", help="Diagnose reproduced daily returns under explicit lag/lookback"
    )
    stability.add_argument("--source-run", type=UUID, required=True)
    stability.add_argument("--max-lag", type=int, required=True)
    stability.add_argument("--lookback", type=int, required=True)
    stability.add_argument("--descriptive", action="store_true")
    stability.add_argument("--attempt-id", type=UUID)
    _workspace_artifacts(stability)
    regimes = commands.add_parser(
        "strategy-market-regimes", help="Compare reproduced returns under prior index conditions"
    )
    regimes.add_argument("--source-run", type=UUID, required=True)
    regimes.add_argument("--index-snapshot", type=UUID, required=True)
    regimes.add_argument("--lookback", type=int, required=True)
    regimes.add_argument("--trend-band", type=_finite_decimal, required=True)
    regimes.add_argument("--high-volatility", type=_finite_decimal, required=True)
    regimes.add_argument("--sessions-per-year", type=int, required=True)
    regimes.add_argument("--descriptive", action="store_true")
    regimes.add_argument("--attempt-id", type=UUID)
    _workspace_artifacts(regimes)
    package = commands.add_parser(
        "report-package", help="Preserve/export source-pinned scenario views and coverage"
    )
    package.add_argument("--index", type=Path, required=True)
    _workspace_artifacts(package)
    package.add_argument("--attempt-id", type=UUID)
    package.add_argument("--output-dir", type=Path)
    reversal = commands.add_parser("reversal", help="Run a pinned lower-band technical event study")
    reversal.add_argument("--snapshot", type=UUID, required=True)
    reversal.add_argument("--start", type=date.fromisoformat, required=True)
    reversal.add_argument("--as-of", type=date.fromisoformat, required=True)
    reversal.add_argument("--horizons", type=int, nargs="+", default=[1, 3, 5, 10])
    reversal.add_argument("--high-volume-ratio", type=Decimal, default=Decimal("1.5"))
    reversal.add_argument("--min-sample", type=int, default=20)
    reversal.add_argument("--descriptive", action="store_true")
    reversal.add_argument("--attempt-id", type=UUID)
    _workspace_artifacts(reversal)
    kap = commands.add_parser(
        "import-kap", help="Archive evidence from a local KAP financial HTML file"
    )
    kap.add_argument("--input", type=Path, required=True)
    kap.add_argument("--disclosure-id", type=int, required=True)
    kap.add_argument("--artifacts", type=Path, required=True)
    kap.add_argument(
        "--descriptive", action="store_true", help="Allow unverified same-filing margin differences"
    )
    issuer = commands.add_parser(
        "import-issuer-metrics", help="Archive explicit local issuer-measurement transcriptions"
    )
    issuer.add_argument("--input", type=Path, required=True)
    issuer.add_argument("--source", type=Path, action="append", required=True)
    issuer.add_argument("--artifacts", type=Path, required=True)
    coverage = commands.add_parser(
        "issuer-coverage", help="Inspect retained issuer source coverage"
    )
    coverage.add_argument("--manifest", type=Path, action="append", required=True)
    coverage.add_argument("--artifacts", type=Path, required=True)
    changes = commands.add_parser(
        "issuer-changes", help="Publish guarded same-source period changes"
    )
    changes.add_argument("--manifest", type=Path, required=True)
    changes.add_argument("--artifacts", type=Path, required=True)
    changes.add_argument("--descriptive", action="store_true")
    for name, help_text in (
        ("import-policy", "Archive a local CBRT or Fed policy history capture"),
        ("import-cbrt-cpi", "Archive CBRT-published TURKSTAT CPI percentage changes"),
    ):
        policy_import = commands.add_parser(name, help=help_text)
        policy_import.add_argument("--input", type=Path, required=True)
        policy_import.add_argument("--retrieved-at", type=datetime.fromisoformat)
        policy_import.add_argument("--artifacts", type=Path, required=True)
        if name == "import-policy":
            policy_import.add_argument("--source", choices=("cbrt", "fed"), required=True)
    selection = commands.add_parser(
        "select-context", help="Select retained untrusted claims without granting evidence approval"
    )
    selection.add_argument("--index", type=Path, required=True)
    selection.add_argument("--as-of", type=datetime.fromisoformat, required=True)
    selection.add_argument("--term", action="append", required=True)
    selection.add_argument("--max-items", type=int, required=True)
    selection.add_argument("--max-text-bytes", type=int, required=True)
    selection.add_argument("--descriptive-observed", action="store_true")
    selection.add_argument("--artifacts", type=Path, required=True)
    bundle = commands.add_parser("macro-bundle", help="Compose verified same-cutoff macro contexts")
    bundle.add_argument("--fx-ref", type=Path, required=True)
    bundle.add_argument("--policy-ref", type=Path, required=True)
    bundle.add_argument("--inflation-ref", type=Path, required=True)
    bundle.add_argument("--max-fx-age-days", type=int, required=True)
    bundle.add_argument("--artifacts", type=Path, required=True)
    inflation_context = commands.add_parser(
        "inflation-context", help="Select retained CPI observations with explicit availability"
    )
    inflation_context.add_argument("--index", type=Path, required=True)
    inflation_context.add_argument("--start-month", type=date.fromisoformat, required=True)
    inflation_context.add_argument("--as-of", type=datetime.fromisoformat, required=True)
    inflation_context.add_argument("--max-age-days", type=int, required=True)
    inflation_context.add_argument("--descriptive", action="store_true")
    inflation_context.add_argument("--artifacts", type=Path, required=True)
    policy_context = commands.add_parser(
        "policy-context", help="Select retained effective policy states"
    )
    policy_context.add_argument("--index", type=Path, required=True)
    policy_context.add_argument("--start", type=date.fromisoformat, required=True)
    policy_context.add_argument("--as-of", type=datetime.fromisoformat, required=True)
    policy_context.add_argument("--descriptive", action="store_true")
    policy_context.add_argument("--assumed-effective-time", type=time.fromisoformat)
    policy_context.add_argument("--artifacts", type=Path, required=True)
    fx = commands.add_parser("import-cbrt-fx", help="Archive a captured official daily FX XML file")
    fx.add_argument("--input", type=Path, required=True)
    fx.add_argument("--date", type=date.fromisoformat, required=True)
    fx.add_argument("--retrieved-at", type=datetime.fromisoformat)
    fx.add_argument("--artifacts", type=Path, required=True)
    macro = commands.add_parser(
        "macro-context", help="Select retained FX evidence under explicit time gates"
    )
    macro.add_argument("--index", type=Path, required=True)
    macro.add_argument("--start", type=date.fromisoformat, required=True)
    macro.add_argument("--as-of", type=datetime.fromisoformat, required=True)
    macro.add_argument("--descriptive", action="store_true")
    macro.add_argument("--assumed-fixing-time", type=time.fromisoformat)
    macro.add_argument("--artifacts", type=Path, required=True)
    context = commands.add_parser(
        "import-context", help="Archive literal news or WebVTT source claims"
    )
    context.add_argument("--input", type=Path, required=True)
    context.add_argument("--kind", choices=("news", "speech"), required=True)
    context.add_argument("--source-url", required=True)
    context.add_argument("--title", required=True)
    context.add_argument("--published-at", type=datetime.fromisoformat)
    context.add_argument("--retrieved-at", type=datetime.fromisoformat)
    context.add_argument("--speaker")
    context.add_argument("--channel")
    context.add_argument("--media-duration-seconds", type=_media_duration)
    context.add_argument("--artifacts", type=Path, required=True)
    reaction = commands.add_parser(
        "disclosure-reaction", help="Run a stored disclosure-window event study"
    )
    reaction.add_argument("--stock-snapshot", type=UUID, required=True)
    reaction.add_argument("--benchmark-snapshot", type=UUID, required=True)
    reaction.add_argument("--peer-snapshot", type=UUID, action="append", required=True)
    reaction.add_argument("--disclosure-manifest", type=Path, action="append", required=True)
    reaction.add_argument("--as-of", type=datetime.fromisoformat, required=True)
    reaction.add_argument("--horizons", type=int, nargs="+", default=[1, 5, 20])
    reaction.add_argument("--descriptive", action="store_true")
    reaction.add_argument("--publication-timezone")
    reaction.add_argument("--full-close", type=time.fromisoformat)
    reaction.add_argument("--half-close", type=time.fromisoformat)
    reaction.add_argument("--attempt-id", type=UUID)
    reaction.add_argument("--compare-issuer-periods", action="store_true")
    reaction.add_argument("--include-summary", action="store_true")
    reaction.add_argument(
        "--issuer-evidence",
        nargs=4,
        action="append",
        default=[],
        metavar=("DISCLOSURE_ID", "ISSUER_REF", "ASSUMED_AVAILABLE_AT", "MANIFEST"),
        help="Attach explicitly bound unverified issuer metrics with an aware assumed source time",
    )
    _workspace_artifacts(reaction)
    replay = commands.add_parser("replay", help="Read a stored report without fetching source data")
    replay.add_argument("run_id", type=UUID)
    _workspace_artifacts(replay)
    market_window = commands.add_parser(
        "market-window", help="Measure a retained OHLCV window from a typed JSON request"
    )
    market_window.add_argument("--request", type=Path, required=True)
    _workspace_artifacts(market_window)
    replay_window = commands.add_parser(
        "replay-market-window", help="Reproduce a retained market window from pinned inputs"
    )
    replay_window.add_argument("run_id", type=UUID)
    _workspace_artifacts(replay_window)
    bulletin = commands.add_parser(
        "import-bist-bulletin", help="Archive a local official-format equity bulletin ZIP"
    )
    bulletin.add_argument("--input", type=Path, required=True)
    bulletin.add_argument("--date", type=date.fromisoformat, required=True)
    bulletin.add_argument("--symbol", action="append")
    bulletin.add_argument("--retrieved-at", type=datetime.fromisoformat)
    bulletin.add_argument("--artifacts", type=Path, required=True)
    basis_audit = commands.add_parser(
        "audit-bist-basis", help="Compare one bulletin equity session with a pinned local snapshot"
    )
    basis_audit.add_argument("--input", type=Path, required=True, help="Local BIST bulletin ZIP")
    basis_audit.add_argument("--date", type=date.fromisoformat, required=True)
    basis_audit.add_argument("--symbol", required=True, help="Exact bulletin ticker, without .E")
    basis_audit.add_argument(
        "--snapshot", type=UUID, required=True, help="Local price snapshot UUID"
    )
    _workspace_artifacts(basis_audit)
    arguments = parser.parse_args(argv)

    try:
        settings = load_settings()
    except ConfigurationError as error:
        configure_logging(LogLevel.ERROR)
        logging.getLogger(__name__).error("configuration_error: %s", error)
        return 2

    configure_logging(settings.log_level)
    if arguments.command == "import-bist-bulletin":
        from harns.interfaces.bist_bulletin import run_import as run_bulletin_import

        return run_bulletin_import(arguments)
    if arguments.command == "audit-bist-basis":
        from harns.interfaces.bist_bulletin import run_audit

        return run_audit(arguments)
    if arguments.command == "course-cohort":
        from harns.interfaces.course import run_course

        return run_course(arguments)
    if arguments.command in {"import-policy", "import-cbrt-cpi"}:
        from harns.interfaces.policy import run_import as run_policy_import

        return run_policy_import(arguments)
    if arguments.command == "context-readiness":
        from harns.interfaces.context_readiness import run_readiness

        return run_readiness(arguments)
    if arguments.command == "audit-context":
        from harns.interfaces.context_admission import run_admission

        return run_admission(arguments)
    if arguments.command == "select-context":
        from harns.interfaces.context_selection import run_selection

        return run_selection(arguments)
    if arguments.command == "macro-bundle":
        from harns.interfaces.macro_bundle import run_bundle

        return run_bundle(arguments)
    if arguments.command == "inflation-context":
        from harns.interfaces.inflation_context import run_context

        return run_context(arguments)
    if arguments.command == "policy-context":
        from harns.interfaces.policy import run_context as run_policy_context

        return run_policy_context(arguments)
    if arguments.command == "import-context":
        from harns.interfaces.context import run_import as run_context_import

        return run_context_import(arguments)
    if arguments.command == "macro-context":
        from harns.interfaces.macro import run_context

        return run_context(arguments)
    if arguments.command == "import-cbrt-fx":
        from harns.interfaces.macro import run_import as run_macro_import

        return run_macro_import(arguments)
    if arguments.command == "issuer-coverage":
        from harns.interfaces.issuer_metrics import run_coverage

        return run_coverage(arguments)
    if arguments.command == "issuer-changes":
        from harns.interfaces.issuer_metrics import run_changes

        return run_changes(arguments)
    if arguments.command == "import-issuer-metrics":
        from harns.interfaces.issuer_metrics import run_import as run_issuer_import

        return run_issuer_import(arguments)
    if arguments.command == "import-kap":
        from harns.interfaces.disclosures import run_import

        return run_import(arguments)
    if arguments.command == "calendar":
        from harns.data.bist_calendar import bist_calendar

        selected = bist_calendar()
        try:
            sessions = selected.sessions(arguments.start, arguments.end)
        except ValueError as error:
            parser.error(str(error))
        hours = []
        for day in sessions:
            session = selected.session(day)
            if (
                session is not None
                and session.opens_at is not None
                and session.closes_at is not None
            ):
                hours.append(
                    {
                        "date": day.isoformat(),
                        "opens_at": session.opens_at.isoformat(),
                        "closes_at": session.closes_at.isoformat(),
                    }
                )
        reference = selected.to_dict()
        print(
            json.dumps(
                {
                    "calendar_id": selected.calendar_id,
                    "digest": selected.digest,
                    "scope": "scheduled_sessions_only",
                    "timezone": selected.timezone,
                    "sessions": [day.isoformat() for day in sessions],
                    "half_days": [day.isoformat() for day in sessions if selected.is_half_day(day)],
                    "sources": reference["sources"],
                    "coverage": {
                        "start": reference["start"],
                        "end_exclusive": reference["end_exclusive"],
                    },
                    "session_hours": hours,
                    "hours_reference": reference.get("scheduled_session_hours"),
                    "exceptional_closures": [
                        day.isoformat()
                        for day in sorted(selected.exceptional_closures)
                        if arguments.start <= day < arguments.end
                    ],
                    "exceptional_sources": reference.get("exceptional_sources", []),
                }
            )
        )
        return 0
    if arguments.command in {"replay-study-episode", "list-study-episodes"}:
        from harns.interfaces.study_episode import run_episode

        return run_episode(arguments)
    if arguments.command in {
        "storage-init",
        "import-listing-updates",
        "harness-history",
        "review-scenario",
        "inspect-scenario",
        "analyze-weekday",
        "inspect-weekday",
        "analyze-catch-up",
        "inspect-catch-up",
        "analyze-disclosure-reaction",
        "inspect-disclosure-reaction",
        "analyze-fx-stock",
        "inspect-fx-stock",
        "select-scenario-evidence",
        "inspect-scenario-evidence",
        "verify-scenario-claims",
        "select-weekday-evidence",
        "inspect-weekday-evidence",
        "verify-weekday-claims",
        "commit-study-evidence",
        "inspect-study-evidence",
        "verify-study-claims",
        "interpret-study-evidence",
        "inspect-study-interpretation",
        "capture",
        "quarantine",
        "catch-up",
        "weekday",
        "reversal",
        "technical-events",
        "strategy-metrics",
        "strategy-portfolio",
        "strategy-stability",
        "strategy-market-regimes",
        "report-package",
        "disclosure-reaction",
        "replay",
        "market-window",
        "replay-market-window",
        "fx-stock-relationship",
        "indicators",
        "backtest-sma",
        "index-comparison",
        "backtest-sector",
        "backtest-fundamental",
        "backtest-macro",
    }:
        from harns.interfaces.research import run_command

        return run_command(arguments)
    if arguments.command == "prices":
        from harns.application.price_demo import run_price_demo

        try:
            result = run_price_demo(
                arguments.symbol, arguments.start, arguments.end, arguments.index
            )
        except ValueError as error:
            parser.error(str(error))
        print(json.dumps(result))
        return 0 if result["bars"] else 1
    if arguments.command == "reference-demo":
        print(json.dumps(run_reference_demo()))
        logging.getLogger(__name__).info("reference_demo_completed")
        return 0
    logging.getLogger(__name__).info("smoke_check_passed")
    print(json.dumps({"status": "ok", "version": version("harns")}))
    return 0
