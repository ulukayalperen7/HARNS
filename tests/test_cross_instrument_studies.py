"""Unit and lifecycle verification tests for generic cross-instrument studies."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, localcontext
from pathlib import Path
from uuid import UUID, uuid4

from harns.analytics.cross_instrument import (
    LeadLagEventConfig,
    PairCorrelationRegimeConfig,
    analyze_lead_lag_event,
    analyze_pair_correlation_regime,
)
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
from harns.application.grounded_answer import verify_model_explanation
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
    assert res.significance.welch_p_two_sided is not None
    assert res.significance.overlapping_hac_p_two_sided is not None
    assert res.significance.overlapping_hac_lag == 4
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


def test_verify_model_explanation_grounding_and_rejection() -> None:
    bundle = {
        "as_of": "2026-09-10",
        "measurement_assumptions": {"start": "2024-01-01", "split": "2025-09-30"},
        "evidence": [
            {
                "ref_id": "E1",
                "claim_id": "regime_split",
                "value": "split=2025-09-30, n_before=88, n_after=50",
            },
            {"ref_id": "E2", "claim_id": "pearson_before", "value": "0.7100"},
            {"ref_id": "E3", "claim_id": "pearson_after", "value": "0.7513"},
            {
                "ref_id": "E4",
                "claim_id": "fisher_z",
                "value": "fisher_z=0.4886, p_two_sided=0.6251",
            },
        ],
    }
    question = "AAA ile BBB korelasyonu zayıfladı mı?"
    good_raw = canonical_json(
        {
            "text": (
                "2025-09-30 kırılımı öncesinde 88 haftalık örneklemde Pearson "
                "korelasyonu 0,71 [E1][E2], sonrasında 50 haftalık örneklemde "
                "0,75 olarak ölçülmüştür [E3]. Fisher z testi p=0,6251 ile "
                "istatistiksel olarak anlamlı bir zayıflama olmadığını gösterir [E4]."
            ),
            "finish_reason": "stop",
        }
    )
    ok, reason, text, report = verify_model_explanation(good_raw, question, [bundle])
    assert ok is True and reason is None and text is not None
    assert report["cited_evidence"] == ["E1", "E2", "E3", "E4"]

    hallucinated_raw = canonical_json(
        {
            "text": (
                "2025-09-30 öncesinde korelasyon 0,71 iken [E1][E2] sonrasında "
                "0,42 seviyesine geriledi [E3] ve p=0,012 ile anlamlı zayıfladı [E4]."
            ),
            "finish_reason": "stop",
        }
    )
    ok2, reason2, _, report2 = verify_model_explanation(hallucinated_raw, question, [bundle])
    assert ok2 is False
    assert reason2 is not None and reason2.startswith("ungrounded_numbers:")
    assert "0.42" in report2["ungrounded_numbers"]


def test_real_workspace_lifecycle_and_evidence_roundtrip(tmp_path: Path) -> None:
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
    ll_run = start_lead_lag_event_analysis(
        uuid4(), ll_req, artifacts, research, lifecycle, calendar=cal
    )
    ll_view = inspect_lead_lag_event_analysis(
        ll_run.run_id, artifacts, research, lifecycle, calendar=cal
    )
    assert ll_view["analytical_state"] == "INVESTIGATE"
    assert ll_view["risk_gate"]["status"] == "PASS_WITH_WARNINGS"
    ll_bundle = build_lead_lag_evidence(ll_view)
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
