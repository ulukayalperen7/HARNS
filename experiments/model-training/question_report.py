"""Audit the routing question bank against the two public evaluation manifests."""

import json
import re
import sys
import unicodedata
from collections.abc import Iterable, Iterator
from itertools import chain
from operator import itemgetter
from pathlib import Path

import question_bank as bank

PUBLIC_DIR = Path(__file__).resolve().parents[1] / "acceptance"
PUBLIC_FILES = ("routing-cases.json", "routing-variants.json")
STUDIES = ("weekday", "technical", "catch-up", "disclosure-reaction", "fx-stock")
MULTI_FIELDS = {"a", "b", "ka", "kb", "d"}
FIELD = re.compile(r"\{([a-z]+)\}")
# Include alphanumeric index codes such as an uppercase prefix followed by digits.
TICKER = re.compile(r"\b(?:[A-ZÇĞİÖŞÜ]{4,6}|[A-ZÇĞİÖŞÜ]{1,6}\d{1,4})\b")
ACRONYMS = {"KAP", "RSI", "USD", "TRY", "TL", "FX", "KAMA", "MACD", "OHLC", "OHLCV", "OOS"}
LIMIT = 0.35
type Pair = tuple[float, str, str]


def casefold(text: str) -> str:
    return unicodedata.normalize("NFKC", text).casefold().replace("i\u0307", "i")


def normalize(text: str) -> str:
    return " ".join(re.sub(r"[^\w\s]|_", "", casefold(text)).split())


def trigrams(text: str) -> set[tuple[str, str, str]]:
    words = re.findall(r"[^\W_]+", casefold(FIELD.sub(" placeholder ", text)))
    return set(zip(words, words[1:], words[2:], strict=False))


def comparisons(templates: Iterable[str], questions: Iterable[str]) -> Iterator[list[Pair]]:
    references = [(question, trigrams(question)) for question in questions]
    if not references:
        raise ValueError("At least one reference question is required")
    for template in templates:
        grams = trigrams(template)
        row = []
        for question, other in references:
            union = grams | other
            score = len(grams & other) / len(union) if union else 0.0
            row.append((score, template, question))
        yield row


def max_similarity(templates: Iterable[str], questions: Iterable[str]) -> list[Pair]:
    """Return each template's nearest question, highest score first. Input order breaks ties."""
    best = (max(row, key=itemgetter(0)) for row in comparisons(templates, questions))
    return sorted(best, key=itemgetter(0), reverse=True)


def public_questions() -> list[str]:
    questions = []
    for name in PUBLIC_FILES:
        cases = json.loads((PUBLIC_DIR / name).read_text(encoding="utf-8"))["cases"]
        if not cases:
            raise ValueError(f"{name} contains no public cases")
        questions.extend(case["question"] for case in cases)
    return questions


def check_bank() -> tuple[dict[str, int], list[str], list[str]]:
    counts = {}
    templates = []
    problems = []
    seen = {}
    for prefix, studies, multi, refusals in (
        ("", bank.QUESTIONS, bank.MULTI, bank.REFUSALS),
        ("VALID_", bank.VALID_QUESTIONS, bank.VALID_MULTI, bank.VALID_REFUSALS),
    ):
        if set(studies) != set(STUDIES):
            problems.append(f"{prefix}QUESTIONS: expected {STUDIES}, found {tuple(studies)}")
        groups = [
            (
                f"QUESTIONS[{kind}]",
                items,
                {"g" if kind == "catch-up" else "s", "d"},
                8 if prefix else 24,
            )
            for kind, items in studies.items()
        ]
        groups.extend(
            (
                ("MULTI", multi, MULTI_FIELDS, 6 if prefix else 16),
                ("REFUSALS", refusals, {"s", "d"}, 6 if prefix else 32),
            )
        )
        for name, items, fields, minimum in groups:
            label = prefix + name
            counts[label] = len(items)
            if len(items) < minimum:
                problems.append(f"{label}: needs at least {minimum} templates, found {len(items)}")
            for index, template in enumerate(items):
                location = f"{label}[{index}]"
                literals = FIELD.sub(" ", template)
                if set(FIELD.findall(template)) != fields or "{" in literals or "}" in literals:
                    problems.append(f"{location}: expected plain placeholders {sorted(fields)}")
                for token in TICKER.findall(literals):
                    if token not in ACRONYMS:
                        problems.append(f"{location}: ticker-like token {token}")
                key = normalize(template)
                if key in seen:
                    problems.append(f"{location}: normalized duplicate of {seen[key]}")
                else:
                    seen[key] = location
                templates.append(template)
    return counts, templates, problems


def main() -> int:
    counts, templates, problems = check_bank()
    for name, count in counts.items():
        print(f"{name}: {count}")
    questions = public_questions()
    pairs = sorted(
        chain.from_iterable(comparisons(templates, questions)), key=itemgetter(0), reverse=True
    )
    print(f"\nTop 5 of {len(pairs)} template/question pairs ({len(questions)} public questions)")
    for score, template, question in pairs[:5]:
        print(f"{score:.4f}  {template}\n        {question}")
    for score, template, question in pairs:
        if score < LIMIT:
            break
        problems.append(f"Similarity {score:.4f} >= {LIMIT}: {template!r} / {question!r}")
    for problem in problems:
        print(problem, file=sys.stderr)
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main())
