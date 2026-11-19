"""Stored market diagnostics must reproduce source performance and reject mismatched inputs."""

import importlib.util
import json
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest

from harns.analytics.market_regimes import MarketRegimeConfig
from harns.application.research import CompletedRun
from harns.application.snapshots import SnapshotManifest, canonical_json
from harns.data.bist_calendar import bist_calendar
from harns.storage.artifacts import LocalArtifacts
from harns.storage.prices import decode_prices, encode_prices
from tests.test_research import MemoryResearch
from tests.test_stability_research import performance


def inputs(
    tmp_path: Path, stage: str = "A", descriptive: bool = True
) -> tuple[LocalArtifacts, MemoryResearch, CompletedRun, SnapshotManifest]:
    store, repo, source = performance(tmp_path, stage, descriptive)
    stock = repo.get_snapshot(source.snapshot_ids[0])
    assert stock.prices is not None
    identity = uuid4()
    bars = tuple(
        replace(
            bar,
            instrument_id=identity,
            open=Decimal(100 + 5 * number),
            high=Decimal(120 + 5 * number),
            low=Decimal(90 + 5 * number),
            close=Decimal(110 + 5 * number),
            price_unit="index-points",
            volume_unit="provider-index-activity",
            volume=None,
        )
        for number, bar in enumerate(decode_prices(store.read(stock.prices)))
    )
    details = json.loads(stock.details_json)
    details.update(price_unit="index-points", volume_unit="provider-index-activity")
    index = replace(
        stock,
        snapshot_id=uuid4(),
        attempt_id=uuid4(),
        instrument_id=identity,
        symbol="AUTHORED_INDEX",
        prices=store.put(encode_prices(bars)),
        details_json=canonical_json(details).decode(),
    )
    repo.records[index.snapshot_id] = index
    return store, repo, source, index


@pytest.mark.parametrize("stage", ["A", "B", "C", "D"])
def test_market_diagnostics_preserve_sources_and_unavailable_strategy(
    tmp_path: Path, stage: str
) -> None:
    assert importlib.util.find_spec("harns.application.market_regimes") is not None
    from harns.application.market_regimes import run_market_regimes

    store, repo, source, index = inputs(tmp_path, stage)
    original = store.read(source.report)
    config = MarketRegimeConfig(2, Decimal(".05"), Decimal(".3"))
    attempt = uuid4()
    run = run_market_regimes(
        attempt,
        source.run_id,
        index.snapshot_id,
        config,
        store,
        repo,
        calendar=bist_calendar(),
        descriptive=True,
    )
    assert (
        run_market_regimes(
            attempt,
            source.run_id,
            index.snapshot_id,
            config,
            store,
            repo,
            calendar=bist_calendar(),
            descriptive=True,
        )
        == run
    )
    report = json.loads(store.read(run.report))
    assert report["source_run"] == source.to_dict()
    assert set(run.snapshot_ids) == {*source.snapshot_ids, index.snapshot_id}
    assert report["point_in_time_eligible"] is False
    parent = json.loads(original)
    for name, part in report["periods"].items():
        measured = part["conditional_returns"]
        assert measured["strategy_available"] is (parent["periods"][name]["strategy"] is not None)
        assert sum(row["observations"] for row in measured["groups"]) + measured[
            "unknown_contexts"
        ] == len(part["conditions"])
        assert part["source_blocked_reasons"] == parent["periods"][name]["blocked_reasons"]
    assert store.read(source.report) == original
    assert any(c["trend"] == "rising" for c in report["periods"]["full"]["conditions"])
    with pytest.raises(ValueError, match="conflict"):
        run_market_regimes(
            attempt,
            source.run_id,
            index.snapshot_id,
            replace(config, trend_band=Decimal(".06")),
            store,
            repo,
            calendar=bist_calendar(),
            descriptive=True,
        )


def test_strict_market_reference_stays_blocked(tmp_path: Path) -> None:
    assert importlib.util.find_spec("harns.application.market_regimes") is not None
    from harns.application.market_regimes import run_market_regimes

    store, repo, source, index = inputs(tmp_path, descriptive=False)
    run = run_market_regimes(
        uuid4(),
        source.run_id,
        index.snapshot_id,
        MarketRegimeConfig(2, Decimal(".05"), Decimal(".3")),
        store,
        repo,
        calendar=bist_calendar(),
    )
    report = json.loads(store.read(run.report))
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    assert all(
        part["conditions"] is part["conditional_returns"] is None
        for part in report["periods"].values()
    )


