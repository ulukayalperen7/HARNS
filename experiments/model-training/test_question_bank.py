import io
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

with patch.object(sys, "path", [str(Path(__file__).parent), *sys.path]):
    import question_bank as bank
    import question_report as report


class QuestionBankTests(unittest.TestCase):
    def test_bank_counts_placeholders_and_uniqueness(self):
        counts, templates, problems = report.check_bank()
        self.assertEqual(problems, [])
        self.assertEqual(len(counts), 14)
        for studies in (bank.QUESTIONS, bank.VALID_QUESTIONS):
            self.assertEqual(set(studies), set(report.STUDIES))
            for kind, rows in studies.items():
                fields = {"g": "first, second, third"} if kind == "catch-up" else {"s": "stock"}
                for row in rows:
                    rendered = row.format(d="cutoff", **fields)
                    self.assertIn("cutoff", rendered)
                    self.assertIn(next(iter(fields.values())), rendered)
        for row in bank.MULTI + bank.VALID_MULTI:
            fields = dict(d="cutoff", a="first name", b="second name", ka="study A", kb="study B")
            rendered = row.format(**fields)
            for value in fields.values():
                self.assertIn(value, rendered)
        for row in bank.REFUSALS + bank.VALID_REFUSALS:
            rendered = row.format(s="stock", d="cutoff")
            self.assertIn("stock", rendered)
            self.assertIn("cutoff", rendered)
        self.assertEqual(len(templates), len(set(map(report.normalize, templates))))

    def test_each_list_has_its_own_minimum(self):
        for prefix, minimums in (("", (24, 16, 32)), ("VALID_", (8, 6, 6))):
            study_min, multi_min, refusal_min = minimums
            studies = getattr(bank, prefix + "QUESTIONS")
            for kind, rows in studies.items():
                with (
                    self.subTest(prefix=prefix, kind=kind),
                    patch.dict(studies, {kind: rows[: study_min - 1]}),
                ):
                    self.assertEqual(len(report.check_bank()[2]), 1)
            for name, minimum in (("MULTI", multi_min), ("REFUSALS", refusal_min)):
                name = prefix + name
                with (
                    self.subTest(name=name),
                    patch.object(bank, name, getattr(bank, name)[: minimum - 1]),
                ):
                    self.assertEqual(len(report.check_bank()[2]), 1)

    def test_missing_kind_and_invalid_placeholders_are_rejected(self):
        for text in ("{s} {d}", "{g}", "{g} {d} {s}", "{g!r} {d}", "{{g}} {d}", "{g} {d"):
            with (
                self.subTest(text=text),
                patch.dict(
                    bank.VALID_QUESTIONS, {"catch-up": [*bank.VALID_QUESTIONS["catch-up"], text]}
                ),
            ):
                self.assertIn("expected plain placeholders", report.check_bank()[2][0])
        with patch.dict(bank.VALID_QUESTIONS):
            del bank.VALID_QUESTIONS["weekday"]
            self.assertIn("VALID_QUESTIONS", report.check_bank()[2][0])

    def test_normalized_duplicate_within_and_across_splits(self):
        train = "{s} i-çin,   hangi GÜN? ({d})"
        variant = "{s} İçİn hangi gün! {d}"
        for name in ("REFUSALS", "VALID_REFUSALS"):
            with (
                self.subTest(name=name),
                patch.object(bank, "REFUSALS", [*bank.REFUSALS, train]),
                patch.object(bank, name, [*getattr(bank, name), variant]),
            ):
                (problem,) = report.check_bank()[2]
                self.assertIn("normalized duplicate", problem)

    def test_tickers_and_index_codes_are_rejected_but_method_acronyms_are_allowed(self):
        text = "{s} {d} KAP RSI USD/TRY TL KAMA OHLCV TEST ABCDE ABCDEF XU100 BIST100"
        with patch.object(bank, "VALID_REFUSALS", [*bank.VALID_REFUSALS, text]):
            errors = report.check_bank()[2]
        self.assertEqual(
            [e.split()[-1] for e in errors], ["TEST", "ABCDE", "ABCDEF", "XU100", "BIST100"]
        )

    def test_every_template_is_below_the_public_similarity_limit(self):
        _, templates, _ = report.check_bank()
        questions = report.public_questions()
        scores = report.max_similarity(templates, questions)
        self.assertEqual(len(scores), len(templates))
        self.assertLess(scores[0][0], 0.35)

    def test_cli_prints_five_pairs_and_exits_one_on_overlap(self):
        template = bank.MULTI[0]
        out = io.StringIO()
        err = io.StringIO()
        with (
            patch.object(report, "public_questions", return_value=[template]),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            self.assertEqual(report.main(), 1)
        self.assertEqual(
            sum(line.startswith("        ") for line in out.getvalue().splitlines()), 5
        )
        self.assertIn("Similarity 1.0000", err.getvalue())


class SimilarityTests(unittest.TestCase):
    def test_best_per_template_sorted_by_set_jaccard_with_fixed_placeholder(self):
        first = "Compare {s}, then count cases"
        second = "many many many many"
        questions = ["compare {d} THEN check", "many many many"]
        # One shared trigram, four distinct trigrams in the union for the first template.
        self.assertEqual(
            report.max_similarity([first, second], iter(questions)),
            [(1.0, second, questions[1]), (0.25, first, questions[0])],
        )

    def test_short_inputs_have_no_shared_trigrams_and_ties_keep_reference_order(self):
        self.assertEqual(
            report.max_similarity(["one two"], ["one", "two"]), [(0, "one two", "one")]
        )
        with self.assertRaises(ValueError):
            report.max_similarity(["one two three"], [])
