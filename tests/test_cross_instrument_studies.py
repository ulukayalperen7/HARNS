"""Unit and lifecycle verification tests for generic cross-instrument studies."""

from __future__ import annotations

from copy import deepcopy
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, localcontext
from fractions import Fraction
from math import comb
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from harns.analytics.cross_instrument import (
    LeadLagEventConfig,
    PairCorrelationRegimeConfig,
    analyze_lead_lag_event,
    analyze_pair_correlation_regime,
    exact_binomial_two_sided_p,
)
from harns.application import cross_instrument_study
from harns.application.cross_instrument_study import (
    LeadLagEventRequest,
    PairCorrelationRegimeRequest,
    build_lead_lag_evidence,
    build_pair_correlation_evidence,
    inspect_lead_lag_event_analysis,
    inspect_pair_correlation_regime_analysis,
    start_lead_lag_event_analysis,
    start_pair_correlation_regime_analysis,
    verify_lead_lag_claims,
    verify_pair_correlation_claims,
)
from harns.application.grounded_answer import read_model_commentary, render_answer
from harns.application.snapshots import SnapshotManifest, canonical_json
from harns.data.bist_calendar import bist_calendar
from harns.domain.prices import BASIS, PriceBar
from harns.interfaces.desktop_api import DesktopAPI
from harns.storage.artifacts import LocalArtifacts
from harns.storage.prices import encode_prices
from harns.storage.sqlite_lifecycle import SQLiteLifecycleStore
from harns.storage.sqlite_research import SQLiteResearchStore


def _synthetic_sessions(start: date, count: int) -> tuple[date, ...]:
    days: list[date] = []
    cur = start
    while len(days) < count:
        if cur.weekday() < 5:
            days.append(cur)
        cur += timedelta(days=1)
    return tuple(days)


def _bar(
    day: date, close: Decimal, open_px: Decimal | None = None, inst_id: UUID | None = None
) -> PriceBar:
    op = close if open_px is None else open_px
    return PriceBar(
        instrument_id=inst_id or uuid4(),
        session_date=day,
        timestamp=None,
        timezone="Europe/Istanbul",
        open=op,
        high=max(op, close),
        low=min(op, close),
        close=close,
        volume=Decimal("1000"),
        currency="TRY",
        volume_unit="shares",
        basis=BASIS,
    )


def test_lead_lag_event_overlapping_non_overlapping_and_significance() -> None:
    sessions = _synthetic_sessions(date(2024, 1, 2), 90)
    trig_bars: dict[date, PriceBar] = {}
    targ_bars: dict[date, PriceBar] = {}
    p_a = Decimal("100")
    p_b = Decimal("50")
    with localcontext():
        for idx, day in enumerate(sessions):
            # Create two distinct rally clusters (>8% over 5 sessions) at idx 15..17 and idx 45
            p_a *= Decimal("1.04") if idx in {13, 14, 15, 43, 44, 45} else Decimal("1.001")
            # Target rises slightly after cluster 1, falls after cluster 2
            if 16 <= idx <= 22:
                p_b = p_b * Decimal("1.005")
            elif 46 <= idx <= 50:
                p_b = p_b * Decimal("0.996")
            else:
                p_b = p_b * Decimal("1.001")
            trig_bars[day] = _bar(day, p_a)
            targ_bars[day] = _bar(day, p_b)

    cfg = LeadLagEventConfig(
        start=sessions[0],
        as_of=sessions[-1],
        trigger_lookback=5,
        trigger_threshold=Decimal("0.08"),
        trigger_direction="above",
        forward_horizon=5,
    )
    res = analyze_lead_lag_event("AAA.IS", "BBB.IS", trig_bars, targ_bars, sessions, cfg)
    assert res.forward_window_label == "t+1..t+5"
    assert res.overlapping_summary.event_count >= res.non_overlapping_summary.event_count >= 2
    assert res.overlapping_summary.overlapping_pairs >= 1
    assert res.non_overlapping_summary.overlapping_pairs == 0
    assert res.unconditional_count == len(sessions) - 5
    assert res.significance.significant_at_5pct is None
    assert res.significance.welch_p_two_sided is None
    assert res.significance.overlapping_hac_p_two_sided is None
    assert res.significance.non_overlapping_sign_test_p is None
    with localcontext():
        returns = [
            targ_bars[end].close / targ_bars[start].close - 1
            for start, end in zip(sessions[:-5], sessions[5:], strict=True)
        ]
        baseline = sum(returns, Decimal(0)) / len(returns)
        assert res.unconditional_mean == baseline.quantize(Decimal("0.00000001"))

    legacy = analyze_lead_lag_event(
        "AAA.IS", "BBB.IS", trig_bars, targ_bars, sessions, cfg, legacy_inference=True
    )
    assert legacy.significance.welch_p_two_sided is not None
    assert legacy.significance.overlapping_hac_p_two_sided is not None
    assert legacy.significance.overlapping_hac_lag == 4
    assert legacy.events == res.events
    assert res.non_overlapping_summary.mean_pct_1dp is not None


