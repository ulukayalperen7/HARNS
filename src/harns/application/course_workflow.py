"""Ordered course strategy study with immutable evidence, risk review and local human closure."""

from collections import Counter
from collections.abc import Callable
from dataclasses import asdict
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4, uuid5

from harns.analytics.arithmetic import financial_arithmetic
from harns.analytics.indicators import calculate_indicators
from harns.analytics.technical_events import TechnicalEventConfig, analyze_technical_events
from harns.analytics.trend import calculate_trend_indicators
from harns.analytics.weekday import WeekdayConfig, analyze_weekday
from harns.application.context import load_context
from harns.application.context_selection import COURSE_CONTEXT_USES
from harns.application.course_strategy_comparison import INDEX
from harns.application.price_research import read_snapshot_bars
from harns.application.research import CompletedRun
from harns.application.snapshots import ArtifactRef, canonical_json
from harns.application.strategy_comparison import (
    StrategyComparisonRequest,
    compare_strategies,
    prepare_strategy_comparison,
)
from harns.application.verification import artifact_ref, read_json, retain_verified
from harns.data.bist_calendar import bist_calendar
from harns.domain.reference import identifier
from harns.storage.artifacts import LocalArtifacts
from harns.storage.errors import PublicationConflict
from harns.storage.sqlite_research import SQLiteResearchStore

PREVIEW = (
    "SELECT_UNIVERSE",
    "LOAD_MARKET_DATA",
    "CHECK_DATA_QUALITY",
    "CALCULATE_TECHNICALS",
    "RUN_SECTOR_RELATIVE_ANALYSIS",
    "RUN_PATTERN_AND_REVERSAL_ANALYSIS",
    "LOAD_FUNDAMENTALS",
    "LOAD_MACRO_CONTEXT",
    "LOAD_NEWS_AND_SPEECH_CONTEXT",
    "BUILD_EVIDENCE",
    "PREVIEW_STRATEGIES",
)
PHASES = {
    "preview_course_study": PREVIEW,
    "run_backtest": ("RUN_BACKTEST", "RISK_GATE"),
    "explain_course_study": ("GENERATE_EXPLANATION", "HUMAN_REVIEW"),
    "close_course_study": ("LOG_AND_CLOSE",),
}
ACTIONS = tuple(PHASES)


def stage_evidence(phase: str, result: dict[str, Any]) -> dict[str, Any]:
    if phase == "preview_course_study":
        if result.get("workflow") == "parameterized_strategy_comparison":
            limits = result["context_limits"]
            context = result.get("retained_context", {})
            return dict(
                zip(
                    PREVIEW,
                    (
                        {"target": result["symbol"], "peers": result["peer_symbols"]},
                        result["snapshots"],
                        {"eligible": result["price_gate"], "point_in_time_certified": False},
                        {"rule": result["arm_rules"]["A"]},
                        {"rule": result["arm_rules"]["B"]},
                        {"status": "separate_event_studies_required"},
                        context.get("releases") or {"unavailable": limits["C"]},
                        context.get("macro") or {"unavailable": limits["D"]},
                        context.get("context") or {"unavailable": limits["E"]},
                        result["evidence"],
                        {
                            "arm_rules": result["arm_rules"],
                            "maximum_drawdown": result["maximum_drawdown"],
                        },
                    ),
                    strict=True,
                )
            )
        features = result["features"]
        patterns = result["patterns"]
        return {
            "SELECT_UNIVERSE": {
                "target": result["symbol"],
                "universe": sorted(result["prices"]),
                "window": [result["window_start"], result["window_end"]],
            },
            "LOAD_MARKET_DATA": {
                "snapshots": result["prices"],
                "price_source": result["price_source"],
            },
            "CHECK_DATA_QUALITY": {
                "observed_through": features["observed_through"],
                "decision_as_of": result["decision_as_of"],
                "verified_source_count": len(result["sources"]),
                "supplementary_missing_sessions": patterns["missing"],
            },
            "CALCULATE_TECHNICALS": {
                "technical_cutoff": patterns["as_of"],
                "indicators": patterns["indicators"],
                "signal_mean": features["sma5"],
                "signal_close": features["close"],
            },
            "RUN_SECTOR_RELATIVE_ANALYSIS": {
                "target_return": features["return5"],
                "peer_returns": features["peer_returns5"],
                "peer_median_return": features["peer_median_return5"],
            },
            "RUN_PATTERN_AND_REVERSAL_ANALYSIS": {
                "weekday": patterns["weekday_counts"],
                "events": patterns["technical_event_counts"],
            },
            "LOAD_FUNDAMENTALS": features["filing"],
            "LOAD_MACRO_CONTEXT": {k: features[k] for k in ("fx", "policy", "cpi", "decision")},
            "LOAD_NEWS_AND_SPEECH_CONTEXT": {
                "decision": features["decision"],
                "speech": features["speech"],
            },
            "BUILD_EVIDENCE": result["evidence"],
            "PREVIEW_STRATEGIES": {
                "arm_rules": result["arm_rules"],
                "maximum_drawdown": result["maximum_drawdown"],
            },
        }
    if phase == "run_backtest":
        return {
            "RUN_BACKTEST": result["comparison"],
            "RISK_GATE": {"limit": result["maximum_drawdown"], "outcomes": result["risk"]},
        }
    if phase == "explain_course_study":
        return {
            "GENERATE_EXPLANATION": {"evidence": result["evidence"], "claims": result["claims"]},
            "HUMAN_REVIEW": {
                "status": "awaiting_device_owner",
                "permitted_action": "close_course_study",
            },
        }
    return {"LOG_AND_CLOSE": result}


