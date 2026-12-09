"""Check the independent source-group and exact Unicode authority contract."""

import json
import sys
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

import pytest

from harns.application.model_routing import question_grants

with patch.object(sys, "path", [str(Path(__file__).parent), *sys.path]):
    from enrolled_plan import CrossSplitWording, load_plan, normalize_question, verify_semantics


def test_close_variants_fail_across_splits_but_not_within_one_split():
    check = CrossSplitWording()
    question = normalize_question(
        "Compare exactly these eligible daily returns over the two windows and explain the "
        "benchmark cutoff using the attached evidence before reaching your conclusion"
    )
    check.add(question, "train")
    check.add(question + " briefly", "train")
    with pytest.raises(ValueError, match="near-duplicate wording"):
        check.add(question + " briefly", "valid")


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


def test_executed_calls_must_follow_the_reviewed_intent_order():
    calls = [
        {"name": "start_technical", "request": {"horizons": [1, 3]}},
        {"name": "start_weekday", "request": {"split": "2026-03-01"}},
    ]
    question = "Check reversal first, then compare the weekday folds."
    verify_semantics(question, calls, calls, ordered=True)
    with pytest.raises(ValueError, match="order differs"):
        verify_semantics(question, calls[::-1], calls, ordered=True)
    verify_semantics(question, calls[::-1], calls)


def test_exact_wording_cannot_cross_splits_through_spacing_or_case(tmp_path):
    plan = tmp_path / "plan.jsonl"
    write(
        plan,
        case("train", "Check    SYN", "first", {"grant": None}),
        case("valid", "check syn", "second", {"grant": None}),
    )
    with pytest.raises(ValueError, match="overlapping"):
        load_plan(plan)


def test_followup_must_bind_an_earlier_case_with_identical_scope_and_family(tmp_path):
    plan = tmp_path / "plan.jsonl"
    parent = case("train", "Review the original scope.", "shared", {"grant": 0}) | {"id": "first"}
    follow = parent | {
        "id": "second",
        "followup_of": "first",
        "question": "Review the same evidence again.",
    }
    holdout = case("valid", "Other wording.", "unrelated", {"grant": None})
    write(plan, parent, follow, holdout)
    rows, _ = load_plan(plan)
    assert rows["train"][1][-1]["followup_of"] == "first"
    write(plan, follow, parent, holdout)
    with pytest.raises(ValueError, match="earlier answer"):
        load_plan(plan)
    write(plan, parent, follow | {"family": "other"}, holdout)
    with pytest.raises(ValueError, match="same scope"):
        load_plan(plan)


def test_strategy_plan_pins_intent_and_strict_withholding(tmp_path):
    plan = tmp_path / "plan.jsonl"
    request = {"target": "example-bound-snapshot"}
    strategy = case("train", "Run the approved backtest.", "strategy", {"strategy": True}) | {
        "scope": {"purpose": "strategy", "as_of": "2026-01-16", "strategy": request},
        "intent": [{"name": "run_backtest", "request": request}],
    }
    withholding = case("valid", "Use strict evidence only.", "withhold", {"withhold": 0})
    withholding["scope"]["descriptive"] = False
    write(plan, strategy, withholding)
    rows, _ = load_plan(plan)
    assert rows["train"][0][3] == "human_review_pending"
    assert rows["valid"][0][3] == "study_quality_or_lifecycle_blocked"
    write(plan, strategy | {"intent": []}, withholding)
    with pytest.raises(ValueError, match="strategy scope differs"):
        load_plan(plan)


def test_reviewed_planning_request_cannot_substitute_snapshot_date_or_parameters(tmp_path):
    import copy

    plan = tmp_path / "plan.jsonl"
    request = {
        "snapshot_id": "fixture-source",
        "parameters": {
            "as_of": "2026-01-16",
            "horizons": [1, 3, 5, 10],
            "indicators": {"rsi_period": 14},
        },
    }
    call = {"name": "start_technical", "request": request}
    row = case("train", "Please use the predeclared analysis settings.", "train", {"grant": 0})
    row["scope"]["grants"] = [
        call
        | {
            "parameter_options": {"indicators.rsi_period": [5, 14], "horizons": [[1, 3, 5, 10]]},
        }
    ]
    row["intent"] = [copy.deepcopy(call)]
    expected = row["intent"][0]["request"]
    expected["parameters"]["indicators"]["rsi_period"] = 5
    holdout = case("valid", "Different refusal example.", "valid", {"grant": None})
    write(plan, row, holdout)
    load_plan(plan)
    for key, wrong in (
        ("snapshot_id", "other-ticker"),
        ("parameters", request["parameters"] | {"as_of": "2026-01-17"}),
        ("parameters", request["parameters"] | {"horizons": [1, 3, 5, 30]}),
        ("parameters", request["parameters"] | {"indicators": {"rsi_period": 6}}),
    ):
        changed = copy.deepcopy(row)
        changed["intent"][0]["request"][key] = wrong
        write(plan, changed, holdout)
        with pytest.raises(ValueError, match="exceeds its enrolled grants"):
            load_plan(plan)


def test_research_grants_cannot_relax_benchmark_or_strategy_bindings():
    from harns.application.model_routing import RoutingRejected, parameter_variants

    for tool, field in (("start_disclosure_reaction", "benchmark"), ("run_backtest", "entry")):
        with pytest.raises(RoutingRejected, match="invalid_parameter_options"):
            parameter_variants({"name": tool, "parameter_options": {field: ["unapproved"]}})
