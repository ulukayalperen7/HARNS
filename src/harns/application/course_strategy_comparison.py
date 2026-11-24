"""Frozen October 2024 TUPRS case profile, replayed with the generic HARNS backtest engine."""

import json
from dataclasses import asdict, replace
from datetime import date, timedelta
from decimal import Decimal
from hashlib import sha256
from importlib.resources import files
from pathlib import Path
from statistics import mean, median
from typing import Any, cast
from uuid import UUID

from harns.analytics.arithmetic import financial_arithmetic
from harns.analytics.backtest import DailyBacktestResult, run_buy_and_hold, run_daily_backtest
from harns.analytics.fundamentals import calculate_reported_metrics
from harns.analytics.performance import PerformanceConfig, measure_performance
from harns.application.performance_ledger import performance_ledger
from harns.application.price_research import read_snapshot_bars
from harns.application.snapshots import canonical_json
from harns.application.verification import artifact_ref
from harns.data.bist_bulletin import parse_bist_bulletin
from harns.data.bist_calendar import bist_calendar
from harns.data.cbrt import parse_cbrt_fx
from harns.data.financial_facts import normalize_reported_facts
from harns.data.kap import parse_kap_financial
from harns.domain.prices import PriceBar
from harns.domain.strategies import CloseSignal, DailyBacktestConfig
from harns.storage.artifacts import LocalArtifacts
from harns.storage.sqlite_research import SQLiteResearchStore

WINDOW_START = date(2024, 10, 7)
WINDOW_END = date(2024, 11, 1)
WARMUP = date(2024, 9, 27)
TARGET = "TUPRS"
PEERS = ("PETKM", "SASA")
PRICES = {
    "TUPRS": "dc36916a-ecc2-4025-a4ed-02ff01688120",
    "PETKM": "be2da777-94e9-4ba9-8103-e8671d917258",
    "SASA": "b8d16ed6-c1d3-48ad-92bc-29debaf958d8",
}
INDEX = "3fcdb06d-436e-4c3e-8e86-aa8f9136e038"
ARM_RULES = {
    "A": "Long when the observed close exceeds its five-session mean.",
    "B": "A plus a five-session return at least equal to the peer median.",
    "C": "B plus positive standalone-quarter net margin and issuer-reported net cash.",
    "D": (
        "C plus repo above annual CPI, Fed upper target at most 5%, and neither USD nor EUR "
        "appreciating more than 2% between the last two fixings."
    ),
    "E": (
        "D plus a dated easing decision corroborated by published remarks "
        "that qualify the future policy path."
    ),
}
CONFIG = DailyBacktestConfig(
    WINDOW_START, WINDOW_END, Decimal(100000), Decimal(10), Decimal(5), None
)


def source_index() -> dict[str, Any]:
    return cast(
        dict[str, Any],
        json.loads(files("harns.data").joinpath("course_strategy_sources.json").read_bytes()),
    )


class _Sources:
    def __init__(self, workspace: Path) -> None:
        self.store = LocalArtifacts(workspace / "artifacts", create=False)
        self.index = source_index()
        self.used: dict[str, Any] = {}

    def read(self, name: str, before: date | None = None) -> bytes:
        entry = self.index[name]
        if before is not None and date.fromisoformat(entry["document_date"]) >= before:
            raise ValueError(f"Source is outside the evidence cutoff: {name}")
        payload = self.store.read(artifact_ref(entry["raw"]))
        self.used[name] = entry
        return payload

    def document(self, name: str, before: date) -> dict[str, Any]:
        self.read(name, before)
        return cast(
            dict[str, Any], json.loads(self.store.read(artifact_ref(self.index[name]["extracted"])))
        )


