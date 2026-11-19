"""Stored descriptive FX/stock relationships use explicit pinned synthetic inputs."""

import json
from dataclasses import replace
from datetime import UTC, date, datetime, time
from decimal import Decimal, localcontext
from pathlib import Path
from typing import Any
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest

from harns.application.fx_stock_research import (
    FxStockResearchConfig,
    _close_at,
    run_fx_stock_relationship,
)
from harns.application.macro import import_cbrt_fx
from harns.application.macro_context import MacroContextConfig, build_macro_context
from harns.application.research import replay_run
from harns.application.snapshots import SnapshotManifest, canonical_json
from harns.data.bist_calendar import bist_calendar
from harns.domain.prices import BASIS, PriceBar
from harns.storage.artifacts import ArtifactError, LocalArtifacts
from harns.storage.prices import decode_prices, encode_prices
from tests.test_cbrt import bulletin
from tests.test_research import MemoryResearch


def inputs(tmp_path: Path, *, descriptive: bool = True, missing: int | None = None):  # type: ignore[no-untyped-def]
    store, repo = LocalArtifacts(tmp_path), MemoryResearch()
    identity = uuid4()
    bars = tuple(
        PriceBar(
            identity,
            date(2026, 9, day),
            None,
            "Europe/Istanbul",
            Decimal(value),
            Decimal(value),
            Decimal(value),
            Decimal(value),
            Decimal(100),
            "TRY",
            "shares",
            BASIS,
        )
        for day, value in ((8, 100), (9, 110), (10, 99), (11, 120))
    )
    details = dict(
        dataset_type="daily_prices",
        venue="XIST",
        timezone="Europe/Istanbul",
        interval="1d",
        basis=BASIS,
        price_unit="quote-per-share",
        currency="TRY",
        quote_asset="TRY",
        start="2026-09-08",
        end_exclusive="2026-09-12",
        fetched_at="2026-11-19T00:00:00+00:00",
    )
    snap = SnapshotManifest(
        uuid4(),
        uuid4(),
        identity,
        "SYNTH.IS",
        store.put(b"synthetic"),
        store.put(encode_prices(bars)),
        len(bars),
        json.dumps(details),
    )
    repo.records[snap.snapshot_id] = snap
    manifests = []
    for day, rate in ((8, b"2.0000"), (9, b"2.5000"), (10, b"2.1000"), (11, b"2.4000")):
        if day == missing:
            continue
        payload = (
            bulletin()
            .replace(b"10.09.2026", f"{day:02}.09.2026".encode())
            .replace(b"09/10/2026", f"09/{day:02}/2026".encode())
            .replace(b"2.1000", rate)
            .replace(b"2.2000", rate)
        )
        manifests.append(
            import_cbrt_fx(
                payload, date(2026, 9, day), datetime(2026, 11, 19, tzinfo=UTC), store
            ).to_dict()
        )
    index = canonical_json(
        dict(
            schema_version="1",
            manifests=manifests,
            unavailable=[]
            if missing is None
            else [dict(date=f"2026-09-{missing:02}", reason="HTTP404")],
        )
    )
    cutoff = datetime(2026, 9, 11, 16, tzinfo=UTC)
    macro = build_macro_context(
        index,
        MacroContextConfig(date(2026, 9, 8), cutoff, time(15) if descriptive else None),
        store,
        descriptive=descriptive,
    )
    config = FxStockResearchConfig(
        date(2026, 9, 9),
        cutoff,
        minimum_pairs=2,
        assumed_full_close_time=time(18) if descriptive else None,
        assumed_half_close_time=time(13) if descriptive else None,
    )
    return store, repo, snap, macro.report, config


def execute(
    data: tuple[Any, ...], *, descriptive: bool = True, calendar: Any = None, attempt: Any = None
) -> dict[str, Any]:
    store, repo, snap, macro, config = data
    run = run_fx_stock_relationship(
        attempt or uuid4(),
        snap.snapshot_id,
        macro,
        config,
        store,
        repo,
        calendar=calendar or bist_calendar(),
        descriptive=descriptive,
    )
    return json.loads(store.read(run.report))  # type: ignore[no-any-return]


def test_descriptive_pairs_warmup_pins_and_retry(tmp_path: Path) -> None:
    data = inputs(tmp_path)
    attempt = uuid4()
    report = execute(data, attempt=attempt)
    assert execute(data, attempt=attempt) == report
    assert len(data[1].runs) == 1
    assert report["analytical_state"] == "INVESTIGATE"
    assert report["measurements"]["pair_count"] == 3
    assert report["measurements"]["pairs"][0]["previous_date"] == "2026-09-08"
    assert report["measurements"]["pairs"][0]["fx_return"] == "0.25"
    assert report["macro_context"] == vars(data[3])
    assert report["calendar"]["digest"] == bist_calendar().digest
    with pytest.raises(ValueError, match="conflict"):
        execute((*data[:4], replace(data[4], currency="EUR")), attempt=attempt)