def test_pair_correlation_regime_weekly_split_and_divergence() -> None:
    sessions = _synthetic_sessions(date(2024, 1, 2), 300)
    bars_a: dict[date, PriceBar] = {}
    bars_b: dict[date, PriceBar] = {}
    pa = Decimal("100")
    pb = Decimal("100")
    split = sessions[150]
    with localcontext():
        for idx, day in enumerate(sessions):
            # High weekly co-movement throughout, but B has negative drift after split!
            shock = Decimal("0.02") if (idx // 5) % 2 == 0 else Decimal("-0.015")
            pa = pa * (Decimal("1") + shock + Decimal("0.002"))
            drift_b = Decimal("0.002") if day <= split else Decimal("-0.006")
            pb = pb * (Decimal("1") + shock + drift_b)
            bars_a[day] = _bar(day, pa)
            bars_b[day] = _bar(day, pb)

    cfg = PairCorrelationRegimeConfig(
        start=sessions[0], split=split, as_of=sessions[-1], frequency="weekly"
    )
    res = analyze_pair_correlation_regime("AAA.IS", "BBB.IS", bars_a, bars_b, sessions, cfg)
    assert res.before_regime.sample_size >= 20
    assert res.after_regime.sample_size >= 20
    assert res.before_regime.pearson_r is not None and res.before_regime.pearson_r > Decimal("0.9")
    assert res.after_regime.pearson_r is not None and res.after_regime.pearson_r > Decimal("0.9")
    assert not res.weakened_statistically
    assert res.instrument_a_performance.post_split_return is not None
    assert res.instrument_b_performance.post_split_return is not None
    assert res.instrument_b_performance.post_split_return < Decimal(0)
    assert res.post_split_return_divergence is not None
    assert res.post_split_return_divergence > Decimal(0)


@pytest.mark.parametrize(
    ("language", "text"),
    [
        ("en", "The return rose 8% [E1] and the count was 31% [E2], proving the strategy works."),
        ("tr", "Getiri %8 artt? [E1], g?zlem say?s? %31 [E2]; strateji ba?ar?s? kesinle?ti."),
    ],
)
def test_prose_cannot_enter_verified_answer(language: str, text: str) -> None:
    catalog = [
        {
            "instruments": ["AAA", "BBB"],
            "as_of": "2026-09-10",
            "conclusion": "Inconclusive",
            "details": [{"field": "return (%)", "value": "-8"}, {"field": "count", "value": 31}],
            "point_in_time_eligible": False,
            "assessment": "INCONCLUSIVE",
            "caveats": [],
            "run_id": "retained-run",
            "evidence_sha256": "retained-digest",
        }
    ]
    raw = canonical_json({"text": text, "finish_reason": "stop"})
    assert read_model_commentary(raw) == text
    with pytest.raises(ValueError):
        render_answer(raw, language, catalog)
    selection = {"sections": [{"study": 1, "details": [1, 2]}]}
    rendered = render_answer(
        canonical_json({"text": canonical_json(selection).decode(), "finish_reason": "stop"}),
        language,
        catalog,
    )
    assert "return (%)` - -8" in rendered and "count` - 31" in rendered
    assert text not in rendered
    selection["sections"][0]["details"] = [3]
    with pytest.raises(ValueError, match="grounded measurement"):
        render_answer(
            canonical_json({"text": canonical_json(selection).decode(), "finish_reason": "stop"}),
            language,
            catalog,
        )


@pytest.mark.parametrize(
    ("positive", "total", "ties"),
    [(0, 0, 0), (0, 8, 8), (3, 10, 7), (0, 1075, 0), (512, 1024, 0), (800, 2500, 30)],
)
def test_exact_sign_probability(positive: int, total: int, ties: int) -> None:
    n = total - ties
    reference = sum(Fraction(comb(n, i), 2**n) for i in range(min(positive, n - positive) + 1))
    assert exact_binomial_two_sided_p(positive, total, ties=ties) == float(min(1, 2 * reference))
    assert exact_binomial_two_sided_p(n - positive, total, ties=ties) == float(
        min(1, 2 * reference)
    )


@pytest.mark.parametrize(("positive", "total", "ties"), [(-1, 5, 0), (5, 5, 1), (0, 1, 2)])
def test_reject_invalid_sign_counts(positive: int, total: int, ties: int) -> None:
    with pytest.raises(ValueError, match="invalid sign counts"):
        exact_binomial_two_sided_p(positive, total, ties=ties)


@pytest.mark.parametrize("version", ["1", "2"])
def test_real_workspace_lifecycle_and_evidence_roundtrip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, version: str
) -> None:
    """Smoke-test full 11-stage lifecycle, evidence commit and deterministic replay."""
    research = SQLiteResearchStore(tmp_path / "harns.sqlite")
    research.migrate()
    lifecycle = SQLiteLifecycleStore(tmp_path / "harns.sqlite")
    artifacts = LocalArtifacts(tmp_path / "artifacts")
    cal = bist_calendar()
    sessions = tuple(cal.sessions(date(2024, 1, 2), date(2024, 8, 1)))

    def _publish_snap(symbol: str, scale: Decimal, drift_after: Decimal) -> SnapshotManifest:
        inst_id = uuid4()
        bars: list[PriceBar] = []
        px = Decimal("100") * scale
        with localcontext():
            for idx, day in enumerate(sessions):
                shock = Decimal("0.03") if idx in {20, 21, 22, 60, 61, 62} else Decimal("0.002")
                if idx > 70:
                    shock += drift_after
                px = px * (Decimal("1") + shock)
                bars.append(_bar(day, px, inst_id=inst_id))
        ref = artifacts.put(encode_prices(tuple(bars)))
        capture_ref = artifacts.put(canonical_json({"provider": "test", "symbol": symbol}))
        snap = SnapshotManifest(
            snapshot_id=uuid4(),
            attempt_id=uuid4(),
            instrument_id=inst_id,
            symbol=symbol,
            capture=capture_ref,
            prices=ref,
            row_count=len(bars),
            details_json=canonical_json(
                {
                    "start": sessions[0].isoformat(),
                    "end_exclusive": (sessions[-1] + timedelta(days=1)).isoformat(),
                    "venue": "XIST",
                    "timezone": "Europe/Istanbul",
                    "dataset_type": "daily_prices",
                    "interval": "1d",
                    "basis": BASIS,
                    "currency": "TRY",
                    "quote_asset": "TRY",
                    "price_unit": "quote-per-share",
                    "provider": "test",
                    "fetched_at": datetime.now(UTC).isoformat(),
                }
            ).decode(),
        )
        return research.publish(snap)

    snap_a = _publish_snap("AAA.IS", Decimal("2"), Decimal("0"))
    snap_b = _publish_snap("BBB.IS", Decimal("1"), Decimal("-0.005"))

    ll_req = LeadLagEventRequest(
        (snap_a.snapshot_id, snap_b.snapshot_id),
        LeadLagEventConfig(sessions[0], sessions[-1], 5, Decimal("0.08"), "above", 5),
        descriptive=True,
    )
    attempt = uuid4()
    with monkeypatch.context() as patch:
        if version == "1":
            patch.setattr(
                cross_instrument_study,
                "LEAD_LAG_POLICY",
                cross_instrument_study._LEGACY_LEAD_LAG_POLICY,
            )
        ll_run = start_lead_lag_event_analysis(
            attempt, ll_req, artifacts, research, lifecycle, calendar=cal
        )
    ll_view = inspect_lead_lag_event_analysis(
        ll_run.run_id, artifacts, research, lifecycle, calendar=cal
    )
    assert ll_view["analytical_state"] == "INVESTIGATE"
    assert ll_view["risk_gate"]["status"] == "PASS_WITH_WARNINGS"
    assert ll_view["result"]["calculation_version"] == version
    reopened = start_lead_lag_event_analysis(
        attempt, ll_req, artifacts, research, lifecycle, calendar=cal
    )
    assert reopened == ll_run
    ll_bundle = build_lead_lag_evidence(ll_view)
    by_claim = {row["claim_id"]: row for row in ll_bundle["evidence"]}
    if version == "1":
        assert "significance_non_overlapping_welch" in by_claim
    else:
        assert by_claim["lead_lag_inference_status"]["value"] == "WITHHELD"
        assert "significance_non_overlapping_welch" not in by_claim
    forged = deepcopy(ll_bundle)
    forged["proposal"]["measurements"]["non_overlapping_mean_pct_1dp"] = "999"
    with pytest.raises(ValueError, match="exact committed measurements"):
        verify_lead_lag_claims(forged, forged["proposal"])
    assert ll_bundle["evidence"][0]["ref_id"] == "E1"
    assert verify_lead_lag_claims(ll_bundle, ll_bundle["proposal"])["verified"] is True

    pc_req = PairCorrelationRegimeRequest(
        (snap_a.snapshot_id, snap_b.snapshot_id),
        PairCorrelationRegimeConfig(sessions[0], sessions[70], sessions[-1], "weekly"),
        descriptive=True,
    )
    pc_run = start_pair_correlation_regime_analysis(
        uuid4(), pc_req, artifacts, research, lifecycle, calendar=cal
    )
    pc_view = inspect_pair_correlation_regime_analysis(
        pc_run.run_id, artifacts, research, lifecycle, calendar=cal
    )
    assert pc_view["analytical_state"] == "INVESTIGATE"
    pc_bundle = build_pair_correlation_evidence(pc_view)
    assert pc_bundle["evidence"][0]["ref_id"] == "E1"
    assert verify_pair_correlation_claims(pc_bundle, pc_bundle["proposal"])["verified"] is True
    assert DesktopAPI is not None
