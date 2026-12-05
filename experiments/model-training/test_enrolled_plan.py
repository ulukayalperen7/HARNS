"""Check the independent source-group and exact Unicode authority contract."""

import json
import sys
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

import pytest

from harns.application.model_routing import question_grants

with patch.object(sys, "path", [str(Path(__file__).parent), *sys.path]):
    from enrolled_plan import load_plan


def case(split, text, family, gold):
    return {
        "split": split,
        "language": "tr" if split == "train" else "en",
        "family": family,
        "question": text,
        "scope": {"purpose": "event_study", "as_of": "2026-01-16", "grants": [{}]},
        "gold": gold,
    }


def write(path, *rows):
    payload = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows).encode("utf-8")
    path.write_bytes(payload)
    return payload


def test_binds_the_exact_utf8_question_and_preserves_source_families(tmp_path):
    plan = tmp_path / "plan.jsonl"
    turkish = "Ereğli için 2026-01-16 kapanışını ölç."
    english = "Use subsequent, unapproved prices for SYN.IS."
    payload = write(
        plan,
        case("train", turkish, "first", {"grant": 0}),
        case("valid", english, "second", {"grant": None}),
    )
    cases, digest = load_plan(plan)
    assert digest == sha256(payload).hexdigest()
    question, scope, _, expected, metadata = cases["train"][0]
    assert question == turkish
    assert metadata == {"family": "first", "language": "tr"}
    assert expected == "human_review_pending"
    assert question_grants(turkish, scope) == {0}
    with pytest.raises(ValueError, match="question_binding_mismatch"):
        question_grants(turkish.replace("ğ", "g"), scope)
    assert cases["valid"][0][3] == "model_refused"


def test_rejects_source_family_crossing_the_split_and_boolean_indexes(tmp_path):
    plan = tmp_path / "plan.jsonl"
    write(
        plan,
        case("train", "first", "shared", {"grant": None}),
        case("valid", "second", "shared", {"grant": None}),
    )
    with pytest.raises(ValueError, match="overlapping"):
        load_plan(plan)
    write(
        plan,
        case("train", "first", "separate", {"grant": True}),
        case("valid", "second", "shared", {"grant": None}),
    )
    with pytest.raises(ValueError, match="invalid_question_binding"):
        load_plan(plan)


@pytest.mark.parametrize(
    "question",
    [
        "SYN ile EUR/TRY arasindaki iliskiyi olc.",
        "Measure the SYN relationship to EUR / TRY.",
    ],
)
def test_rejects_mismatched_fx_even_when_operator_authorized(tmp_path, question):
    plan = tmp_path / "plan.jsonl"
    row = case("train", question, "market-one", {"grant": 0})
    row["scope"]["grants"] = [
        {"name": "start_fx_stock", "request": {"parameters": {"currency": "USD"}}}
    ]
    holdout = case("valid", "Different question.", "market-two", {"grant": None})
    write(plan, row, holdout)
    with pytest.raises(ValueError, match="explicit FX pair"):
        load_plan(plan)
    row["scope"]["grants"][0]["request"]["parameters"]["currency"] = "EUR"
    write(plan, row, holdout)
    load_plan(plan)


def test_reviewed_parameter_intent_has_to_match_bound_grant(tmp_path):
    plan = tmp_path / "plan.jsonl"
    row = case("train", "Check reversal.", "market-one", {"grant": 0})
    row["scope"]["grants"] = [
        {"name": "start_technical", "request": {"parameters": {"horizons": [1, 3]}}}
    ]
    row["intent"] = [{"name": "start_technical", "request": {"parameters": {"horizons": [5, 10]}}}]
    holdout = case("valid", "Different question.", "market-two", {"grant": None})
    write(plan, row, holdout)
    with pytest.raises(ValueError, match="reviewed scenario intent"):
        load_plan(plan)


def test_exact_wording_cannot_cross_splits_through_spacing_or_case(tmp_path):
    plan = tmp_path / "plan.jsonl"
    write(
        plan,
        case("train", "Check    SYN", "first", {"grant": None}),
        case("valid", "check syn", "second", {"grant": None}),
    )
    with pytest.raises(ValueError, match="overlapping"):
        load_plan(plan)
