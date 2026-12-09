import json
import re
import sys
import unittest
import warnings
from hashlib import sha256
from pathlib import Path
from string import Formatter
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

# The recorder imports the desktop transport, which the core test environment omits.
with (
    patch.object(sys, "path", [str(Path(__file__).parent), *sys.path]),
    patch.dict(
        sys.modules,
        mcp=SimpleNamespace(Client=None, StdioServerParameters=None),
        route_study=SimpleNamespace(route=None),
    ),
):
    import question_bank
    import routing_corpus as corpus
    from routing_corpus import Oracle, scope, unique
    from routing_report import report


def menu_entry(name, request, attempt):
    return {"name": name, "arguments": {"attempt_id": attempt, "request": request}}


def messages(context):
    return [
        {"role": "system", "content": "Select an input."},
        {"role": "user", "content": json.dumps(context)},
    ]


def wording_pattern(template):
    parts = Formatter().parse(template)
    return re.compile(
        "".join(re.escape(text) + (".+" if field else "") for text, field, _, _ in parts)
    )


class CorpusTests(unittest.TestCase):
    def builder(self):
        snapshots = {s: [s] for s in corpus.TRAIN + corpus.VALID}
        requests = {kind: {"parameters": {}} for kind in corpus.TOOLS}
        with patch.object(corpus, "snapshots_by_symbol", return_value=snapshots):
            return corpus.Builder(None, requests, 481)

    def test_seeded_builtin_plans_match_fixed_bytes(self):
        default, builtin = self.builder(), self.builder()
        for split, digest in (
            ("train", "24ee0e1dd5ec0586ba8c1868e1559e7ffbb4a07abb9359c14ee05168483a3c0e"),
            ("valid", "8199c07f07be52787c4fd82e7e8393a84658706532397df90eb915c59cad8f20"),
        ):
            planned = corpus.canonical_json(list(corpus.plan(default, split, 100)))
            explicit = corpus.canonical_json(list(corpus.plan(builtin, split, 100, "builtin")))
            self.assertEqual(explicit, planned)
            self.assertEqual(sha256(planned).hexdigest(), digest)

    def test_bank_questions_match_their_split_and_planned_action(self):
        builder = self.builder()
        for split, studies, multi, refusals in (
            ("train", question_bank.QUESTIONS, question_bank.MULTI, question_bank.REFUSALS),
            (
                "valid",
                question_bank.VALID_QUESTIONS,
                question_bank.VALID_MULTI,
                question_bank.VALID_REFUSALS,
            ),
        ):
            groups = {corpus.TOOLS[k]: templates for k, templates in studies.items()}
            groups.update(multi=multi, refuse=refusals)
            patterns = {
                key: [wording_pattern(template) for template in templates]
                for key, templates in groups.items()
            }
            seen = set()
            for question, scope, gold, _ in corpus.plan(builder, split, 100, "bank"):
                if "steps" in gold:
                    key = "multi"
                elif gold["grant"] is None:
                    key = "refuse"
                else:
                    key = scope["grants"][gold["grant"]]["name"]
                self.assertTrue(
                    any(p.fullmatch(question) for p in patterns[key]), (split, key, question)
                )
                seen.add(key)
            self.assertEqual(seen, groups.keys())

    def test_unique_shares_message_history_across_calls(self):
        first = {"case": 1, "messages": messages({"question": "First?"})}
        second = {"case": 2, "messages": messages({"question": "Second?"})}
        seen = set()
        self.assertEqual(unique([first, first, second], seen), [first, second])
        third = {"case": 3, "messages": messages({"question": "Third?"})}
        self.assertEqual(unique([second | {"case": 4}, third], seen), [third])

    def test_scope_requires_two_distinct_tool_names(self):
        grants = [
            {"name": "start_weekday", "request": {"snapshot_id": symbol}}
            for symbol in ("AKSEN", "ARCLK")
        ]
        for menu in ([], grants[:1], grants):
            with self.subTest(menu=menu), self.assertRaises(ValueError):
                scope(menu)
        grants[1]["name"] = "start_technical"
        self.assertEqual(scope(grants)["grants"], grants)


class OracleTests(unittest.TestCase):
    def setUp(self):
        request = {"snapshot_id": "sample", "parameters": {"per_side_cost_bps": "5"}}
        other = request | {"snapshot_id": "other"}
        self.oracle = Oracle(api=None)
        self.oracle.scope = scope(
            [
                {"name": "start_weekday", "request": request},
                {"name": "start_weekday", "request": other},
                {"name": "start_technical", "request": request},
            ]
        )
        self.technical = menu_entry("start_technical", request, "a")
        self.weekday = menu_entry("start_weekday", dict(reversed(request.items())), "c")
        menu = [self.technical, menu_entry("start_weekday", other, "b"), self.weekday]
        self.payload = {"messages": messages({"available_inputs": menu})}

    def test_matches_name_and_canonical_request_in_shuffled_menu(self):
        self.oracle.gold = {"grant": 0}
        self.assertEqual(self.oracle.routing(self.payload), self.weekday)

    def test_refuses_without_a_gold_grant(self):
        self.oracle.gold = {"grant": None}
        self.assertEqual(self.oracle.routing(self.payload), {"refuse": True})

    def test_returns_each_required_step_once_then_finishes(self):
        self.oracle.gold = {"steps": [2, 0]}
        for expected in (self.technical, self.weekday, {"finish": True}):
            self.assertEqual(self.oracle.routing(self.payload), expected)