def test_strict_no_measurements_and_mode_mismatch(tmp_path: Path) -> None:
    data = inputs(tmp_path, descriptive=False)
    report = execute(data, descriptive=False)
    assert report["measurements"] is None
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    with pytest.raises(ValueError, match="mode"):
        execute(data)
    descriptive_data = inputs(tmp_path / "descriptive")
    with pytest.raises(ValueError, match="mode"):
        execute((*descriptive_data[:4], data[4]), descriptive=False)


def test_missing_fx_does_not_bridge_adjacent_sessions(tmp_path: Path) -> None:
    data = inputs(tmp_path, missing=9)
    report = execute(data)
    assert report["measurements"]["pair_count"] == 1
    assert report["measurements"]["reason"] == "insufficient_sample"
    assert report["measurements"]["exclusions"][0]["reasons"] == ["missing_fx_current"]
    assert report["measurements"]["exclusions"][1]["reasons"] == ["missing_fx_previous"]
    assert report["fx_source_state"]["unavailable"][0]["reason"] == "HTTP404"


@pytest.mark.parametrize(
    "field,value",
    [("currency", "USD"), ("price_unit", "index-points"), ("basis", "other"), ("venue", "XOTHER")],
)
def test_source_semantics_gate(tmp_path: Path, field: str, value: str) -> None:
    data = inputs(tmp_path)
    details = json.loads(data[2].details_json)
    details[field] = value
    data[1].records[data[2].snapshot_id] = replace(data[2], details_json=json.dumps(details))
    assert execute(data)["measurements"] is None


def test_rejected_prices_stay_blocked(tmp_path: Path) -> None:
    data = inputs(tmp_path)
    data[1].records[data[2].snapshot_id] = replace(data[2], prices=None, row_count=0)
    report = execute(data)
    assert "rejected_price_snapshot" in report["blocked_reasons"]
    assert report["measurements"] is None


def test_macro_cutoff_and_start_must_cover_exact_question(tmp_path: Path) -> None:
    data = inputs(tmp_path)
    with pytest.raises(ValueError, match="cutoff"):
        execute((*data[:4], replace(data[4], as_of=datetime(2026, 9, 11, 15, tzinfo=UTC))))
    with pytest.raises(ValueError, match="start"):
        execute((*data[:4], replace(data[4], start=date(2026, 9, 7))))


def test_intraday_final_bar_excluded_before_quality_validation_and_half_day_admitted(
    tmp_path: Path,
) -> None:
    data = inputs(tmp_path)
    config = replace(data[4], assumed_full_close_time=time(20))
    bounded = (*data[:4], config)
    before = execute(bounded)
    assert before["measurements"]["pair_count"] == 2
    bars = decode_prices(data[0].read(data[2].prices))
    mutated = tuple(
        replace(bar, close=Decimal(-1)) if bar.session_date.day == 11 else bar for bar in bars
    )
    data[1].records[data[2].snapshot_id] = replace(
        data[2], prices=data[0].put(encode_prices(mutated))
    )
    assert execute(bounded) == before
    data[1].records[data[2].snapshot_id] = data[2]
    half = replace(bist_calendar(), half_days=frozenset({date(2026, 9, 11)}))
    assert execute(bounded, calendar=half)["measurements"]["pair_count"] == 3


def test_corruption_fails_recompute_and_stored_replay_is_independent(tmp_path: Path) -> None:
    data = inputs(tmp_path)
    report = execute(data)
    run = next(iter(data[1].runs.values()))
    (tmp_path / data[3].key).unlink()
    assert replay_run(run.run_id, data[0], data[1]) == report
    with pytest.raises(ArtifactError):
        execute(data)
    (tmp_path / run.report.key).write_bytes(b"{}")
    with pytest.raises(ArtifactError):
        replay_run(run.run_id, data[0], data[1])


@pytest.mark.parametrize(
    "changes",
    [
        {"currency": "GBP"},
        {"currency": []},
        {"minimum_pairs": True},
        {"minimum_pairs": 1},
        {"as_of": datetime(2026, 9, 11)},
        {"assumed_full_close_time": time(18, tzinfo=UTC)},
    ],
)
def test_invalid_config_rejected(tmp_path: Path, changes: dict[str, Any]) -> None:
    data = inputs(tmp_path)
    with pytest.raises(ValueError):
        replace(data[4], **changes)


