"""Parameterized comparison of the course rules on admitted daily price snapshots."""

from dataclasses import asdict, dataclass, replace
from datetime import date, timedelta
from decimal import Decimal
from hashlib import sha256
from statistics import mean
from typing import Any, Self
from uuid import UUID

from harns.analytics.arithmetic import financial_arithmetic
from harns.analytics.backtest import run_buy_and_hold, run_daily_backtest
from harns.application.course_strategy_comparison import (
    ARM_RULES,
    lagged_price_features,
    price_rule_checks,
    strategy_ledger,
)
from harns.application.price_research import load_price_research
from harns.application.snapshots import ArtifactStore, SnapshotRepository, canonical_json
from harns.application.strategy_evidence import StrategyEvidence, prepare_context
from harns.application.verification import require_decimal, require_fields, require_string
from harns.domain.calendar import MarketCalendar
from harns.domain.prices import PriceBar
from harns.domain.reference import identifier
from harns.domain.strategies import CloseSignal, DailyBacktestConfig


@dataclass(frozen=True)
class StrategyComparisonRequest:
    target: UUID
    peers: tuple[UUID, ...]
    benchmark: UUID
    execution: DailyBacktestConfig
    descriptive: bool
    evidence: StrategyEvidence | None = None

    def __post_init__(self) -> None:
        for identity in self.snapshot_ids:
            identifier(identity)
        if not 1 <= len(self.peers) <= 8 or len(set(self.snapshot_ids)) != len(self.snapshot_ids):
            raise ValueError(
                "One to eight peers and distinct target, peer and benchmark IDs required"
            )
        if (self.execution.as_of - self.execution.start).days >= 366:
            raise ValueError("Select a strategy window of at most 366 calendar days")
        if type(self.descriptive) is not bool:
            raise ValueError("An explicit descriptive or strict mode is required")

    @property
    def snapshot_ids(self) -> tuple[UUID, ...]:
        return (self.target, *self.peers, self.benchmark)

    @classmethod
    def from_dict(cls, payload: object) -> Self:
        optional = {"evidence"} if isinstance(payload, dict) and "evidence" in payload else set()
        value = require_fields(
            payload,
            {
                "target",
                "peers",
                "benchmark",
                "start",
                "as_of",
                "initial_cash",
                "commission_bps",
                "slippage_bps",
                "descriptive",
            }
            | optional,
        )
        peers, descriptive = value["peers"], value["descriptive"]
        if not isinstance(peers, list) or type(descriptive) is not bool:
            raise ValueError("Peer snapshot list and explicit descriptive mode required")
        return cls(
            UUID(require_string(value["target"])),
            tuple(UUID(require_string(item)) for item in peers),
            UUID(require_string(value["benchmark"])),
            DailyBacktestConfig(
                date.fromisoformat(require_string(value["start"])),
                date.fromisoformat(require_string(value["as_of"])),
                require_decimal(value["initial_cash"]),
                require_decimal(value["commission_bps"]),
                require_decimal(value["slippage_bps"]),
                None,
            ),
            descriptive,
            StrategyEvidence.from_dict(value["evidence"]) if optional else None,
        )


@dataclass(frozen=True)
class StrategyInputs:
    evidence: dict[str, Any]
    sessions: tuple[date, ...]
    quotes: dict[str, dict[date, PriceBar]]


def prepare_strategy_comparison(
    request: StrategyComparisonRequest,
    artifacts: ArtifactStore,
    repository: SnapshotRepository,
    calendar: MarketCalendar,
) -> StrategyInputs:
    config = request.execution
    prior = calendar.sessions(
        max(calendar.coverage.start, config.start - timedelta(days=30)), config.start
    )[-6:]
    window = calendar.sessions(config.start, config.as_of + timedelta(days=1))
    if len(prior) != 6 or len(window) < 2:
        raise ValueError("Six prior exchange sessions and at least two in-window sessions required")
    sessions = prior + window
    admitted: list[dict[str, Any]] = []
    quotes = {}
    for identity in request.snapshot_ids:
        inputs = load_price_research(
            identity,
            sessions[0],
            config.as_of,
            artifacts,
            repository,
            calendar=calendar,
            descriptive=request.descriptive,
        )
        manifest = inputs.snapshot
        if manifest.snapshot_id != identity:
            raise ValueError("Strategy snapshot identity mismatch")
        unit = "index-points" if identity == request.benchmark else "quote-per-share"
        if (
            inputs.source_quality.get("price_unit") != unit
            or inputs.source_quality.get("currency") != "TRY"
        ):
            raise ValueError(
                "Strategy requires comparable TRY equity prices and a TRY index benchmark"
            )
        artifacts.read(manifest.capture)
        needed = window if identity == request.benchmark else sessions
        bars = {bar.session_date: bar for bar in inputs.bars if bar.session_date in needed}
        quotes[manifest.symbol] = bars
        admitted.append(
            {
                "snapshot_id": str(identity),
                "instrument_id": str(manifest.instrument_id),
                "symbol": manifest.symbol,
                "fingerprint": manifest.fingerprint,
                "capture": asdict(manifest.capture),
                "prices": asdict(manifest.prices) if manifest.prices else None,
                "blocked": list(inputs.blocked),
                "missing_sessions": [str(day) for day in needed if day not in bars],
            }
        )
    if len({row["instrument_id"] for row in admitted}) != len(admitted) or len(quotes) != len(
        admitted
    ):
        raise ValueError(
            "Strategy target, peers and benchmark must have distinct instrument identities"
        )
    target, *peers, benchmark = [row["symbol"] for row in admitted]
    blocked = any(row["blocked"] or row["missing_sessions"] for row in admitted)
    evidence = {
        "workflow": "parameterized_strategy_comparison",
        "version": 1,
        "window_start": str(config.start),
        "window_end": str(config.as_of),
        "symbol": target,
        "peer_symbols": peers,
        "benchmark": benchmark,
        "prices": {row["symbol"]: row["snapshot_id"] for row in admitted},
        "snapshots": admitted,
        "calendar": calendar.to_dict(),
        "execution": asdict(config),
        "descriptive": request.descriptive,
        "point_in_time_certified": False,
        "price_gate": not blocked,
        "source_limit": "Latest-vintage adjusted prices cannot certify historical provenance.",
        "context_limits": {
            "C": "issuer_bound_margin_and_net_cash_unavailable",
            "D": "matching_fundamentals_and_dated_macro_rules_unavailable",
            "E": "matching_macro_and_corroborating_speech_unavailable",
        },
    }
    if request.evidence is not None:
        evidence["version"] = 2
        evidence["evidence_bindings"] = asdict(request.evidence)
        if request.descriptive and not blocked:
            evidence["retained_context"] = prepare_context(
                request.evidence, window, calendar.timezone, target, artifacts
            )
    return StrategyInputs(evidence, sessions, quotes)