def routing_row(question, symbols, tool="start_weekday"):
    target = menu_entry(tool, {"snapshot_id": "sample"}, "a")
    context = {
        "question": question,
        "sources": [{"symbol": symbol + ".IS"} for symbol in symbols],
        "available_inputs": [menu_entry("start_technical", {"snapshot_id": "other"}, "b"), target],
    }
    return {
        "case": 1,
        "kind": "routing",
        "question": question,
        "messages": [
            *messages(context),
            {"role": "assistant", "content": corpus.canonical_json(target).decode()},
        ],
    }


class ReportTests(unittest.TestCase):
    def check_corpus(self, train, valid=(), kind="routing", **options):
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            for split, rows in (("train", train), ("valid", valid)):
                (directory / f"{kind}-{split}.jsonl").write_text(
                    "".join(json.dumps(row) + "\n" for row in rows), encoding="utf8"
                )
            # The report relies on finalization to close its JSONL readers.
            with warnings.catch_warnings():
                warnings.filterwarnings(
                    "ignore",
                    message=rf"unclosed file .*{kind}-(train|valid)\.jsonl'",
                    category=ResourceWarning,
                    module=r"^routing_report$",
                )
                return report(directory, **options)

    def test_flags_evaluation_instrument_in_training_prompt(self):
        row = routing_row("Compare weekday returns.", ["ASELS"])
        _, problems = self.check_corpus([row])
        self.assertEqual(problems, ["routing-train case 1: evaluation instruments ['ASELS']"])

    def test_shared_instruments_are_allowed_only_for_disclosure(self):
        shared = ["TUPRS", "XU100", "PETKM"]
        for symbol in shared:
            with self.subTest(symbol=symbol):
                _, problems = self.check_corpus([routing_row("Compare weekday returns.", [symbol])])
                self.assertEqual(
                    problems, [f"routing-train case 1: evaluation instruments ['{symbol}']"]
                )
        disclosure = routing_row("Compare filing reactions.", shared, "start_disclosure_reaction")
        _, problems = self.check_corpus([disclosure])
        self.assertEqual(problems, [])
        _, problems = self.check_corpus([disclosure], allow_shared_disclosure=False)
        self.assertEqual(
            problems, ["routing-train case 1: evaluation instruments ['PETKM', 'TUPRS', 'XU100']"]
        )
        outside_shared = routing_row(
            "Compare filing reactions.", ["ASELS"], "start_disclosure_reaction"
        )
        _, problems = self.check_corpus([outside_shared])
        self.assertEqual(problems, ["routing-train case 1: evaluation instruments ['ASELS']"])

    def test_flags_duplicate_messages(self):
        row = routing_row("Compare weekday returns.", ["AKSEN"])
        _, problems = self.check_corpus([row, row | {"case": 2}])
        self.assertEqual(problems, ["1 duplicate examples"])

    def test_shared_instruments_in_interpretation_require_disclosure_conclusion(self):
        symbols = ["PETKM", "TUPRS", "XU100"]
        prompt = messages({"sources": [symbol + ".IS" for symbol in symbols]})
        for conclusion, expected in (
            ({"majority_above_benchmark": "all_horizons"}, []),
            (
                {"direction": "positive"},
                [f"interpretation-train case 1: evaluation instruments {symbols}"],
            ),
        ):
            with self.subTest(conclusion=conclusion):
                row = {
                    "case": 1,
                    "kind": "interpretation",
                    "question": "Interpret the measured returns.",
                    "messages": [*prompt, {"role": "assistant", "content": json.dumps(conclusion)}],
                }
                _, problems = self.check_corpus([row], kind="interpretation")
                self.assertEqual(problems, expected)

    def test_flags_validation_question_even_when_messages_differ(self):
        question = "Compare weekday returns."
        _, problems = self.check_corpus(
            [routing_row(question, ["AKSEN"])], [routing_row(question, ["ENKAI"])]
        )
        self.assertEqual(problems, [f"validation question also in training: {question}"])

    def test_accepts_clean_corpus(self):
        summary, problems = self.check_corpus(
            [routing_row("Compare AKSEN weekday returns.", ["AKSEN"])],
            [routing_row("Compare ENKAI weekday returns.", ["ENKAI"])],
        )
        self.assertEqual(problems, [])
        self.assertEqual(summary["routing-train"]["targets"], {"start_weekday": 1})
        self.assertEqual(summary["routing-valid"]["targets"], {"start_weekday": 1})