def _filing(sources: _Sources, day: date) -> dict[str, Any]:
    record = parse_kap_financial(sources.read("kap-q2", day), 1321133)
    if date.fromisoformat(record.reported_local_time[:10]) >= day:
        raise ValueError("Filing is outside the evidence cutoff")
    report = calculate_reported_metrics(normalize_reported_facts(record).facts, descriptive=True)
    latest = [
        m.value
        for m in report.metrics
        if m.name == "net_profit_margin"
        and m.context.period_basis == "quarter"
        and m.context.label == "current"
    ]
    change = [
        m.difference
        for m in report.comparisons
        if m.name == "net_profit_margin" and m.current.period_basis == "quarter"
    ]
    if len(latest) != 1 or latest[0] is None or len(change) != 1 or change[0] is None:
        raise ValueError("A unique standalone quarterly margin and comparison are required")
    return {
        "disclosure_id": 1321133,
        "reported_local_time": record.reported_local_time,
        "net_profit_margin": latest[0],
        "yoy_margin_difference": change[0],
        "previous_net_profit_margin": latest[0] - change[0],
        **sources.document("issuer-q2", day),
    }


def _quotes(sources: _Sources, observed: date, day: date) -> dict[str, Decimal]:
    rates = parse_cbrt_fx(sources.read(f"fx-{observed}", day), observed).quotes
    return {q.currency: q.forex_buying / q.unit for q in rates}


def _bars(sources: _Sources, observed: date, instruments: dict[str, UUID]) -> dict[str, PriceBar]:
    bulletin = parse_bist_bulletin(sources.read(f"bist-{observed}"), observed, (TARGET, *PEERS))
    if bulletin.missing_symbols:
        raise ValueError(f"Missing market series: {bulletin.missing_symbols}")
    rows = {}
    for item in bulletin.bars:
        symbol = item.source_symbol.removesuffix(".E")
        if item.corporate_action_code and observed != WARMUP:
            raise ValueError("Corporate action breaks price comparability within the window")
        rows[symbol] = PriceBar(
            instruments[symbol],
            observed,
            None,
            "Europe/Istanbul",
            item.open,
            item.high,
            item.low,
            item.close,
            item.trade_quantity,
            "TRY",
            "shares",
            "exchange-reported",
        )
    return rows


def lagged_price_features(
    days: tuple[date, ...],
    quotes: dict[str, dict[date, PriceBar]],
    target: str,
    peers: tuple[str, ...],
) -> dict[str, Any]:
    if len(days) != 6:
        raise ValueError("Six consecutive exchange sessions required")
    change = {s: b[days[-1]].close / b[days[0]].close - 1 for s, b in quotes.items()}
    return {
        "observed_through": days[-1],
        "close": quotes[target][days[-1]].close,
        "sma5": mean(quotes[target][d].close for d in days[-5:]),
        "return5": change[target],
        "peer_median_return5": median(change[p] for p in peers),
        "peer_returns5": {p: change[p] for p in peers},
    }


def _prepare(
    workspace: Path,
) -> tuple[dict[str, Any], _Sources, dict[str, UUID], dict[str, dict[date, PriceBar]]]:
    sources = _Sources(workspace)
    repo = SQLiteResearchStore(workspace / "harns.sqlite")
    snapshots = {s: repo.get_snapshot(UUID(v)) for s, v in PRICES.items()}
    if any(snap.symbol != s + ".IS" for s, snap in snapshots.items()):
        raise ValueError("Unexpected instrument identity")
    ids = {s: snap.instrument_id for s, snap in snapshots.items()}
    quotes: dict[str, dict[date, PriceBar]] = {s: {} for s in PRICES}
    warmup = bist_calendar().sessions(WARMUP, WINDOW_START)
    for day in warmup:
        for s, bar in _bars(sources, day, ids).items():
            quotes[s][day] = bar
    context = {
        "filing": _filing(sources, WINDOW_START),
        "cpi": sources.document("cpi-pdf", WINDOW_START),
        "policy": sources.document("repo-sep-pdf", WINDOW_START),
        "decision": sources.document("decision-pdf", WINDOW_START),
        "speech": sources.document("speech", WINDOW_START),
    }
    fx = {str(d): _quotes(sources, d, WINDOW_START) for d in warmup[-2:]}
    preview = {
        "window_start": str(WINDOW_START),
        "window_end": str(WINDOW_END),
        "symbol": TARGET + ".IS",
        "prices": PRICES,
        "price_source": "BIST daily exchange bulletins",
        "decision_as_of": str(WINDOW_START) + "T09:00:00+03:00",
        "sources": dict(sources.used),
        "features": {
            **lagged_price_features(warmup[-6:], quotes, TARGET, PEERS),
            **context,
            "fx": fx,
        },
    }
    return json.loads(canonical_json(preview)), sources, ids, quotes


