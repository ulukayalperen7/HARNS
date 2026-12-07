"""Load reviewed bilingual questions, frozen grants and source-family split assignments."""

import unicodedata
from collections import defaultdict
from hashlib import sha256

from harns.application.model_routing import (
    explicit_try_pairs,
    grant_indices,
    planning_enabled,
    question_grants,
    scope_digest,
)
from harns.application.snapshots import canonical_json
from harns.application.verification import read_json, require_fields, require_string


def normalize_question(question):
    return " ".join(unicodedata.normalize("NFKC", question).casefold().split())


class CrossSplitWording:
    """Find high-overlap word trigrams for review; family IDs cover translations."""

    def __init__(self):
        self.seen = set()
        self.index = defaultdict(set)

    def add(self, normalized, split):
        entry = (split, normalized)
        if entry in self.seen:
            return
        words = normalized.split()
        grams = frozenset(zip(words, words[1:], words[2:], strict=False))
        if len(grams) >= 6:
            candidates = set().union(*(self.index[gram] for gram in grams))
            if any(
                other != split and 10 * len(previous & grams) >= 9 * len(previous | grams)
                for other, previous in candidates
            ):
                raise ValueError("near-duplicate wording crosses train and validation")
            for gram in grams:
                self.index[gram].add((split, grams))
        self.seen.add(entry)


def verify_semantics(question, calls, intent=None, *, ordered=False):
    """Cross-check independently reviewed requests and explicit ISO FX pairs."""
    if intent is not None:
        if not isinstance(intent, list) or any(
            not isinstance(item, dict)
            or set(item) != {"name", "request"}
            or not isinstance(item["name"], str)
            or not isinstance(item["request"], dict)
            for item in intent
        ):
            raise ValueError("intent requires reviewed tool names and typed requests")
        actual = list(map(canonical_json, calls))
        expected = list(map(canonical_json, intent))
        if sorted(actual) != sorted(expected):
            raise ValueError("authorized calls differ from reviewed scenario intent")
        if ordered and actual != expected:
            raise ValueError("executed call order differs from reviewed scenario intent")
    pairs = explicit_try_pairs(question)
    fx = [call for call in calls if call.get("name") == "start_fx_stock"]
    if pairs and calls and pairs != {call["request"]["parameters"]["currency"] for call in fx}:
        raise ValueError("explicit FX pair differs from the authorized scenario")


def verify_bound_semantics(question, scope, selected, intent=None):
    grants = scope["grants"]
    calls = [
        {key: grants[index][key] for key in ("name", "request") if key in grants[index]}
        for index in selected
    ]
    if planning_enabled(scope) and intent is not None:
        verify_semantics(question, intent, intent)
        matches = [grant_indices(scope, call["name"], call["request"]) for call in intent]
        if any(len(match) != 1 for match in matches) or sorted(
            match[0] for match in matches
        ) != sorted(selected):
            raise ValueError("reviewed scenario intent exceeds its enrolled grants")
        return
    verify_semantics(question, calls, intent)


def load_plan(path):
    payload = path.read_bytes()
    cases = {"train": [], "valid": []}
    families = {}
    questions = set()
    for raw in payload.splitlines():
        value = read_json(raw)
        required = {"split", "family", "language", "question", "scope", "gold"}
        row = require_fields(
            value, required | (value.keys() & {"intent"} if isinstance(value, dict) else set())
        )
        split, language = row["split"], row["language"]
        family = require_string(row["family"])
        question = require_string(row["question"])
        normalized = normalize_question(question)
        scope = row["scope"]
        gold = row["gold"]
        if (
            not isinstance(split, str)
            or split not in cases
            or not isinstance(language, str)
            or language not in {"tr", "en"}
            or not family
            or family != family.strip()
            or normalized in questions
            or families.setdefault(family, split) != split
            or not isinstance(scope, dict)
            or "question_binding" in scope
        ):
            raise ValueError("invalid or overlapping enrolled case")
        if isinstance(gold, dict) and set(gold) == {"grant"}:
            selected = [] if gold["grant"] is None else [gold["grant"]]
            if "required_grants" in scope:
                raise ValueError("single-study gold cannot bind a multi-study scope")
        else:
            selected = require_fields(gold, {"steps"})["steps"]
            required = scope.get("required_grants")
            if (
                not isinstance(selected, list)
                or not 2 <= len(selected) <= 3
                or any(type(index) is not int for index in selected)
                or not isinstance(required, list)
                or any(type(index) is not int for index in required)
                or sorted(required) != sorted(selected)
            ):
                raise ValueError("multi-study gold differs from required grants")
        scope = scope | {
            "question_binding": {
                "question": question,
                "grants": selected,
                "scope_sha256": scope_digest(scope),
            }
        }
        allowed = question_grants(question, scope)
        if planning_enabled(scope) and selected and not isinstance(row.get("intent"), list):
            raise ValueError("planning cases require independently reviewed intent")
        if "answer_language" in scope and scope["answer_language"] != language:
            raise ValueError("answer language differs from the training row")
        if "intent" in row and row["intent"] is None:
            raise ValueError("scenario intent cannot be null")
        verify_bound_semantics(question, scope, allowed, row.get("intent"))
        metadata = {"family": family, "language": language}
        if "intent" in row:
            metadata["intent"] = row["intent"]
        cases[split].append(
            (
                question,
                scope,
                gold,
                "human_review_pending" if selected else "model_refused",
                metadata,
            )
        )
        questions.add(normalized)
    if not all(cases.values()):
        raise ValueError("enrolled plan requires independent train and validation cases")
    return cases, sha256(payload).hexdigest()
