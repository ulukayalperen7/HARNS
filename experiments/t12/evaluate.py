"""Offline sensitivity checks on exactly reproduced course research runs."""

import argparse
from collections import defaultdict
from collections.abc import Callable
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from statistics import median
from typing import Any
from uuid import UUID

from harns.analytics.arithmetic import financial_arithmetic
from harns.application.performance_verification import load_performance, performance_returns
from harns.application.price_research import read_snapshot_bars
from harns.application.scenario_sources import SCENARIO_KINDS, reproduce_scenario_source
from harns.application.snapshots import canonical_json
from harns.data.bist_calendar import bist_calendar
from harns.domain.prices import PriceBar
from harns.storage.artifacts import LocalArtifacts
from harns.storage.sqlite_research import SQLiteResearchStore

Observation = tuple[date, Decimal, Decimal | None]


def average(values: list[Decimal]) -> Decimal | None:
    return sum(values, Decimal(0)) / len(values) if values else None


def quarter(day: date) -> str:
    return f"{day.year}-Q{1 + (day.month - 1) // 3}"


def paired_correlation(rows: list[Observation], minimum: int) -> Decimal | None:
    if len(rows) < minimum:
        return None
    x = [v for _, v, _ in rows]
    y = [v for _, _, v in rows if v is not None]
    if len(x) != len(y):
        raise ValueError("paired observations required")
    mx = sum(x, Decimal(0)) / len(x)
    my = sum(y, Decimal(0)) / len(y)
    x_dev = [v - mx for v in x]
    y_dev = [v - my for v in y]
    denominator = (
        sum((v * v for v in x_dev), Decimal(0)).sqrt()
        * sum((v * v for v in y_dev), Decimal(0)).sqrt()
    )
    if not denominator:
        return None
    r = sum(a * b for a, b in zip(x_dev, y_dev, strict=True)) / denominator
    return max(Decimal(-1), min(Decimal(1), r))


def omit_quarters(
    rows: list[Observation], measure: Callable[[list[Observation]], Decimal | None]
) -> dict[str, Any]:
    def result(sample: list[Observation]) -> dict[str, Any]:
        return {"n": len(sample), "value": measure(sample)}

    return {
        "all": result(rows),
        "without_quarter": {
            q: result([row for row in rows if quarter(row[0]) != q])
            for q in sorted({quarter(day) for day, _, _ in rows})
        },
    }


def scenario_sensitivity(kind: str, report: dict[str, Any]) -> dict[str, Any] | None:
    data = report["measurements"]
    if data is None:
        return None
    if kind == "catch-up" and "periods" in data:
        return {
            part["period"]: scenario_sensitivity(kind, {"measurements": part["result"]})
            for part in data["periods"]
        }
    groups: dict[str, list[Observation]] = defaultdict(list)
    if kind == "fx-stock":
        pairs: list[Observation] = [
            (date.fromisoformat(p["date"]), Decimal(p["stock_return"]), Decimal(p["fx_return"]))
            for p in data["pairs"]
        ]
        minimum = report["parameters"]["minimum_pairs"]
        sensitivity = omit_quarters(pairs, lambda rows: paired_correlation(rows, minimum))
        if sensitivity["all"]["value"] != (
            Decimal(data["correlation"]) if data["correlation"] is not None else None
        ):
            raise ValueError("pair statistic differs from the source")
        return {"paired_return_correlation": sensitivity}
    if kind == "weekday":
        for period in ("in_sample", "out_of_sample"):
            groups[f"{period}:full_pattern_rate"] = []
    for event in data["events"]:
        day_text = event.get("detected_on", event.get("anchor_session"))
        if day_text is None:
            continue
        day = date.fromisoformat(day_text)
        if kind == "weekday":
            if event["full_pattern_match"] is not None:
                groups[event["period"] + ":full_pattern_rate"].append(
                    (day, Decimal(int(event["full_pattern_match"])), None)
                )
            continue
        for outcome in event["outcomes"]:
            horizon = outcome["horizon"]
            if kind == "technical-events":
                if event["family"] != "bollinger_lower_touch" or horizon != 5:
                    continue
                metric = "lower_band_h5:positive_endpoint_rate"
                value = outcome["directional_return"]
                point = Decimal(int(Decimal(value) > 0)) if value is not None else None
            elif kind == "disclosure-reaction":
                metric = f"h{horizon}:mean_benchmark_difference"
                value = outcome["benchmark_difference"]
                point = Decimal(value) if value is not None else None
            else:
                metric = f"{event['symbol']}:h{horizon}:mean_relative_return"
                if "period" in event:
                    metric = f"{event['period']}:{metric}"
                value = outcome["relative_return"]
                point = Decimal(value) if value is not None else None
            bucket = groups[metric]
            if point is not None:
                bucket.append((day, point, None))
    return {
        key: omit_quarters(rows, lambda sample: average([v for _, v, _ in sample]))
        for key, rows in sorted(groups.items())
    }