def prepared_course_evidence(workspace: Path) -> dict[str, Any]:
    with financial_arithmetic():
        return _prepare(workspace)[0]


def strategy_ledger(result: DailyBacktestResult, initial: Decimal) -> dict[str, Any]:
    raw = json.loads(canonical_json(asdict(result)))
    vectors = performance_ledger(raw, initial)
    if vectors is None:
        raise ValueError("A complete ledger is required")
    measured = measure_performance(vectors, PerformanceConfig(252, Decimal(0)))
    metrics = asdict(measured)
    metrics.pop("session_returns")
    metrics.update(sharpe=measured.annualized_sharpe, closed_trade_count=measured.closed_trades)
    return {
        "metrics": metrics,
        "fills": raw["fills"],
        "equity": raw["equity"],
        "closed_trades": raw["trades"],
        "terminal_signal": raw["pending_terminal_signal"],
        "skipped_orders": raw["skipped_orders"],
    }


def compare_course_strategies(workspace: Path) -> dict[str, Any]:
    with financial_arithmetic():
        return _compare(workspace)


def _rule_checks(
    technical: dict[str, Any],
    features: dict[str, Any],
    repo_percent: Decimal,
    fx_change: dict[str, Decimal],
) -> dict[str, bool]:
    return {
        **price_rule_checks(technical),
        "C": Decimal(features["filing"]["net_profit_margin"]) > 0
        and features["filing"]["net_cash"],
        "D": repo_percent > Decimal(features["cpi"]["annual_percent"])
        and Decimal(features["decision"]["upper_percent"]) <= 5
        and max(fx_change.values()) <= Decimal(".02"),
        "E": int(features["decision"]["change_bp"]) < 0
        and features["speech"]["reported_change_bp"] == features["decision"]["change_bp"]
        and features["speech"]["forward_path_conditional"],
    }


def price_rule_checks(technical: dict[str, Any]) -> dict[str, bool]:
    return {
        "A": technical["close"] > technical["sma5"],
        "B": technical["return5"] >= technical["peer_median_return5"],
    }