@pytest.mark.parametrize(
    "day,clock", [(date(2026, 3, 8), time(2, 30)), (date(2026, 11, 1), time(1, 30))]
)
def test_ambiguous_and_nonexistent_close_assumptions_fail(day: date, clock: time) -> None:
    with pytest.raises(ValueError, match="ambiguous or nonexistent"):
        _close_at(day, clock, ZoneInfo("America/New_York"))


@pytest.mark.parametrize("change", ["count", "identity", "duplicate", "negative", "unexpected"])
def test_stock_quality_blocks_are_preserved(tmp_path: Path, change: str) -> None:
    data = inputs(tmp_path)
    bars = list(decode_prices(data[0].read(data[2].prices)))
    if change == "identity":
        bars[0] = replace(bars[0], instrument_id=uuid4())
    elif change == "duplicate":
        bars.append(bars[0])
    elif change == "negative":
        bars[0] = replace(bars[0], close=Decimal(-1))
    elif change == "unexpected":
        bars[0] = replace(bars[0], session_date=date(2026, 9, 6))
    data[1].records[data[2].snapshot_id] = replace(
        data[2],
        prices=data[0].put(encode_prices(tuple(bars))),
        row_count=len(bars) + (1 if change == "count" else 0),
    )
    if change in {"count", "identity", "duplicate"}:
        with pytest.raises(ValueError):
            execute(data)
    else:
        assert execute(data)["measurements"] is None


def test_context_forgery_and_changed_pinned_ref_cannot_reuse_attempt(tmp_path: Path) -> None:
    data = inputs(tmp_path)
    attempt = uuid4()
    execute(data, attempt=attempt)
    packet = json.loads(data[0].read(data[3]))
    packet["observations"][0]["quotes"][0]["buying_per_unit"] = "999"
    forged = data[0].put(canonical_json(packet))
    with pytest.raises(ValueError, match="reproduced"):
        execute((*data[:3], forged, data[4]))
    packet = json.loads(data[0].read(data[3]))
    index = json.loads(data[0].read(type(data[3])(**packet["source_index"])))
    index["manifests"] = index["manifests"][1:]
    macro = build_macro_context(
        canonical_json(index),
        MacroContextConfig(date(2026, 9, 8), data[4].as_of, time(15)),
        data[0],
        descriptive=True,
    )
    with pytest.raises(ValueError, match="conflict"):
        execute((*data[:3], macro.report, data[4]), attempt=attempt)


def test_missing_stock_observation_excludes_both_adjacent_pairs(tmp_path: Path) -> None:
    data = inputs(tmp_path)
    bars = tuple(
        bar for bar in decode_prices(data[0].read(data[2].prices)) if bar.session_date.day != 9
    )
    data[1].records[data[2].snapshot_id] = replace(
        data[2],
        prices=data[0].put(encode_prices(bars)),
        row_count=len(bars),
    )
    report = execute(data)
    assert report["measurements"]["pair_count"] == 1
    assert "2026-09-09" in report["calendar_coverage"]["missing_sessions"]
    assert report["measurements"]["exclusions"][1]["reasons"] == ["missing_stock_previous"]


def test_report_decimal_serialization_is_independent_of_ambient_context(tmp_path: Path) -> None:
    data = inputs(tmp_path)
    bars = tuple(
        replace(
            bar,
            open=Decimal(10**20 + index),
            high=Decimal(10**20 + index),
            low=Decimal(10**20 + index),
            close=Decimal(10**20 + index),
        )
        for index, bar in enumerate(decode_prices(data[0].read(data[2].prices)))
    )
    data[1].records[data[2].snapshot_id] = replace(
        data[2],
        prices=data[0].put(encode_prices(bars)),
    )
    expected = execute(data)
    with localcontext() as context:
        context.capitals = 0
        context.prec = 3
        assert execute(data) == expected


def test_fx_is_normalized_and_only_legitimate_session_dates_are_selected(tmp_path: Path) -> None:
    data = inputs(tmp_path)
    bars = tuple(
        bar for bar in decode_prices(data[0].read(data[2].prices)) if bar.session_date.day != 9
    )
    data[1].records[data[2].snapshot_id] = replace(
        data[2], prices=data[0].put(encode_prices(bars)), row_count=len(bars)
    )
    calendar = replace(bist_calendar(), closed_days=frozenset({date(2026, 9, 9)}))
    report = execute((*data[:4], replace(data[4], currency="EUR")), calendar=calendar)
    assert report["measurements"]["pair_count"] == 2
    assert report["measurements"]["pairs"][0]["previous_date"] == "2026-09-08"
    assert report["measurements"]["mean_fx_return"] == "0"
    assert report["measurements"]["reason"] == "zero_variance"
    assert report["fx_level_unit"] == "TRY_per_one_foreign_currency"
    assert report["fx_source_state"]["excluded_from_session_grid"] == [
        {"date": "2026-09-09", "reason": "outside_completed_stock_session_grid"}
    ]
