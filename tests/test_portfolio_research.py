"""Fixed-capital portfolios preserve exact source ledgers and all-sleeve availability."""

import importlib.util
import json
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from harns.application.snapshots import canonical_json
from harns.data.bist_calendar import bist_calendar
from tests.test_stability_research import performance


@pytest.mark.parametrize("stage", ["A", "B", "C", "D"])
def test_single_sleeve_matches_verified_performance_and_retry(tmp_path: Path, stage: str) -> None:
    assert importlib.util.find_spec("harns.application.portfolio_research") is not None
    from harns.application.portfolio_research import run_portfolio

    store, repo, source = performance(tmp_path, stage)
    original = store.read(source.report)
    attempt = uuid4()
    run = run_portfolio(
        attempt, (source.run_id,), store, repo, calendar=bist_calendar(), descriptive=True
    )
    report, parent = json.loads(store.read(run.report)), json.loads(original)
    assert report["point_in_time_eligible"] is False
    assert report["initial_cash"] == parent["initial_cash"]
    assert report["source_runs"] == [source.to_dict()]
    raw = json.loads(store.read(repo.runs[UUID(parent["source_run"]["run_id"])].report))
    assert report["execution_parameters"] == raw.get("inherited_execution", raw["parameters"])
    assert report["sleeves"] == [
        {
            "source_run_id": str(source.run_id),
            "instrument_id": str(repo.get_snapshot(source.snapshot_ids[0]).instrument_id),
            "strategy_parameters": raw["parameters"],
        }
    ]
    for name, part in report["periods"].items():
        assert part["strategy"] == parent["periods"][name]["strategy"]
        assert part["buy_and_hold"] == parent["periods"][name]["buy_and_hold"]
    assert (
        run_portfolio(
            attempt, (source.run_id,), store, repo, calendar=bist_calendar(), descriptive=True
        )
        == run
    )
    assert store.read(source.report) == original


def test_forged_source_rejected_before_any_publication(tmp_path: Path) -> None:
    assert importlib.util.find_spec("harns.application.portfolio_research") is not None
    from harns.application.portfolio_research import run_portfolio

    store, repo, source = performance(tmp_path, "A")
    parent = json.loads(store.read(source.report))
    parent["periods"]["full"]["strategy"]["total_return"] = "98765"
    repo.runs[source.run_id] = replace(source, report=store.put(canonical_json(parent)))
    before, files = set(repo.runs), set(tmp_path.rglob("*"))
    with pytest.raises(ValueError, match="reproduction"):
        run_portfolio(
            uuid4(), (source.run_id,), store, repo, calendar=bist_calendar(), descriptive=True
        )
    assert set(repo.runs) == before and set(tmp_path.rglob("*")) == files


def test_strict_missing_sleeve_is_not_replaced_with_cash(tmp_path: Path) -> None:
    assert importlib.util.find_spec("harns.application.portfolio_research") is not None
    from harns.application.portfolio_research import run_portfolio

    store, repo, source = performance(tmp_path, "A", False)
    run = run_portfolio(uuid4(), (source.run_id,), store, repo, calendar=bist_calendar())
    report = json.loads(store.read(run.report))
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    assert all(p["strategy"] is None for p in report["periods"].values())
    assert all(
        p["strategy_unavailable_sources"] == [str(source.run_id)]
        for p in report["periods"].values()
    )


def test_duplicate_sources_rejected(tmp_path: Path) -> None:
    assert importlib.util.find_spec("harns.application.portfolio_research") is not None
    from harns.application.portfolio_research import run_portfolio

    store, repo, source = performance(tmp_path, "A")
    before = set(repo.runs)
    with pytest.raises(ValueError, match="distinct"):
        run_portfolio(
            uuid4(),
            (source.run_id, source.run_id),
            store,
            repo,
            calendar=bist_calendar(),
            descriptive=True,
        )
    assert set(repo.runs) == before


