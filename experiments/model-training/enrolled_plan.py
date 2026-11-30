"""Load reviewed bilingual questions, frozen grants and source-family split assignments."""

from hashlib import sha256

from harns.application.model_routing import question_grants, scope_digest
from harns.application.verification import read_json, require_fields, require_string


def load_plan(path):
    payload = path.read_bytes()
    cases = {"train": [], "valid": []}
    families = {}
    questions = set()
    for raw in payload.splitlines():
        row = require_fields(
            read_json(raw), {"split", "family", "language", "question", "scope", "gold"}
        )
        split, language = row["split"], row["language"]
        family = require_string(row["family"])
        question = require_string(row["question"])
        scope = row["scope"]
        gold = row["gold"]
        if (
            not isinstance(split, str)
            or split not in cases
            or not isinstance(language, str)
            or language not in {"tr", "en"}
            or not family.strip()
            or question in questions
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
        question_grants(question, scope)
        cases[split].append(
            (
                question,
                scope,
                gold,
                "human_review_pending" if selected else "model_refused",
                {"family": family, "language": language},
            )
        )
        questions.add(question)
    if not all(cases.values()):
        raise ValueError("enrolled plan requires independent train and validation cases")
    return cases, sha256(payload).hexdigest()
