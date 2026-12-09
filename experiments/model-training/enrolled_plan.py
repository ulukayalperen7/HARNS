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
    enrollment = {}
    questions = set()
    for raw in payload.splitlines():
        value = read_json(raw)
        required = {"split", "family", "language", "question", "scope", "gold"}
        optional = {"intent", "id", "followup_of", "evidence_kind"}
        row = require_fields(
            value, required | (value.keys() & optional if isinstance(value, dict) else set())
        )
        split, language = row["split"], row["language"]
        family = require_string(row["family"])
        question = require_string(row["question"])
        normalized = normalize_question(question)
        scope = row["scope"]
        gold = row["gold"]
        identity, parent = row.get("id"), row.get("followup_of")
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
        if "evidence_kind" in row and row["evidence_kind"] not in {
            "real",
            "synthetic",
            "counterfactual",
            "no_evidence",
        }:
            raise ValueError("invalid enrolled evidence kind")
        if "id" in row and (
            not isinstance(identity, str) or not identity or identity in enrollment
        ):
            raise ValueError("duplicate or invalid enrolled identity")
        strategy = gold == {"strategy": True}
        withholding = isinstance(gold, dict) and set(gold) == {"withhold"}
        if strategy:
            if scope.get("purpose") != "strategy" or not isinstance(scope.get("strategy"), dict):
                raise ValueError("strategy gold requires enrolled strategy scope")
            if row.get("intent") != [{"name": "run_backtest", "request": scope["strategy"]}]:
                raise ValueError("strategy scope differs from reviewed intent")
            selected = []
        elif withholding:
            if scope.get("descriptive") is not False or "required_grants" in scope:
                raise ValueError("withholding gold requires a single strict grant")
            selected = [gold["withhold"]]
        elif isinstance(gold, dict) and set(gold) == {"grant"}:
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
        if not strategy:
            verify_bound_semantics(question, scope, allowed, row.get("intent"))
        binding = (split, family, scope_digest(scope), selected)
        if "followup_of" in row and (
            identity is None
            or not isinstance(parent, str)
            or not selected
            or enrollment.get(parent) != binding
        ):
            raise ValueError(
                "follow-up requires an earlier answer with the same scope, split and family"
            )
        if identity is not None:
            enrollment[identity] = binding
        metadata = {"family": family, "language": language} | {
            key: row[key] for key in optional & row.keys()
        }
        cases[split].append(
            (
                question,
                scope,
                gold,
                "study_quality_or_lifecycle_blocked"
                if withholding
                else "human_review_pending"
                if selected or strategy
                else "model_refused",
                metadata,
            )
        )
        questions.add(normalized)
    if not all(cases.values()):
        raise ValueError("enrolled plan requires independent train and validation cases")
    return cases, sha256(payload).hexdigest()