@pytest.mark.parametrize("include_holdings", [False, True])
def test_two_stocks_sum_actual_capital_equity_and_trade_ledgers(
    tmp_path: Path, include_holdings: bool
) -> None:
    from harns.application.portfolio_research import run_portfolio

    store, repo, first = performance(tmp_path, "A")
    _, second_repo, second = performance(tmp_path, "A")
    repo.records.update(second_repo.records)
    repo.runs.update(second_repo.runs)
    attempt = uuid4()
    run = run_portfolio(
        attempt,
        (first.run_id, second.run_id),
        store,
        repo,
        calendar=bist_calendar(),
        descriptive=True,
        include_holdings=include_holdings,
    )
    report, single = (json.loads(store.read(r.report)) for r in (run, first))
    assert Decimal(report["initial_cash"]) == 2000
    assert report["sleeve_count"] == 2
    for name, period in report["periods"].items():
        for kind in ("strategy", "buy_and_hold"):
            aggregate, original = period[kind], single["periods"][name][kind]
            assert aggregate["total_return"] == original["total_return"]
            assert aggregate["closed_trades"] == 2 * original["closed_trades"]
            assert aggregate["close_exposure_fraction"] == original["close_exposure_fraction"]
            assert Decimal(aggregate["total_commission"]) == 2 * Decimal(
                original["total_commission"]
            )
    assert (
        run_portfolio(
            attempt,
            (second.run_id, first.run_id),
            store,
            repo,
            calendar=bist_calendar(),
            descriptive=True,
            include_holdings=include_holdings,
        )
        == run
    )


def test_same_traded_instrument_cannot_be_counted_twice(tmp_path: Path) -> None:
    from harns.analytics.performance import PerformanceConfig
    from harns.application.performance_research import run_performance
    from harns.application.portfolio_research import run_portfolio

    store, repo, first = performance(tmp_path, "A")
    parent = json.loads(store.read(first.report))
    second = run_performance(
        uuid4(),
        UUID(parent["source_run"]["run_id"]),
        PerformanceConfig(252, None),
        store,
        repo,
        calendar=bist_calendar(),
        descriptive=True,
    )
    before = set(repo.runs)
    with pytest.raises(ValueError, match="distinct traded instruments"):
        run_portfolio(
            uuid4(),
            (first.run_id, second.run_id),
            store,
            repo,
            calendar=bist_calendar(),
            descriptive=True,
        )
    assert set(repo.runs) == before


def test_output_limit_precedes_run_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import harns.application.portfolio_research as service

    store, repo, source = performance(tmp_path, "A")
    before = set(repo.runs)
    monkeypatch.setattr(service, "MAX_REPORT_BYTES", 1)
    with pytest.raises(ValueError, match="size limit"):
        service.run_portfolio(
            uuid4(),
            (source.run_id,),
            store,
            repo,
            calendar=bist_calendar(),
            descriptive=True,
        )
    assert set(repo.runs) == before


@pytest.mark.parametrize("include_holdings", [False, True])
def test_missing_stock_path_blocks_whole_strategy_without_dropping_member(
    tmp_path: Path, include_holdings: bool
) -> None:
    from harns.analytics.performance import PerformanceConfig
    from harns.application.backtest_research import run_sma_backtest
    from harns.application.performance_research import run_performance
    from harns.application.portfolio_research import run_portfolio
    from harns.storage.prices import decode_prices, encode_prices
    from tests.test_backtest_research import fixture

    store, repo, first = performance(tmp_path, "A")
    _, second_repo, snapshot, config = fixture(tmp_path)
    assert snapshot.prices is not None
    bars = decode_prices(store.read(snapshot.prices))
    damaged = replace(
        snapshot,
        row_count=len(bars) - 1,
        prices=store.put(
            encode_prices(tuple(bar for bar in bars if str(bar.session_date) != "2026-01-07"))
        ),
    )
    second_repo.records[damaged.snapshot_id] = damaged
    source = run_sma_backtest(
        uuid4(),
        damaged.snapshot_id,
        config,
        store,
        second_repo,
        calendar=bist_calendar(),
        descriptive=True,
    )
    second = run_performance(
        uuid4(),
        source.run_id,
        PerformanceConfig(252, None),
        store,
        second_repo,
        calendar=bist_calendar(),
        descriptive=True,
    )
    repo.records.update(second_repo.records)
    repo.runs.update(second_repo.runs)
    run = run_portfolio(
        uuid4(),
        (first.run_id, second.run_id),
        store,
        repo,
        calendar=bist_calendar(),
        descriptive=True,
        include_holdings=include_holdings,
    )
    report = json.loads(store.read(run.report))
    assert report["sleeve_count"] == 2 and Decimal(report["initial_cash"]) == 2000
    assert report["periods"]["full"]["strategy"] is None
    assert report["periods"]["full"]["strategy_equity"] is None
    assert report["periods"]["full"]["strategy_unavailable_sources"] == [str(second.run_id)]
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"

    if include_holdings:
        assert report["periods"]["full"]["strategy_holdings"] is None