def _compare(workspace: Path) -> dict[str, Any]:
    preview, sources, ids, quotes = _prepare(workspace)
    features = preview["features"]
    sessions = bist_calendar().sessions(WARMUP, WINDOW_END + timedelta(days=1))
    arms: dict[str, dict[date, CloseSignal]] = {name: {} for name in ARM_RULES}
    audit: list[dict[str, Any]] = []
    fx_history = {
        date.fromisoformat(d): {s: Decimal(v) for s, v in val.items()}
        for d, val in features["fx"].items()
    }
    for i, day in enumerate(sessions):
        if day < WINDOW_START:
            continue
        # Decide from the prior exchange session. Observe this day's bars after the decision.
        technical = lagged_price_features(sessions[i - 6 : i], quotes, TARGET, PEERS)
        previous = sessions[i - 1]
        if previous not in fx_history and f"fx-{previous}" in sources.index:
            fx_history[previous] = _quotes(sources, previous, day)
        dates = sorted(fx_history)[-2:]
        if len(dates) != 2 or (day - dates[-1]).days > 5:
            raise ValueError(f"Missing or stale FX on {day}")
        fx_change = {
            s: fx_history[dates[-1]][s] / fx_history[dates[0]][s] - 1 for s in ("USD", "EUR")
        }
        policy_name = "repo-oct-pdf" if day > date(2024, 10, 17) else "repo-sep-pdf"
        repo_percent = Decimal(sources.document(policy_name, day)["repo_percent"])
        checks = _rule_checks(technical, features, repo_percent, fx_change)
        admitted = True
        for arm, check in checks.items():
            admitted = admitted and check
            arms[arm][day] = CloseSignal(enter=admitted, exit=not admitted)
        audit.append(
            {
                "decision_day": day,
                "technical": technical,
                "checks": checks,
                "fx_dates": dates,
                "fx_fractional_changes": fx_change,
                "policy_source": policy_name,
                "repo_percent": repo_percent,
            }
        )
        for s, bar in _bars(sources, day, ids).items():
            quotes[s][day] = bar
    ledgers = {}
    for arm, signals in arms.items():
        ledgers[arm] = strategy_ledger(
            run_daily_backtest(quotes[TARGET], signals, sessions, CONFIG), CONFIG.initial_cash
        )
        ledgers[arm]["decisions"] = [
            {"decision_day": d, "long": sig.enter} for d, sig in signals.items()
        ]
    hold = strategy_ledger(run_buy_and_hold(quotes[TARGET], sessions, CONFIG), CONFIG.initial_cash)
    repo = SQLiteResearchStore(workspace / "harns.sqlite")
    index = repo.get_snapshot(UUID(INDEX))
    if index.symbol != "XU100.IS":
        raise ValueError("Unexpected benchmark")
    index_bars = {bar.session_date: bar for bar in read_snapshot_bars(index, sources.store)}
    index_net = strategy_ledger(run_buy_and_hold(index_bars, sessions, CONFIG), CONFIG.initial_cash)
    gross_index = index_bars[WINDOW_END].close / index_bars[WINDOW_START].open - 1
    allocation = replace(CONFIG, initial_cash=CONFIG.initial_cash / len(PEERS))
    legs = {
        p: strategy_ledger(
            run_buy_and_hold(quotes[p], sessions, allocation), allocation.initial_cash
        )
        for p in PEERS
    }
    peer_return = mean(leg["metrics"]["total_return"] for leg in legs.values())
    late = replace(CONFIG, start=date(2024, 10, 21))
    for arm, signals in arms.items():
        ledgers[arm]["second_half"] = strategy_ledger(
            run_daily_backtest(quotes[TARGET], signals, sessions, late), late.initial_cash
        )
        total_return = ledgers[arm]["metrics"]["total_return"]
        ledgers[arm]["benchmark_differences"] = {
            "buy_and_hold": total_return - hold["metrics"]["total_return"],
            "gross_XU100": total_return - gross_index,
            "equal_cash_peer_basket": total_return - peer_return,
        }
    return cast(
        dict[str, Any],
        json.loads(
            canonical_json(
                {
                    "scope": {
                        "start": WINDOW_START,
                        "end": WINDOW_END,
                        "target": TARGET,
                        "peers": PEERS,
                        "execution": asdict(CONFIG),
                        "mode": "retrospective_dated_release_study",
                        "point_in_time_certified": False,
                        "untouched_holdout": False,
                    },
                    "preview_sha256": sha256(canonical_json(preview)).hexdigest(),
                    "sources": sources.used,
                    "arms": ledgers,
                    "rules": ARM_RULES,
                    "audit": audit,
                    "benchmarks": {
                        "buy_and_hold": hold,
                        "XU100_same_cost_proxy": index_net,
                        "gross_XU100_return": gross_index,
                        "equal_cash_peer_return": peer_return,
                        "peer_sleeves": legs,
                        "index_snapshot": INDEX,
                        "index_fingerprint": index.fingerprint,
                    },
                }
            )
        ),
    )
