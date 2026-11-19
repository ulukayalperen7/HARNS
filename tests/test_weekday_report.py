"""HTML rendering of the verified weekday study view; presentation only, no recomputation."""

from __future__ import annotations

import copy
from typing import Any

from harns.interfaces.weekday_report import render_weekday_report


def _run() -> dict[str, Any]:
    return {
        "schema_version": "1",
        "run_id": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
        "creation_attempt": "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
        "configuration": {"key": "config.json", "digest": "deadbeef", "size": 10},
        "policy": {
            "name": "weekday_policy",
            "version": "1",
            "require_history": True,
            "require_ai": False,
            "rules_version": "1",
        },
        "created_at": "2026-01-20T09:00:00+00:00",
        "state": "CLOSED",
        "revision": 8,
        "assessment": "INCONCLUSIVE",
        "last_event_at": "2026-01-20T10:00:00+00:00",
    }


def _request(descriptive: bool = False) -> dict[str, Any]:
    return {
        "snapshot_id": "11111111-1111-1111-1111-111111111111",
        "parameters": {
            "start": "2025-01-06",
            "split": "2025-06-02",
            "as_of": "2025-12-29",
            "per_side_cost_bps": "5",
        },
        "descriptive": descriptive,
    }


def _source_run() -> dict[str, Any]:
    return {
        "run_id": "cccccccc-cccc-cccc-cccc-cccccccccccc",
        "attempt_id": "dddddddd-dddd-dddd-dddd-dddddddddddd",
        "snapshot_ids": ["11111111-1111-1111-1111-111111111111"],
        "report": {"key": "weekday.json", "digest": "feedface", "size": 2048},
    }


def _summary(period: str) -> dict[str, Any]:
    return {
        "period": period,
        "eligible_weeks": 42,
        "selected": 17,
        "completed": 15,
        "incomplete": 2,
        "full_pattern_matches": 5,
        "positive": 9,
        "nonpositive": 6,
        "positive_endpoint_rate": "0.6000000000000000000000000000",
        "full_pattern_failures": 10,
        "full_pattern_match_rate": "0.3333333333333333333333333333",
        "mean_return": "0.0625",
        "median_return": "0.0300",
        "mean_cost_sensitivity_return": "0.0571",
        "median_cost_sensitivity_return": "0.0250",
        "unconditional_completed": 42,
        "unconditional_mean_return": "0.0100",
        "unconditional_median_return": "0.0050",
    }


def _result(
    symbol: str = "GARANT", blocked: bool = False, descriptive: bool = False
) -> dict[str, Any]:
    measurements = None
    if not blocked:
        measurements = {
            "events": [
                {
                    "detected_on": "2025-01-08",
                    "period": "in_sample",
                    "gross_return": "0.0625",
                    "cost_sensitivity_return": "0.0571",
                    "full_pattern_match": True,
                    "reason": None,
                },
                {
                    "detected_on": "2025-01-15",
                    "period": "in_sample",
                    "gross_return": None,
                    "cost_sensitivity_return": None,
                    "full_pattern_match": None,
                    "reason": "incomplete_outcome_window",
                },
            ],
            "summaries": [_summary("in_sample"), _summary("out_of_sample")],
            "exclusions": [{"week_start": "2025-01-06", "reason": "partial_start_week"}],
            "warnings": [
                "multiple_testing_and_sample_uncertainty",
                "no_significance_or_stability_claim",
            ],
        }
    return {
        "workflow": "weekday_pattern_event_study",
        "workflow_version": "2",
        "calculation_version": "2",
        "decimal_precision": 28,
        "mode": "descriptive_latest_vintage" if descriptive else "strict",
        "snapshot_ids": ["11111111-1111-1111-1111-111111111111"],
        "symbol": symbol,
        "parameters": {
            "start": "2025-01-06",
            "split": "2025-06-02",
            "as_of": "2025-12-29",
            "per_side_cost_bps": "5",
        },
        "return_unit": "fraction",
        "selection": "strict_negative_Mon_Tue_Wed_close_returns",
        "outcome": "Friday_close_over_Wednesday_close_minus_one",
        "cost_policy": "hypothetical_per_side_cost_sensitivity",
        "session_policy": "official_annual_scheduled_sessions",
        "calendar": {
            "calendar_id": "bist",
            "digest": "abc",
            "artifact": {"key": "cal.json", "digest": "def", "size": 100},
        },
        "calendar_coverage": {
            "snapshot_id": "11111111-1111-1111-1111-111111111111",
            "symbol": symbol,
            "source_rejected": False,
            "missing_sessions": [],
            "unexpected_sessions": [],
        },
        "assessment": "BLOCKED_BY_DATA_QUALITY" if blocked else "INCONCLUSIVE",
        "analytical_state": "ANALYSIS_UNSAFE" if blocked else "INVESTIGATE",
        "blocked_reasons": ["rejected_price_snapshot"] if blocked else [],
        "quality_diagnostics": [],
        "stages": [
            "QUESTION_VALIDATED",
            "SNAPSHOTS_LOADED",
            "DATA_QUALITY_CHECKED",
            "EVIDENCE_ASSEMBLED",
            "RISK_REVIEWED",
            "CLOSED",
        ],
        "measurements": measurements,
        "warnings": ["multiple_testing_and_sample_uncertainty"],
        "source_quality": {"snapshot_id": "x", "details": {"provider": "should_not_appear"}},
        "skipped_stages": {
            "AI_EXPLANATION": "deterministic_slice",
            "HUMAN_REVIEW": "not_implemented",
        },
    }


