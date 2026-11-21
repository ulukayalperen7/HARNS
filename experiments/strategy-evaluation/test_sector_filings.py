from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace

from harns.domain.course_cohort import CourseMember

from . import sector_filings


def test_prior_trend_excludes_anchor_and_requires_complete_calendar_window():
    sessions = tuple(date(2026, 1, 1) + timedelta(days=n) for n in range(22))
    prices = {day: Decimal(100 + i) for i, day in enumerate(sessions)}
    prices[sessions[-1]] = Decimal(1)
    assert sector_filings.prior_trend(prices, sessions, sessions[-1]) == "up"
    del prices[sessions[10]]
    assert sector_filings.prior_trend(prices, sessions, sessions[-1]) == "unknown"


def test_same_sector_peers_and_missing_horizons(monkeypatch):
    monkeypatch.setattr(
        sector_filings,
        "declared_course_members",
        lambda: (CourseMember("A", "X"), CourseMember("B", "X"), CourseMember("C", "Y")),
    )
    sessions = tuple(date(2025, 12, 1) + timedelta(days=n) for n in range(40))
    prices = {
        "A": {day: Decimal(100) for day in sessions},
        "B": {day: Decimal(100 + 5 * i) for i, day in enumerate(sessions)},
    }
    result = sector_filings.sector_results(prices, sessions)
    assert result["Y"]["reason"] == "no_same_sector_peer"
    parts = result["X"]["windows"]["20"]
    assert parts["in_sample"]["events"][0]["outcomes"][-1]["relative_return"] is None
    assert parts["out_of_sample"]["events"][0]["symbol"] == "A"


def test_financial_group_keeps_partial_benchmark_and_excludes_annual_only(monkeypatch):
    sessions = tuple(date(2026, 1, 1) + timedelta(days=n) for n in range(22))
    prices = {day: Decimal(100 - i) for i, day in enumerate(sessions)}
    store = SimpleNamespace(read=lambda ref: b"")
    monkeypatch.setattr(sector_filings, "artifact_ref", lambda v: v)
    monkeypatch.setattr(
        sector_filings,
        "parse_kap_financial",
        lambda raw, key: SimpleNamespace(issuer_path="issuer", key=key),
    )
    monkeypatch.setattr(
        sector_filings, "normalize_reported_facts", lambda e: SimpleNamespace(facts=e.key)
    )

    def metrics(key, **_):
        current = SimpleNamespace(period_basis="quarter" if key == 1 else "annual")
        comparison = SimpleNamespace(
            name="net_profit_margin", current=current, difference=Decimal(".01")
        )
        return SimpleNamespace(comparisons=[comparison])

    monkeypatch.setattr(sector_filings, "calculate_reported_metrics", metrics)
    report = {
        "parameters": {"horizons": [5]},
        "disclosures": [
            {"disclosure_id": i, "issuer_path": "issuer", "capture": {"digest": "a"}}
            for i in (1, 2)
        ],
        "measurements": {
            "events": [
                {
                    "disclosure_id": i,
                    "anchor_session": sessions[-1].isoformat(),
                    "outcomes": [
                        {
                            "horizon": 5,
                            "stock_return": ".1",
                            "benchmark_difference": None,
                            "sector_difference": "0",
                        }
                    ],
                }
                for i in (1, 2)
            ]
        },
    }
    result = sector_filings.filing_results(report, store, prices, sessions)
    assert result["filings"][1]["reason"]
    (group,) = result["observed_groups"]
    assert (group["filings"], group["margin_direction"], group["prior_price_trend"]) == (
        1,
        "up",
        "down",
    )
    assert group["horizons"]["5"]["benchmark_difference"] == {
        "observed": 0,
        "missing": 1,
        "mean": None,
    }