@pytest.mark.parametrize(
    "change,reason",
    [
        ("currency", "market_currency_mismatch"),
        ("unit", "requires_index_price_and_activity_units"),
        ("volume_meta", "requires_index_price_and_activity_units"),
        ("volume_bar", "requires_index_price_and_activity_units"),
    ],
)
def test_incompatible_market_reference_cannot_produce_groups(
    tmp_path: Path, change: str, reason: str
) -> None:
    assert importlib.util.find_spec("harns.application.market_regimes") is not None
    from harns.application.market_regimes import run_market_regimes

    store, repo, source, index = inputs(tmp_path)
    assert index.prices is not None
    details = json.loads(index.details_json)
    bars = decode_prices(store.read(index.prices))
    if change == "currency":
        details.update(currency="EUR", quote_asset="EUR")
        bars = tuple(replace(bar, currency="EUR") for bar in bars)
    elif change == "unit":
        details["price_unit"] = "quote-per-share"
        bars = tuple(replace(bar, price_unit="quote-per-share") for bar in bars)
    elif change == "volume_meta":
        details["volume_unit"] = "shares"
    else:
        bars = tuple(replace(bar, volume_unit="shares") for bar in bars)
    repo.records[index.snapshot_id] = replace(
        index, prices=store.put(encode_prices(bars)), details_json=canonical_json(details).decode()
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
    assert reason in report["blocked_reasons"]
    assert all(part["conditional_returns"] is None for part in report["periods"].values())


def test_bad_future_index_bar_cannot_change_research_context(tmp_path: Path) -> None:
    assert importlib.util.find_spec("harns.application.market_regimes") is not None
    from harns.application.market_regimes import run_market_regimes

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
    assert index.prices is not None
    bars = decode_prices(store.read(index.prices))
    repo.records[index.snapshot_id] = replace(
        index, prices=store.put(encode_prices((*bars[:-1], replace(bars[-1], currency="EUR"))))
    )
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
    assert after["periods"]["research"] == before["periods"]["research"]
    assert after["periods"]["out_of_sample"]["conditional_returns"] is None


def test_forged_performance_cannot_publish_market_diagnostics(tmp_path: Path) -> None:
    from harns.application.market_regimes import run_market_regimes

    store, repo, source, index = inputs(tmp_path)
    report = json.loads(store.read(source.report))
    report["periods"]["full"]["strategy"]["total_return"] = "99999"
    repo.runs[source.run_id] = replace(source, report=store.put(canonical_json(report)))
    before_runs, before_files = set(repo.runs), set(tmp_path.rglob("*"))
    with pytest.raises(ValueError, match="reproduction"):
        run_market_regimes(
            uuid4(),
            source.run_id,
            index.snapshot_id,
            MarketRegimeConfig(2, Decimal(".05"), Decimal(".3")),
            store,
            repo,
            calendar=bist_calendar(),
            descriptive=True,
        )
    assert set(repo.runs) == before_runs and set(tmp_path.rglob("*")) == before_files


def test_wrong_snapshot_identity_is_rejected_before_publication(tmp_path: Path) -> None:
    from harns.application.market_regimes import run_market_regimes

    store, repo, source, index = inputs(tmp_path)
    repo.records[index.snapshot_id] = replace(index, snapshot_id=uuid4())
    before = set(repo.runs)
    with pytest.raises(ValueError, match="snapshot identity"):
        run_market_regimes(
            uuid4(),
            source.run_id,
            index.snapshot_id,
            MarketRegimeConfig(2, Decimal(".05"), Decimal(".3")),
            store,
            repo,
            calendar=bist_calendar(),
            descriptive=True,
        )
    assert set(repo.runs) == before


def test_output_bound_precedes_completed_run_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import harns.application.market_regimes as service

    store, repo, source, index = inputs(tmp_path)
    before = set(repo.runs)
    monkeypatch.setattr(service, "MAX_REPORT_BYTES", 1)
    with pytest.raises(ValueError, match="size limit"):
        service.run_market_regimes(
            uuid4(),
            source.run_id,
            index.snapshot_id,
            MarketRegimeConfig(2, Decimal(".05"), Decimal(".3")),
            store,
            repo,
            calendar=bist_calendar(),
            descriptive=True,
        )
    assert set(repo.runs) == before