def _view(**overrides: Any) -> dict[str, Any]:
    view: dict[str, Any] = {
        "run": _run(),
        "request": _request(),
        "source_run": _source_run(),
        "result": _result(),
        "analytical_state": "INVESTIGATE",
        "committed_evidence": [],
        "point_in_time_eligible": False,
        "verification_scope": "stored_report_bytes_and_role_metadata_not_financial_recomputation",
    }
    view.update(overrides)
    return view


def test_populated_view_renders_symbol_dates_mode_summaries_and_traceability() -> None:
    html = render_weekday_report(_view())
    assert html.startswith("<!DOCTYPE html>")
    assert '<meta charset="utf-8">' in html
    # Turkish title
    assert "Haftaiçi" in html
    # symbol present when result exists
    assert "GARANT" in html
    # dates
    assert "2025-01-06" in html and "2025-06-02" in html and "2025-12-29" in html
    # explicit strict mode
    assert "strict" in html
    # IS / OOS summaries present with distinctive counts
    assert "in_sample" in html and "out_of_sample" in html
    assert "42" in html and "17" in html and "15" in html
    # mean / median return and cost sensitivity (source strings, no new calc)
    assert "0.0625" in html and "0.0300" in html and "0.0571" in html and "0.0250" in html
    # fraction unit explicitly labeled
    assert "fraction" in html
    # warnings + exclusion diagnostics
    assert "multiple_testing_and_sample_uncertainty" in html
    assert "partial_start_week" in html
    assert "incomplete_outcome_window" in html
    # operational state and analytical assessment shown separately
    assert "CLOSED" in html
    assert "INVESTIGATE" in html
    # conspicuous unverified source + no completed human review
    assert "doğrulanmamış" in html
    assert "incelemesi" in html
    assert "HUMAN_REVIEW" in html
    # run / source run ids for traceability
    assert "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa" in html
    assert "cccccccc-cccc-cccc-cccc-cccccccccccc" in html


def test_descriptive_mode_is_labeled() -> None:
    view = _view(
        request=_request(descriptive=True),
        result=_result(descriptive=True),
    )
    html = render_weekday_report(view)
    assert "descriptive_latest_vintage" in html
    assert "betimsel" in html.lower()


def test_blocked_view_shows_reasons_without_measurements() -> None:
    view = _view(result=_result(blocked=True), analytical_state="ANALYSIS_UNSAFE")
    html = render_weekday_report(view)
    assert "rejected_price_snapshot" in html
    assert "ANALYSIS_UNSAFE" in html
    # operational state still shown separately from analytical assessment
    assert "CLOSED" in html
    # no fabricated measurements when blocked
    assert "0.0625" not in html
    assert "0.0571" not in html


def test_incomplete_view_without_result_does_not_invent_data() -> None:
    view = _view(result=None, analytical_state=None, source_run=None)
    html = render_weekday_report(view)
    # no symbol when result absent
    assert "GARANT" not in html
    # no analytical assessment invented
    assert "INVESTIGATE" not in html
    assert "ANALYSIS_UNSAFE" not in html
    # still traceable via harness run id
    assert "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa" in html
    # no fabricated measurements
    assert "0.0625" not in html


def test_malicious_symbol_and_warnings_are_escaped() -> None:
    evil = "<script>alert('x')</script>"
    view = _view(result=_result(symbol=evil), analytical_state="INVESTIGATE")
    view["result"]["warnings"].append("</script><img src=x onerror=alert(1)>")
    view["result"]["measurements"]["warnings"].append(evil)
    html = render_weekday_report(view)
    assert "<script>alert" not in html
    assert "</script>" not in html
    assert "<img" not in html
    # no live element remains; onerror cannot fire without an unescaped tag
    # escaped forms are present instead
    assert "&lt;script&gt;" in html
    assert "&lt;/script&gt;" in html


def test_source_provider_metadata_not_dumped() -> None:
    html = render_weekday_report(_view())
    assert "should_not_appear" not in html
    assert "provider" not in html.lower()


def test_no_remote_resources_scripts_or_external_assets() -> None:
    html = render_weekday_report(_view())
    lower = html.lower()
    for banned in (
        "http://",
        "https://",
        "<script",
        "</script",
        "<link",
        "<img",
        "@import",
        "@font-face",
        "url(",
        "javascript:",
    ):
        assert banned not in lower, banned


def test_input_view_object_is_not_mutated() -> None:
    view = _view()
    snapshot = copy.deepcopy(view)
    render_weekday_report(view)
    assert view == snapshot


def test_no_investment_advice_disclaimer_present() -> None:
    html = render_weekday_report(_view())
    assert "yatırım tavsiyesi" in html.lower()