@financial_arithmetic()
def compare_strategies(
    inputs: StrategyInputs, request: StrategyComparisonRequest
) -> dict[str, Any]:
    evidence, sessions, quotes = inputs.evidence, inputs.sessions, inputs.quotes
    config = request.execution
    arms: dict[str, dict[str, Any]] = {
        name: {"metrics": None, "blocked_reasons": [reason]}
        for name, reason in evidence["context_limits"].items()
    }
    audit = []
    benchmarks = None
    if evidence["price_gate"]:
        target = evidence["symbol"]
        peers = tuple(evidence["peer_symbols"])
        target_bars = quotes[target]
        index_bars = quotes[evidence["benchmark"]]
        stock_quotes = {symbol: quotes[symbol] for symbol in (target, *peers)}
        retained = evidence.get("retained_context")
        signals: dict[str, dict[date, CloseSignal]] = {arm: {} for arm in "ABCD"}
        unavailable: set[str] = set()
        for offset, day in enumerate(sessions[6:], start=6):
            features = lagged_price_features(
                sessions[offset - 6 : offset], stock_quotes, target, peers
            )
            checks: dict[str, bool | None] = dict(price_rule_checks(features))
            row = {"decision_day": day, "technical": features, "checks": checks}
            if retained is not None:
                candidates = [
                    item
                    for item in retained["releases"]
                    if date.fromisoformat(item["available_at_assumption"][:10]) < day
                ]
                filing: dict[str, Any] = max(
                    candidates, key=lambda item: item["available_at_assumption"], default={}
                )
                macro = retained["macro"].get(str(day), {})
                row["retained_evidence"] = {
                    "disclosure_id": filing.get("disclosure_id"),
                    "macro_bundle": macro.get("bundle"),
                }
                checks.update(C=filing.get("check"), D=macro.get("check"))
            audit.append(row)
            admitted = True
            for arm in "ABCD":
                condition = checks.get(arm)
                if condition is None:
                    unavailable.update("CD" if arm == "C" else arm)
                    break
                admitted = admitted and condition
                signals[arm][day] = CloseSignal(enter=admitted, exit=not admitted)
        hold = strategy_ledger(run_buy_and_hold(target_bars, sessions, config), config.initial_cash)
        index_return = index_bars[sessions[-1]].close / index_bars[sessions[6]].open - 1
        allocation = replace(config, initial_cash=config.initial_cash / len(peers))
        legs = {
            peer: strategy_ledger(
                run_buy_and_hold(quotes[peer], sessions, allocation), allocation.initial_cash
            )
            for peer in peers
        }
        peer_return = mean(Decimal(leg["metrics"]["total_return"]) for leg in legs.values())
        benchmarks = {
            "target_buy_and_hold": hold,
            "gross_index_return": index_return,
            "equal_cash_peer_return": peer_return,
            "peer_sleeves": legs,
        }
        for arm, entries in signals.items():
            if arm in unavailable:
                continue
            ledger = strategy_ledger(
                run_daily_backtest(target_bars, entries, sessions, config), config.initial_cash
            )
            total = Decimal(ledger["metrics"]["total_return"])
            arms[arm] = ledger | {
                "decisions": [
                    {"decision_day": day, "long": signal.enter} for day, signal in entries.items()
                ],
                "benchmark_differences": {
                    "target_buy_and_hold": total - Decimal(hold["metrics"]["total_return"]),
                    "gross_index_return": total - index_return,
                    "equal_cash_peer_return": total - peer_return,
                },
            }
    else:
        arms.update(
            {name: {"metrics": None, "blocked_reasons": ["price_quality_gate"]} for name in "AB"}
        )
    return {
        "preview_sha256": sha256(canonical_json(evidence)).hexdigest(),
        "scope": evidence,
        "arms": arms,
        "rules": ARM_RULES,
        "audit": audit,
        "benchmarks": benchmarks,
    }