def test_incompatible_performance_conventions_rejected(tmp_path: Path) -> None:
    from harns.analytics.performance import PerformanceConfig
    from harns.application.performance_research import run_performance
    from harns.application.portfolio_research import run_portfolio

    store, repo, first = performance(tmp_path, "A")
    _, second_repo, previous = performance(tmp_path, "A")
    parent = json.loads(store.read(previous.report))
    second = run_performance(
        uuid4(),
        UUID(parent["source_run"]["run_id"]),
        PerformanceConfig(252, Decimal(0)),
        store,
        second_repo,
        calendar=bist_calendar(),
        descriptive=True,
    )
    repo.records.update(second_repo.records)
    repo.runs.update(second_repo.runs)
    before = set(repo.runs)
    with pytest.raises(ValueError, match="conventions"):
        run_portfolio(
            uuid4(),
            (first.run_id, second.run_id),
            store,
            repo,
            calendar=bist_calendar(),
            descriptive=True,
        )
    assert set(repo.runs) == before


@pytest.mark.parametrize("change", ["commission", "slippage", "stop", "sma"])
def test_execution_and_sma_conventions_must_match(tmp_path: Path, change: str) -> None:
    from harns.analytics.performance import PerformanceConfig
    from harns.application.backtest_research import run_sma_backtest
    from harns.application.performance_research import run_performance
    from harns.application.portfolio_research import run_portfolio
    from tests.test_backtest_research import fixture

    store, repo, first = performance(tmp_path, "A")
    _, second_repo, snapshot, config = fixture(tmp_path)
    if change == "commission":
        config = replace(config, execution=replace(config.execution, commission_bps=Decimal(10)))
    elif change == "slippage":
        config = replace(config, execution=replace(config.execution, slippage_bps=Decimal(10)))
    elif change == "stop":
        config = replace(
            config, execution=replace(config.execution, stop_loss_fraction=Decimal(".1"))
        )
    else:
        config = replace(config, fast_period=1)
    source = run_sma_backtest(
        uuid4(),
        snapshot.snapshot_id,
        config,
        store,
        second_repo,
        calendar=bist_calendar(),
        descriptive=True,
    )
    second = run_performance(
        uuid4(),
        source.run_id,
        PerformanceConfig(252, None),
        store,
        second_repo,
        calendar=bist_calendar(),
        descriptive=True,
    )
    repo.records.update(second_repo.records)
    repo.runs.update(second_repo.runs)
    before = set(repo.runs)
    with pytest.raises(ValueError, match="execution"):
        run_portfolio(
            uuid4(),
            (first.run_id, second.run_id),
            store,
            repo,
            calendar=bist_calendar(),
            descriptive=True,
        )
    assert set(repo.runs) == before