class CourseWorkflow:
    def __init__(self, workspace: Path) -> None:
        self.workspace = workspace
        self.store = LocalArtifacts(workspace / "artifacts")
        self.repository = SQLiteResearchStore(workspace / "harns.sqlite")

    def _chain(self, study: UUID) -> list[tuple[CompletedRun, dict[str, Any]]]:
        identifier(study)
        chain: list[tuple[CompletedRun, dict[str, Any]]] = []
        parent = None
        for phase in ACTIONS:
            record = self.repository.find_run_attempt(uuid5(study, phase))
            if record is None:
                break
            doc = read_json(self.store.read(record.report))
            if (
                not isinstance(doc, dict)
                or doc.get("workflow") != "course_strategy_study"
                or doc.get("study_id") != str(study)
                or doc.get("action") != phase
                or doc.get("parent") != parent
                or doc.get("stages") != list(PHASES[phase])
            ):
                raise ValueError("Invalid course study receipt chain")
            result = doc["result"]
            if phase == "preview_course_study":
                self.store.read(artifact_ref(result["evidence"]))
            elif phase == "run_backtest":
                comparison = read_json(self.store.read(artifact_ref(result["comparison"])))
                if (
                    not isinstance(comparison, dict)
                    or comparison.get("preview_sha256")
                    != chain[0][1]["result"]["evidence"]["digest"]
                ):
                    raise ValueError("Retained backtest is bound to different evidence")
            if "stage_receipts" in doc:
                refs = doc["stage_receipts"]
                outputs = stage_evidence(phase, result)
                if len(refs) != len(outputs):
                    raise ValueError("Incomplete course stage receipt chain")
                previous = chain[-1][0].report.digest if chain else None
                for (stage, content), ref in zip(outputs.items(), refs, strict=True):
                    ref = artifact_ref(ref)
                    expected = {
                        "study_id": str(study),
                        "stage": stage,
                        "parent_digest": previous,
                        "evidence": content,
                    }
                    if self.store.read(ref) != canonical_json(expected):
                        raise ValueError("Course stage evidence differs")
                    previous = ref.digest
            chain.append((record, doc))
            parent = asdict(record.report)
        return chain

    def inspect(self, study: UUID) -> dict[str, Any]:
        chain = self._chain(study)
        if not chain:
            raise ValueError("Unknown course study")
        index = len(chain)
        return {
            "study_id": str(study),
            "state": chain[-1][1]["stages"][-1],
            "next_action": ACTIONS[index] if index < len(ACTIONS) else None,
            "requires_local_human": index == 3,
            "receipts": [
                dict(
                    action=doc["action"],
                    stages=doc["stages"],
                    at=doc["at"],
                    reference=asdict(record.report),
                    result=doc["result"],
                    stage_receipts=doc.get("stage_receipts", []),
                )
                for record, doc in chain
            ],
            "result": chain[-1][1]["result"],
        }

    def evidence_section(self, study: UUID, name: str) -> dict[str, Any]:
        chain = self._chain(study)
        if not chain:
            raise ValueError("Preview the study before inspecting its evidence")
        preview = chain[0][1]["result"]
        if preview.get("workflow") == "parameterized_strategy_comparison":
            if name == "build_evidence_bundle":
                values = read_json(self.store.read(artifact_ref(preview["evidence"])))
            elif name == "check_data_quality":
                values = {
                    key: preview[key]
                    for key in ("snapshots", "price_gate", "point_in_time_certified")
                }
            else:
                raise ValueError("That evidence section requires the frozen course profile")
            return {"study_id": str(study), "preview": asdict(chain[0][0].report), "values": values}
        patterns = preview["patterns"]
        features = preview["features"]
        value: Any
        if name == "calculate_indicators":
            value = {key: patterns[key] for key in ("indicators", "trend")}
        elif name == "detect_reversal_events":
            value = {key: patterns[key] for key in ("latest_events", "technical_event_counts")}
        elif name == "find_support_resistance":
            value = patterns["levels"]
        elif name == "test_weekday_pattern":
            value = patterns["weekday_counts"]
        elif name == "build_evidence_bundle":
            value = read_json(self.store.read(artifact_ref(preview["evidence"])))
        elif name == "check_data_quality":
            value = {
                "missing_prior_sessions": patterns["missing"],
                "price_scope": patterns["scope"],
                "sources": preview["sources"],
            }
        elif name == "rank_sector_relative_strength":
            returns = {
                preview["symbol"].removesuffix(".IS"): features["return5"],
                **features["peer_returns5"],
            }
            value = {
                "ranking": [
                    {"ticker": ticker, "five_session_return": value}
                    for ticker, value in sorted(
                        returns.items(), key=lambda item: (-Decimal(item[1]), item[0])
                    )
                ],
                "peer_median_return": features["peer_median_return5"],
                "observed_through": features["observed_through"],
            }
        elif name == "get_fundamental_metrics":
            value = features["filing"]
        elif name == "calculate_fundamental_change":
            filing = features["filing"]
            value = {
                "current_margin": filing["net_profit_margin"],
                "prior_year_margin": filing["previous_net_profit_margin"],
                "difference_fraction": filing["yoy_margin_difference"],
                "reported_local_time": filing["reported_local_time"],
                "disclosure_id": filing["disclosure_id"],
            }
        elif name == "get_macro_context":
            value = {key: features[key] for key in ("fx", "cpi", "policy", "decision")}
        else:
            raise ValueError("Unknown evidence section")
        return {"study_id": str(study), "preview": asdict(chain[0][0].report), "values": value}

    def price_history(
        self, study: UUID, snapshot_id: UUID, start: date, end: date, *, index: bool
    ) -> dict[str, Any]:
        chain = self._chain(study)
        if not chain:
            raise ValueError("Preview the bounded study before reading historical inputs")
        preview = chain[0][1]["result"]
        if (
            not start <= end < date.fromisoformat(preview["window_start"])
            or (end - start).days > 92
        ):
            raise ValueError("Choose at most 93 calendar days before the strategy window")
        snapshot = self.repository.get_snapshot(snapshot_id)
        metadata = read_json(snapshot.details_json.encode())
        if not isinstance(metadata, dict):
            raise ValueError("Invalid snapshot metadata")
        if index:
            expected = preview["prices"][preview["benchmark"]] if "benchmark" in preview else INDEX
            if (
                str(snapshot_id) != expected
                or ("benchmark" not in preview and snapshot.symbol != "XU100.IS")
                or metadata.get("price_unit") != "index-points"
            ):
                comparator = "benchmark" if "benchmark" in preview else "XU100"
                raise ValueError(f"The index comparator requires its pinned {comparator} snapshot")
        elif str(snapshot_id) not in preview["prices"].values() or (
            "benchmark" in preview and metadata.get("price_unit") != "quote-per-share"
        ):
            raise ValueError("Choose an equity snapshot in the study universe")
        rows = {bar.session_date: bar for bar in read_snapshot_bars(snapshot, self.store)}
        days = bist_calendar().sessions(start, end + timedelta(days=1))
        return {
            "symbol": snapshot.symbol,
            "price_unit": metadata["price_unit"],
            "capture": asdict(snapshot.capture),
            "prices": asdict(snapshot.prices) if snapshot.prices else None,
            "point_in_time_eligible": snapshot.point_in_time_eligible,
            "rows": [
                {
                    "session": str(day),
                    "ohlcv": [
                        str(value) if value is not None else None
                        for value in (
                            rows[day].open,
                            rows[day].high,
                            rows[day].low,
                            rows[day].close,
                            rows[day].volume,
                        )
                    ]
                    if day in rows
                    else None,
                }
                for day in days
            ],
        }

    def _append(
        self,
        study: UUID,
        phase: str,
        request: dict[str, Any],
        calculate: Callable[[list[tuple[CompletedRun, dict[str, Any]]]], dict[str, Any]],
    ) -> dict[str, Any]:
        chain = self._chain(study)
        index = ACTIONS.index(phase)
        if len(chain) < index:
            raise ValueError("The preceding course study stage must complete first")
        if len(chain) > index:
            if chain[index][1]["request"] != request:
                raise ValueError("The completed stage is bound to different inputs")
            return self.inspect(study)
        result = calculate(chain)
        previous = chain[-1][0] if chain else None
        previous_digest = previous.report.digest if previous else None
        stage_receipts = []
        for stage, content in stage_evidence(phase, result).items():
            event = {
                "study_id": str(study),
                "stage": stage,
                "parent_digest": previous_digest,
                "evidence": content,
            }
            milestone = retain_verified(canonical_json(event), self.store)
            stage_receipts.append(asdict(milestone))
            previous_digest = milestone.digest
        document = {
            "workflow": "course_strategy_study",
            "study_id": str(study),
            "action": phase,
            "stages": PHASES[phase],
            "stage_receipts": stage_receipts,
            "at": datetime.now(UTC).isoformat(),
            "request": request,
            "parent": asdict(previous.report) if previous else None,
            "result": result,
        }
        reference = retain_verified(canonical_json(document), self.store)
        snapshots = (
            previous.snapshot_ids
            if previous
            else tuple(UUID(item) for item in result["prices"].values())
        )
        try:
            self.repository.save_run(
                CompletedRun(uuid4(), uuid5(study, phase), snapshots, reference)
            )
        except PublicationConflict:
            winner = self._chain(study)
            if (
                len(winner) <= index
                or winner[index][1]["request"] != request
                or canonical_json(winner[index][1]["result"]) != canonical_json(result)
            ):
                raise
        return self.inspect(study)

    def _patterns(self, prices: dict[str, str], symbol: str, start: date) -> dict[str, Any]:
        snapshot = self.repository.get_snapshot(UUID(prices[symbol.removesuffix(".IS")]))
        bars = {
            bar.session_date: bar
            for bar in read_snapshot_bars(snapshot, self.store)
            if bar.session_date < start
        }
        if snapshot.symbol != symbol or len(bars) < 60:
            raise ValueError("Insufficient target history for pre-window technical review")
        grid = bist_calendar().sessions(min(bars), start)
        config = TechnicalEventConfig(grid[0], grid[len(grid) // 2], grid[-1], horizons=(5,))
        tech = analyze_technical_events(bars, grid, config)
        weekday = analyze_weekday(
            {day: bar.close for day, bar in bars.items()},
            grid,
            WeekdayConfig(grid[0], config.split, grid[-1], Decimal(0)),
        )
        trends = calculate_trend_indicators(bars, grid, grid[-1])
        levels: dict[str, dict[str, Any] | None] = {}
        with financial_arithmetic():
            for side in ("support", "resistance"):
                pivot = None
                for point in reversed(trends):
                    if point.missing_bar:
                        break
                    pivot = point.support if side == "support" else point.resistance
                    if pivot is not None:
                        break
                if pivot is None:
                    levels[side] = None
                    continue
                low, high = pivot.level * Decimal("0.99"), pivot.level * Decimal("1.01")
                touches, complete, favorable = 0, 0, 0
                for i, day in enumerate(grid):
                    if (
                        day <= pivot.confirmed_on
                        or day not in bars
                        or bars[day].high < low
                        or bars[day].low > high
                    ):
                        continue
                    touches += 1
                    window = grid[i + 1 : i + 6]
                    if len(window) == 5 and all(d in bars for d in window):
                        complete += 1
                        delta = bars[window[-1]].close - bars[day].close
                        favorable += int(delta > 0 if side == "support" else delta < 0)
                levels[side] = {
                    **asdict(pivot),
                    "lower": low,
                    "upper": high,
                    "tolerance_fraction": "0.01",
                    "post_confirmation_touches": touches,
                    "complete_five_session_outcomes": complete,
                    "favorable_endpoints": favorable,
                }
        return {
            "as_of": str(grid[-1]),
            "scope": "supplementary_prior_session_descriptive_history_excluded_from_trading_inputs",
            "sessions": len(grid),
            "missing": len(tech.missing_sessions),
            "indicators": asdict(calculate_indicators(bars, grid, grid[-1])[-1]),
            "trend": asdict(trends[-1]),
            "levels": levels,
            "latest_events": [
                {
                    "family": event.family,
                    "detected_on": event.detected_on,
                    "pivot_on": event.pivot_on,
                    "level": event.level,
                }
                for event in tech.events[-12:]
            ],
            "technical_event_counts": dict(Counter(event.family for event in tech.events)),
            "weekday_counts": [
                {
                    "period": row.period,
                    "completed": row.completed,
                    "full_pattern_matches": row.full_pattern_matches,
                }
                for row in weekday.summaries
            ],
        }

    def preview(
        self, study: UUID, maximum_drawdown: str, strategy: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        limit = Decimal(maximum_drawdown)
        if not limit.is_finite() or not 0 <= limit <= 1:
            raise ValueError("Maximum drawdown must be a fraction between zero and one")

        def calculate(_: Any) -> dict[str, Any]:
            from harns.application.course_strategy_comparison import (
                ARM_RULES,
                prepared_course_evidence,
            )

            if strategy is not None:
                parameters = StrategyComparisonRequest.from_dict(strategy)
                inputs = prepare_strategy_comparison(
                    parameters, self.store, self.repository, bist_calendar()
                )
                return {
                    **inputs.evidence,
                    "arm_rules": ARM_RULES,
                    "maximum_drawdown": str(limit),
                    "evidence": asdict(
                        retain_verified(canonical_json(inputs.evidence), self.store)
                    ),
                }
            evidence = prepared_course_evidence(self.workspace)
            patterns = self._patterns(
                evidence["prices"],
                evidence["symbol"],
                date.fromisoformat(str(evidence["window_start"])),
            )
            return {
                **evidence,
                "patterns": patterns,
                "arm_rules": ARM_RULES,
                "maximum_drawdown": str(limit),
                "evidence": asdict(retain_verified(canonical_json(evidence), self.store)),
            }

        request: dict[str, Any] = {"maximum_drawdown": str(limit)}
        if strategy is not None:
            request["strategy"] = strategy
        return self._append(study, ACTIONS[0], request, calculate)

    def backtest(self, study: UUID) -> dict[str, Any]:
        def calculate(chain: Any) -> dict[str, Any]:
            from harns.application.course_strategy_comparison import (
                compare_course_strategies,
                prepared_course_evidence,
            )

            preview = chain[0][1]["result"]
            strategy = chain[0][1]["request"].get("strategy")
            if strategy is None:
                evidence = prepared_course_evidence(self.workspace)
            else:
                parameters = StrategyComparisonRequest.from_dict(strategy)
                inputs = prepare_strategy_comparison(
                    parameters, self.store, self.repository, bist_calendar()
                )
                evidence = inputs.evidence
            if canonical_json(evidence) != self.store.read(artifact_ref(preview["evidence"])):
                raise ValueError("Course inputs changed after the preview")
            if strategy is None:
                comparison = compare_course_strategies(self.workspace)
            else:
                comparison = compare_strategies(inputs, parameters)
            if comparison["preview_sha256"] != preview["evidence"]["digest"]:
                raise ValueError("Backtest inputs differ from the committed evidence")
            arms = comparison["arms"]
            if set(arms) != set("ABCDE"):
                raise ValueError("All five strategy variants are required")
            reference = retain_verified(canonical_json(comparison), self.store)
            metrics = {arm: row["metrics"] for arm, row in arms.items()}
            limit = Decimal(preview["maximum_drawdown"])
            risk = {}
            for name, values in metrics.items():
                if values is None:
                    risk[name] = "INSUFFICIENT_DATA"
                    continue
                raw = values["max_drawdown"]
                if raw is None or values["total_return"] is None:
                    risk[name] = "INSUFFICIENT_DATA"
                    continue
                magnitude = Decimal(str(raw))
                if not magnitude.is_finite() or not 0 <= magnitude <= 1:
                    raise ValueError("Invalid drawdown fraction")
                risk[name] = "BREACHED" if magnitude > limit else "WITHIN_LIMIT"
            result: dict[str, Any] = {
                "comparison": asdict(reference),
                "metrics": metrics,
                "risk": risk,
                "maximum_drawdown": str(limit),
                "use": "educational_historical_comparison",
            }
            if strategy is not None:
                result["data_limits"] = {
                    arm: row.get("blocked_reasons", []) for arm, row in arms.items()
                }
                result["point_in_time_certified"] = False
            return result

        return self._append(study, ACTIONS[1], {}, calculate)

    def explain(self, study: UUID) -> dict[str, Any]:
        def calculate(chain: Any) -> dict[str, Any]:
            evaluation = chain[1][1]["result"]
            claims = [
                {
                    "strategy": name,
                    "return_fraction": (evaluation["metrics"][name] or {}).get("total_return"),
                    "maximum_drawdown_fraction": (evaluation["metrics"][name] or {}).get(
                        "max_drawdown"
                    ),
                    "risk_decision": evaluation["risk"][name],
                }
                for name in "ABCDE"
            ]
            return {
                "claims": claims,
                "evidence": evaluation["comparison"],
                "explanation": [
                    f"Strategy {row['strategy']}: historical net return fraction "
                    f"{row['return_fraction']}; peak-to-trough drawdown fraction "
                    f"{row['maximum_drawdown_fraction']}; risk status {row['risk_decision']}."
                    for row in claims
                ],
                "limitation": "Historical outcomes in a selected window do not predict returns.",
                "method": "deterministic_rendering_of_verified_fields",
            }

        return self._append(study, ACTIONS[2], {}, calculate)

    def close(
        self,
        study: UUID,
        digest: str,
        disposition: str,
        note: str,
        authenticate: Callable[[str], str | None],
    ) -> dict[str, Any]:
        if (
            disposition not in {"ACCEPT", "REJECT", "REQUEST_MORE_ANALYSIS"}
            or not (0 < len(note.strip()) <= 1000)
            or any(ord(c) < 32 for c in note)
        ):
            raise ValueError("A supported disposition and review note are required")
        request = {"explanation_digest": digest, "disposition": disposition, "note": note.strip()}

        def calculate(chain: Any) -> dict[str, Any]:
            if chain[2][0].report.digest != digest:
                raise ValueError("Review must bind the displayed explanation")
            reviewer = authenticate(f"{disposition} the HARNS course study {study}.")
            if not reviewer:
                raise ValueError("Device-owner authentication is required to record a review")
            return {**request, "reviewer": reviewer, "observed_risk": chain[1][1]["result"]["risk"]}

        return self._append(study, ACTIONS[3], request, calculate)


def context_item(
    artifacts: LocalArtifacts, reference: ArtifactRef, ordinal: int, *, speech: bool
) -> dict[str, Any]:
    if reference.size > 65536 or type(ordinal) is not int or ordinal < 1:
        raise ValueError("A bounded context manifest and positive item ordinal are required")
    source = load_context(artifacts.read(reference), artifacts)
    if (source.source.kind != "news") != speech or ordinal > len(source.items):
        raise ValueError("No such retained source item of the requested kind")
    item = source.items[ordinal - 1]
    metadata = {
        "speaker": source.source.speaker,
        "source_url": source.source.source_url,
        "topic": source.source.title,
        "ordinal": item.ordinal,
        "claim_text": item.text[:4000],
        "text_truncated": len(item.text) > 4000,
        "declared_publication": str(source.source.declared_publication_at)
        if source.source.declared_publication_at
        else None,
        "availability": "unverified",
        "raw_digest": item.raw_capture_ref,
    }
    if speech:
        metadata.update(
            start_seconds=str(item.start_seconds), end_seconds=str(item.end_seconds), stance=None
        )
        if (
            COURSE_CONTEXT_USES.get(reference.digest) == "caption_provenance_only"
            and "rate by ½ percentage point" in item.text
        ):
            metadata["stance"] = "The speaker describes an easing decision."
    return metadata
