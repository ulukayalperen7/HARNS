"""Bounded local macro binding index and stored Strategy D summaries."""

import argparse
import json
from datetime import date
from uuid import uuid4

from harns.analytics.macro_filter import MacroEntryConfig
from harns.application.macro_research import (
    MacroBacktestConfig,
    MacroBundleBinding,
    run_macro_backtest,
)
from harns.application.research import ResearchRepository, replay_run
from harns.application.snapshots import ArtifactStore
from harns.application.verification import artifact_ref, read_json, require_fields, require_string
from harns.data.bist_calendar import bist_calendar


def run_macro(
    arguments: argparse.Namespace, artifacts: ArtifactStore, repository: ResearchRepository
) -> int:
    with arguments.bundle_index.open("rb") as source:
        payload = source.read(1024 * 1024 + 1)
    if len(payload) > 1024 * 1024:
        raise ValueError("macro binding index size limit")
    fields = require_fields(read_json(payload), {"schema_version", "bundles"})
    if fields["schema_version"] != "1" or not isinstance(fields["bundles"], list):
        raise ValueError("unsupported macro binding index")
    bindings = []
    for raw in fields["bundles"]:
        item = require_fields(raw, {"session_date", "bundle_ref"})
        text = require_string(item["session_date"])
        day = date.fromisoformat(text)
        if day.isoformat() != text:
            raise ValueError("macro binding date requires ISO calendar notation")
        bindings.append(MacroBundleBinding(day, artifact_ref(item["bundle_ref"])))
    config = MacroBacktestConfig(
        MacroEntryConfig(
            arguments.max_fx_spread_fraction,
            arguments.max_cbrt_percent,
            arguments.max_fed_upper_percent,
            arguments.max_cpi_yoy_percent,
        ),
        tuple(bindings),
    )
    run = run_macro_backtest(
        arguments.attempt_id or uuid4(),
        arguments.source_run,
        config,
        artifacts,
        repository,
        calendar=bist_calendar(),
        descriptive=arguments.descriptive,
    )
    report = replay_run(run.run_id, artifacts, repository)
    periods = report["periods"]
    assert isinstance(periods, dict)
    metrics = (
        "status",
        "cash",
        "final_quantity",
        "final_equity",
        "total_return",
        "max_drawdown",
        "realized_pnl",
        "unrealized_pnl",
        "closed_trade_count",
        "win_rate",
    )
    summary = {
        label: {
            "start": period["start"],
            "as_of": period["as_of"],
            "strategy": {key: period["strategy"][key] for key in metrics}
            if period["strategy"] is not None
            else None,
            "fundamental_baseline": period["fundamental_baseline"],
            "sector_baseline": period["sector_baseline"],
            "technical_baseline": period["technical_baseline"],
            "buy_and_hold": period["buy_and_hold"],
            "macro_minus_fundamental_return": period["macro_minus_fundamental_return"],
            "entry_counts": period["entry_counts"],
            "blocked_reasons": period["blocked_reasons"],
        }
        for label, period in periods.items()
    }
    print(
        json.dumps(
            {
                "run": run.to_dict(),
                "source_run": report["source_run"],
                "capital_currency": report["capital_currency"],
                "analytical_state": report["analytical_state"],
                "config_artifact": report["config_artifact"],
                "periods": summary,
                "warnings": report["warnings"],
            }
        )
    )
    return 1 if report["analytical_state"] == "ANALYSIS_UNSAFE" else 0