def test_opt_in_holdings_keep_default_report_and_attempt_meaning(tmp_path: Path) -> None:
    from harns.application.portfolio_research import run_portfolio

    store, repo, source = performance(tmp_path, "A")
    default = run_portfolio(
        uuid4(), (source.run_id,), store, repo, calendar=bist_calendar(), descriptive=True
    )
    original = store.read(default.report)
    assert "holdings_policy" not in json.loads(original)
    attempt = uuid4()
    measured = run_portfolio(
        attempt,
        (source.run_id,),
        store,
        repo,
        calendar=bist_calendar(),
        descriptive=True,
        include_holdings=True,
    )
    report = json.loads(store.read(measured.report))
    assert report["holdings_policy"] == "closing_long_only_marks_not_shared_risk_enforcement"
    for part in report["periods"].values():
        for kind in ("strategy", "buy_and_hold"):
            diagnostics = part[kind + "_holdings"]
            assert len(diagnostics["closing_cash"]) == len(part["sessions"])
            assert all(0 <= Decimal(x) <= 1 for x in diagnostics["closing_invested_fraction"])
    assert store.read(default.report) == original
    baseline = dict(report)
    baseline.pop("holdings_policy")
    baseline.pop("holdings_calculation_version")
    baseline["warnings"] = baseline["warnings"][:-4]
    for part in baseline["periods"].values():
        part.pop("strategy_holdings")
        part.pop("buy_and_hold_holdings")
    assert canonical_json(baseline) == original
    assert (
        run_portfolio(
            attempt,
            (source.run_id,),
            store,
            repo,
            calendar=bist_calendar(),
            descriptive=True,
            include_holdings=True,
        )
        == measured
    )
    with pytest.raises(ValueError):
        run_portfolio(
            attempt, (source.run_id,), store, repo, calendar=bist_calendar(), descriptive=True
        )


def test_strict_holdings_are_unavailable_instead_of_zero(tmp_path: Path) -> None:
    from harns.application.portfolio_research import run_portfolio

    store, repo, source = performance(tmp_path, "A", False)
    run = run_portfolio(
        uuid4(), (source.run_id,), store, repo, calendar=bist_calendar(), include_holdings=True
    )
    report = json.loads(store.read(run.report))
    assert all(part["strategy_holdings"] is None for part in report["periods"].values())


def test_risk_policy_is_pinned_and_unknown_sources_gate_status(tmp_path: Path) -> None:
    from harns.analytics.portfolio import PortfolioRiskPolicy
    from harns.application.portfolio_research import run_portfolio

    store, repo, source = performance(tmp_path, "A", descriptive=False)
    attempt = uuid4()
    policy = PortfolioRiskPolicy(max_closing_positions=0)
    run = run_portfolio(
        attempt, (source.run_id,), store, repo, calendar=bist_calendar(), risk_policy=policy
    )
    report = json.loads(store.read(run.report))
    assert report["risk_status"] == "UNKNOWN"
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    assert report["assessment"] == "BLOCKED_BY_DATA_QUALITY"
    assert all(p["strategy_risk"]["status"] == "UNKNOWN" for p in report["periods"].values())
    assert (
        run_portfolio(
            attempt, (source.run_id,), store, repo, calendar=bist_calendar(), risk_policy=policy
        )
        == run
    )
    with pytest.raises(ValueError):
        run_portfolio(
            attempt,
            (source.run_id,),
            store,
            repo,
            calendar=bist_calendar(),
            risk_policy=PortfolioRiskPolicy(max_closing_positions=1),
        )


def test_closing_risk_breach_gates_descriptive_report(tmp_path: Path) -> None:
    from harns.analytics.portfolio import PortfolioRiskPolicy
    from harns.application.portfolio_research import run_portfolio

    store, repo, source = performance(tmp_path, "A")
    run = run_portfolio(
        uuid4(),
        (source.run_id,),
        store,
        repo,
        calendar=bist_calendar(),
        descriptive=True,
        risk_policy=PortfolioRiskPolicy(max_closing_positions=0),
    )
    report = json.loads(store.read(run.report))
    assert report["risk_status"] == "BREACHED"
    assert report["assessment"] == "BLOCKED_BY_RISK_POLICY"
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    assert report["periods"]["full"]["strategy_risk"]["breaches"]
    assert report["risk_policy"]["max_closing_positions"] == 0
