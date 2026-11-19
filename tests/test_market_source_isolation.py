"""Reference metadata and future price changes are isolated from historical context."""

import json
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from harns.analytics.market_regimes import MarketRegimeConfig
from harns.application.market_regimes import run_market_regimes
from harns.application.snapshots import canonical_json
from harns.data.bist_calendar import bist_calendar
from harns.storage.prices import decode_prices, encode_prices
from tests.test_market_regime_research import inputs


def test_valid_future_close_cannot_change_research_labels(tmp_path: Path) -> None:
    store, repo, source, index = inputs(tmp_path)
    cfg = MarketRegimeConfig(2, Decimal(".05"), Decimal(".3"))
    first = run_market_regimes(
        uuid4(),
        source.run_id,
        index.snapshot_id,
        cfg,
        store,
        repo,
        calendar=bist_calendar(),
        descriptive=True,
    )
    parent = json.loads(store.read(source.report))
    split = date.fromisoformat(parent["periods"]["out_of_sample"]["start"])
    assert index.prices is not None
    bars = decode_prices(store.read(index.prices))
    target = next(bar.session_date for bar in bars if bar.session_date >= split)
    changed = tuple(
        replace(bar, open=Decimal(2000), high=Decimal(2100), low=Decimal(1990), close=Decimal(2000))
        if bar.session_date == target
        else bar
        for bar in bars
    )
    assert changed != bars
    repo.records[index.snapshot_id] = replace(index, prices=store.put(encode_prices(changed)))
    second = run_market_regimes(
        uuid4(),
        source.run_id,
        index.snapshot_id,
        cfg,
        store,
        repo,
        calendar=bist_calendar(),
        descriptive=True,
    )
    before, after = (json.loads(store.read(run.report)) for run in (first, second))
    assert before["periods"]["research"] == after["periods"]["research"]
    assert (
        before["periods"]["out_of_sample"]["conditions"]
        != after["periods"]["out_of_sample"]["conditions"]
    )


def test_index_reference_must_be_distinct_from_strategy_instruments(tmp_path: Path) -> None:
    store, repo, source, index = inputs(tmp_path)
    identity = repo.get_snapshot(source.snapshot_ids[0]).instrument_id
    assert index.prices is not None
    bars = tuple(
        replace(bar, instrument_id=identity) for bar in decode_prices(store.read(index.prices))
    )
    repo.records[index.snapshot_id] = replace(
        index, instrument_id=identity, prices=store.put(encode_prices(bars))
    )
    run = run_market_regimes(
        uuid4(),
        source.run_id,
        index.snapshot_id,
        MarketRegimeConfig(2, Decimal(".05"), Decimal(".3")),
        store,
        repo,
        calendar=bist_calendar(),
        descriptive=True,
    )
    report = json.loads(store.read(run.report))
    assert "market_reference_must_differ_from_strategy_inputs" in report["blocked_reasons"]
    assert all(part["conditional_returns"] is None for part in report["periods"].values())


def test_report_references_market_source_without_inlining_latest_provider_quotes(
    tmp_path: Path,
) -> None:
    store, repo, source, index = inputs(tmp_path)
    details = json.loads(index.details_json)
    details["provider_metadata"] = {"regularMarketPrice": "FUTURE_QUOTE_SENTINEL"}
    repo.records[index.snapshot_id] = replace(index, details_json=canonical_json(details).decode())
    run = run_market_regimes(
        uuid4(),
        source.run_id,
        index.snapshot_id,
        MarketRegimeConfig(2, Decimal(".05"), Decimal(".3")),
        store,
        repo,
        calendar=bist_calendar(),
        descriptive=True,
    )
    payload = store.read(run.report)
    report = json.loads(payload)
    assert b"FUTURE_QUOTE_SENTINEL" not in payload
    assert "details_json" not in report["index_snapshot"]
    assert (
        report["index_snapshot"]["fingerprint"] == repo.get_snapshot(index.snapshot_id).fingerprint
    )