def prior_stock_conditions(
    bars: dict[date, PriceBar], sessions: tuple[date, ...], position: int
) -> tuple[str, str]:
    # Last completed session is compared with the preceding 20 sessions.
    if position < 21:
        return "unknown", "unknown"
    window = [bars.get(day) for day in sessions[position - 21 : position]]
    if any(bar is None for bar in window):
        return "unknown", "unknown"
    prices = [bar.close for bar in window if bar is not None]
    trend = prices[-2] - prices[0]
    last_move = prices[-1] - prices[-2]
    product = trend * last_move
    direction = "opposing" if product < 0 else "aligned" if product > 0 else "flat"
    volumes = [bar.volume for bar in window if bar is not None and bar.volume is not None]
    if len(volumes) != 21 or median(volumes[:-1]) <= 0:
        return "unknown", direction
    ratio = volumes[-1] / median(volumes[:-1])
    return "low" if ratio <= Decimal(".5") else "high" if ratio >= 2 else "ordinary", direction


def strategy_sensitivity(
    run_id: UUID, store: LocalArtifacts, repo: SQLiteResearchStore, descriptive: bool
) -> dict[str, Any]:
    calendar = bist_calendar()
    source, report = load_performance(
        run_id, store, repo, calendar=calendar, descriptive=descriptive
    )
    stock = repo.get_snapshot(source.snapshot_ids[0])
    bars = {b.session_date: b for b in read_snapshot_bars(stock, store)}
    if any(b.price_unit != "quote-per-share" or b.volume_unit != "shares" for b in bars.values()):
        raise ValueError("stock-share volume required")
    periods = {}
    for name, part in report["periods"].items():
        strat = performance_returns(part["strategy"])
        hold = performance_returns(part["buy_and_hold"])
        result: dict[str, Any] = {"source_blocks": part["blocked_reasons"], "groups": None}
        periods[name] = result
        if strat is None or hold is None:
            continue
        start, end = date.fromisoformat(part["start"]), date.fromisoformat(part["as_of"])
        grid = calendar.sessions(min(start, min(bars)), end + timedelta(days=1))
        days = [(i, d) for i, d in enumerate(grid) if d >= start]
        groups: dict[str, list[Decimal]] = {
            name: []
            for name in (
                "volume:low",
                "volume:ordinary",
                "volume:high",
                "volume:unknown",
                "direction:opposing",
                "direction:aligned",
                "direction:flat",
                "direction:unknown",
            )
        }
        for (i, _), strategy_return, benchmark_return in zip(days, strat, hold, strict=True):
            volume, direction = prior_stock_conditions(bars, grid, i)
            diff = strategy_return - benchmark_return
            groups["volume:" + volume].append(diff)
            groups["direction:" + direction].append(diff)
        result["groups"] = {
            key: {"n": len(values), "mean_strategy_minus_benchmark": average(values)}
            for key, values in groups.items()
        }
    return {
        "source": source.to_dict(),
        "symbol": stock.symbol,
        "mode": report["mode"],
        "strategy": report["source_strategy"],
        "periods": periods,
    }


def evaluate(
    workspace: Path, run_id: UUID, kind: str, descriptive: bool, cutoff: str | None
) -> dict[str, Any]:
    store = LocalArtifacts(workspace / "artifacts", create=False)
    repo = SQLiteResearchStore(workspace / "harns.sqlite")
    with financial_arithmetic():
        if kind == "performance":
            if cutoff is not None:
                raise ValueError("performance partitions inherit the source cutoff")
            return strategy_sensitivity(run_id, store, repo, descriptive)
        if cutoff is None:
            raise ValueError("scenario cutoff required")
        as_of = (
            datetime.fromisoformat(cutoff)
            if kind in ("fx-stock", "disclosure-reaction")
            else date.fromisoformat(cutoff)
        )
        source, report = reproduce_scenario_source(
            kind, run_id, as_of, descriptive, store, repo, calendar=bist_calendar()
        )
        return {
            "source": source.to_dict(),
            "kind": kind,
            "mode": report["mode"],
            "source_blocks": report["blocked_reasons"],
            "sensitivity": scenario_sensitivity(kind, report),
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    parser.add_argument("kind", choices=(*SCENARIO_KINDS, "performance"))
    parser.add_argument("run_id", type=UUID)
    parser.add_argument("--cutoff")
    parser.add_argument("--descriptive", action="store_true")
    args = parser.parse_args()
    print(
        canonical_json(
            evaluate(args.workspace, args.run_id, args.kind, args.descriptive, args.cutoff)
        ).decode()
    )
