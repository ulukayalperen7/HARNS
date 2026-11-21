"""Regression checks for the frozen source dates and nested financial/context rules."""

from datetime import date
from decimal import Decimal

import pytest

from harns.application.course_strategy_comparison import _rule_checks, _Sources, source_index
from harns.storage.artifacts import ArtifactError


def test_preview_rejects_same_day_and_future_documents_before_artifact_read(tmp_path):
    (tmp_path / "artifacts").mkdir()
    sources = _Sources(tmp_path)
    for cutoff in (date(2024, 10, 7), date(2024, 10, 17)):
        with pytest.raises(ValueError, match="outside the evidence cutoff"):
            sources.document("repo-oct-pdf", cutoff)
    with pytest.raises(ArtifactError):
        sources.document("repo-oct-pdf", date(2024, 10, 18))


def test_easing_corroboration_and_currency_shock_change_separate_gates():
    features = {
        "filing": {"net_profit_margin": "0.02", "net_cash": True},
        "cpi": {"annual_percent": "49.38"},
        "decision": {"upper_percent": "5", "change_bp": "-50"},
        "speech": {"reported_change_bp": "-50", "forward_path_conditional": True},
    }
    technical = dict(close=11, sma5=10, return5=0, peer_median_return5=0)
    changes = {"USD": Decimal(".02"), "EUR": Decimal("-.04")}
    assert all(_rule_checks(technical, features, Decimal("50"), changes).values())
    changes["USD"] = Decimal(".0201")
    features["speech"]["reported_change_bp"] = "-25"
    assert _rule_checks(technical, features, Decimal("50"), changes) == {
        "A": True,
        "B": True,
        "C": True,
        "D": False,
        "E": False,
    }


def test_no_synthetic_fx_fixing_in_the_half_session():
    entries = source_index()
    assert "bist-2024-10-28" in entries
    assert "fx-2024-10-28" not in entries
    assert {"fx-2024-10-25", "fx-2024-10-30"} <= entries.keys()
