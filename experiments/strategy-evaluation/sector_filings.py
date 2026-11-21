"""Offline descriptive cross-sector catch-up and filing-margin reaction comparisons."""

import argparse
import json
from collections import defaultdict
from dataclasses import asdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from statistics import mean
from uuid import UUID

from harns.analytics.arithmetic import financial_arithmetic
from harns.analytics.catchup import CatchUpConfig, analyze_catchup_partitions
from harns.analytics.fundamentals import calculate_reported_metrics
from harns.application.price_research import read_snapshot_bars
from harns.application.scenario_sources import reproduce_scenario_source
from harns.application.snapshots import canonical_json
from harns.application.verification import artifact_ref
from harns.data.bist_calendar import bist_calendar
from harns.data.financial_facts import normalize_reported_facts
from harns.data.kap import parse_kap_financial
from harns.domain.course_cohort import declared_course_members
from harns.storage.artifacts import LocalArtifacts
from harns.storage.sqlite_research import SQLiteResearchStore

START = date(2024, 1, 1)
SPLIT = date(2026, 1, 1)
END = date(2026, 9, 10)


def sector_results(prices, sessions):
    sectors = defaultdict(list)
    for member in declared_course_members():
        sectors[member.sector_label].append(member.symbol)
    result = {}
    for label, members in sorted(sectors.items()):
        if len(members) < 2:
            result[label] = {"members": members, "reason": "no_same_sector_peer"}
            continue
        windows = {}
        for window in (5, 10, 20):
            config = CatchUpConfig(START, END, lookback=window)
            parts = analyze_catchup_partitions(
                {m: prices[m] for m in members}, sessions, config, SPLIT
            )
            windows[str(window)] = {
                part.period: {
                    "ranking": [asdict(row) for row in part.result.ranking],
                    "summaries": [asdict(row) for row in part.result.summaries],
                    "events": [asdict(row) for row in part.result.events],
                    "excluded_signal_dates": list(part.result.excluded_signal_dates),
                }
                for part in parts.periods
            }
        result[label] = {"members": members, "windows": windows}
    return result


def prior_trend(prices, sessions, anchor):
    # Use only sessions strictly before the anchor, including intraday disclosures.
    position = sessions.index(anchor)
    window = sessions[max(0, position - 21) : position]
    if len(window) != 21 or any(day not in prices for day in window):
        return "unknown"
    move = prices[window[-1]] - prices[window[0]]
    return "up" if move > 0 else "down" if move < 0 else "flat"


def filing_results(report, store, prices, sessions):
    events = {row["disclosure_id"]: row for row in report["measurements"]["events"]}
    filings = []
    buckets = defaultdict(list)
    for filing in report["disclosures"]:
        key = filing["disclosure_id"]
        raw = store.read(artifact_ref(filing["capture"]))
        evidence = parse_kap_financial(raw, key)
        if evidence.issuer_path != filing["issuer_path"]:
            raise ValueError("filing issuer mismatch")
        facts = normalize_reported_facts(evidence).facts
        metrics = calculate_reported_metrics(facts, descriptive=True)
        # Standalone quarters only. Avoid counting both YTD and quarter at one release.
        candidates = [
            row
            for row in metrics.comparisons
            if row.name == "net_profit_margin"
            and row.current.period_basis == "quarter"
            and row.difference is not None
        ]
        event = events[key]
        row = {"disclosure_id": key, "capture_digest": filing["capture"]["digest"]}
        filings.append(row)
        if len(candidates) != 1 or not event["anchor_session"]:
            row["reason"] = "missing_unique_quarter_comparison_or_anchor"
            continue
        change = candidates[0].difference
        trend = prior_trend(prices, sessions, date.fromisoformat(event["anchor_session"]))
        direction = "up" if change > 0 else "down" if change < 0 else "flat"
        row.update(
            margin_change=change,
            margin_direction=direction,
            prior_price_trend=trend,
            anchor=event["anchor_session"],
            outcomes=event["outcomes"],
        )
        buckets[(direction, trend)].append(event)
    groups = []
    for (direction, trend), group in sorted(buckets.items()):
        horizon_results = {}
        for horizon in report["parameters"]["horizons"]:
            outcomes = [o for e in group for o in e["outcomes"] if o["horizon"] == horizon]
            horizon_results[str(horizon)] = {}
            for metric in ("stock_return", "benchmark_difference", "sector_difference"):
                values = [Decimal(o[metric]) for o in outcomes if o[metric] is not None]
                horizon_results[str(horizon)][metric] = {
                    "observed": len(values),
                    "missing": len(group) - len(values),
                    "mean": mean(values) if values else None,
                }
        groups.append(
            {
                "margin_direction": direction,
                "prior_price_trend": trend,
                "filings": len(group),
                "horizons": horizon_results,
            }
        )
    return {"filings": filings, "observed_groups": groups}


def evaluate(workspace, selection):
    repo = SQLiteResearchStore(workspace / "harns.sqlite")
    store = LocalArtifacts(workspace / "artifacts", create=False)
    calendar = bist_calendar()
    sessions = calendar.sessions(START, END + timedelta(days=1))
    selected = json.loads(selection.read_bytes())
    prices, snapshot_ids = {}, {}
    for member in declared_course_members():
        symbol = member.symbol
        run = repo.get_run(UUID(selected[symbol]["run_id"]))
        snapshot = repo.get_snapshot(run.snapshot_ids[0])
        if snapshot.symbol != symbol + ".IS":
            raise ValueError(f"snapshot mismatch for {symbol}")
        snapshot_ids[symbol] = snapshot.snapshot_id
        prices[symbol] = {b.session_date: b.close for b in read_snapshot_bars(snapshot, store)}
    pin = selected["Q4-descriptive"]
    source, report = reproduce_scenario_source(
        "disclosure-reaction",
        UUID(pin["run_id"]),
        datetime.fromisoformat(pin["cutoff"]),
        True,
        store,
        repo,
        calendar=calendar,
    )
    symbol = report["parameters"]["symbol"].removesuffix(".IS")
    if str(snapshot_ids[symbol]) != report["snapshot_ids"][0]:
        raise ValueError("technical comparison needs the disclosure run's stock snapshot")
    return {
        "mode": "descriptive_latest_vintage",
        "snapshot_ids": snapshot_ids,
        "calendar_digest": calendar.digest,
        "filing_run": source.to_dict(),
        "start": START,
        "split": SPLIT,
        "end": END,
        "sectors": sector_results(prices, sessions),
        "filing_reactions": filing_results(report, store, prices[symbol], sessions),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    parser.add_argument("selection", type=Path)
    args = parser.parse_args()
    with financial_arithmetic():
        print(canonical_json(evaluate(args.workspace, args.selection)).decode())
