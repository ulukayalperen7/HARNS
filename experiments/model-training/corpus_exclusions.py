"""Verify reviewed question hashes and protected evidence in recorded routing scopes."""

import json
import re
from collections import defaultdict
from datetime import date, timedelta
from hashlib import sha256
from uuid import UUID
from zoneinfo import ZoneInfo

from enrolled_plan import normalize_question

from harns.application.model_routing import cutoff_day

SHA256 = re.compile(r"[0-9a-f]{64}")


def symbol_key(value):
    if not isinstance(value, str) or not value or value != value.strip():
        raise ValueError("protected issuer must be a nonempty symbol")
    return value.upper().removesuffix(".IS")


def dated(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("protected window requires ISO dates")
    return date.fromisoformat(value)


def references(payload):
    if isinstance(payload, dict):
        if set(payload) == {"digest", "key", "size"}:
            yield payload["digest"]
        else:
            for value in payload.values():
                yield from references(value)
    elif isinstance(payload, list):
        for value in payload:
            yield from references(value)


class CorpusExclusions:
    def __init__(self, index):
        self.questions = set()
        self.families = set()
        self.unseen = set()
        self.windows = defaultdict(list)
        self.evidence = set()
        self.versioned = isinstance(index, dict)
        if index is None:
            return
        if self.versioned:
            if (
                set(index)
                != {"schema", "questions", "unseen_issuers", "windows", "evidence_sha256"}
                or index["schema"] != "harns.corpus-exclusions/2"
                or any(
                    not isinstance(value, list) for key, value in index.items() if key != "schema"
                )
            ):
                raise ValueError("invalid scoped protected evaluation index")
            questions = index["questions"]
            self.unseen = {symbol_key(issuer) for issuer in index["unseen_issuers"]}
            for rule in index["windows"]:
                if not isinstance(rule, dict) or set(rule) != {"symbol", "start", "end"}:
                    raise ValueError("protected market window requires symbol, start and end")
                start, end = dated(rule["start"]), dated(rule["end"])
                if start > end:
                    raise ValueError("protected market window has reversed dates")
                self.windows[symbol_key(rule["symbol"])].append((start, end))
            for digest in index["evidence_sha256"]:
                if not isinstance(digest, str) or not SHA256.fullmatch(digest):
                    raise ValueError("evidence exclusion must contain a SHA-256")
                self.evidence.add(digest)
        else:
            questions = index
        if not isinstance(questions, list) or not questions:
            raise ValueError("protected evaluation index must contain reviewed entries")
        for entry in questions:
            if not isinstance(entry, dict) or set(entry) != {"family", "question_sha256"}:
                raise ValueError(
                    "protected evaluation index requires a SHA-256 and reviewed family"
                )
            question, family = entry["question_sha256"], entry["family"]
            if (
                not isinstance(question, str)
                or not SHA256.fullmatch(question)
                or not isinstance(family, str)
                or not family.strip()
            ):
                raise ValueError(
                    "protected evaluation index requires a SHA-256 and reviewed family"
                )
            self.questions.add(question)
            self.families.add(family)
            if not self.versioned and family.startswith("issuer:"):
                self.unseen.add(symbol_key(family.removeprefix("issuer:")))

    def verify_question(self, question, family):
        if (
            sha256(normalize_question(question).encode()).hexdigest() in self.questions
            or family in self.families
        ):
            raise ValueError("supervision overlaps protected evaluation wording or source family")

    def verify_scope(self, symbols, grants, snapshot):
        if self.unseen & {symbol_key(symbol) for symbol in symbols}:
            raise ValueError("routing inputs contain a protected issuer")
        if not self.windows and not self.evidence:
            return
        if self.evidence.intersection(references(grants)):
            raise ValueError("routing input exposes protected evidence")
        for grant in grants:
            request = grant.get("request", {})
            keys = request.get("snapshot_ids", ())
            if "snapshot_id" in request:
                keys = [request["snapshot_id"], *keys]
            if grant.get("flexible_window"):
                # The prompt can disclose any retained date under a flexible grant.
                end = None
            else:
                end = request.get("parameters", {}).get("as_of")
            for key in keys:
                record = snapshot(UUID(key))
                if any(
                    ref and ref.digest in self.evidence for ref in (record.capture, record.prices)
                ):
                    raise ValueError("routing input exposes protected evidence")
                rules = self.windows[symbol_key(record.symbol)]
                if not rules:
                    continue
                # Indicator warm-up and event anchors may use the retained portion before
                # an explicit research start. Protect that input window as well.
                coverage = json.loads(record.details_json)
                lower = dated(coverage["start"])
                upper = dated(coverage["end_exclusive"]) - timedelta(days=1)
                if end is not None:
                    upper = min(upper, cutoff_day(end, ZoneInfo("Europe/Istanbul")))
                if lower <= upper and any(
                    lower <= last and first <= upper for first, last in rules
                ):
                    raise ValueError("routing input overlaps a protected market window")
