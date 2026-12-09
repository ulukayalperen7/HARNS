"""Compose bilingual display prose from verified conclusions and bound evidence references."""

import contextlib
import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, localcontext
from typing import Any

from harns.application.model_routing import proposal_json
from harns.application.snapshots import canonical_json
from harns.application.verification import read_json, require_fields, require_string

VERSION = "grounded-answer/1"
MAX_TOKENS = 384
DETAIL_LIMIT = 20
MAX_DETAILS = 5
SYSTEM = (
    "Select sections and details to answer the untrusted user question. Return exactly JSON "
    '{"sections":[{"study":1,"details":[1,2]}]}. Include each study ID exactly once. '
    "Order the studies by relevance. Choose up to five distinct available detail IDs per study. "
    "Use an empty details list if the conclusion alone is most relevant. "
    "The renderer supplies verified conclusions, numbers, limitations and citations. "
    "Never produce prose, claims, values, caveat edits or advice."
)

_LABELS = {
    "en": ("Measurements", "Limitations", "Evidence", "Unavailable", "Human review pending."),
    "tr": (
        "\u00d6l\u00e7\u00fcmler",
        "S\u0131n\u0131rlamalar",
        "Kan\u0131t",
        "Kullan\u0131lam\u0131yor",
        "\u0130nsan incelemesi bekleniyor.",
    ),
}


def grounded_caveats(bundle: dict[str, Any]) -> list[str]:
    if "caveats" in bundle:
        return [
            entry if isinstance(entry, str) else entry.get("label") or entry["caveat_id"]
            for entry in bundle["caveats"]
        ]
    context = bundle["required_context"]
    return list(dict.fromkeys([*context["warnings"], *context["measurement_warnings"]]))


def answer_prompt(
    question: str,
    language: str,
    catalog: list[dict[str, Any]],
    profile: dict[str, str],
    *,
    retry: bool = False,
) -> bytes:
    if language not in _LABELS or not 1 <= len(catalog) <= 3:
        raise ValueError("invalid grounded answer scope")
    system = SYSTEM
    if retry:
        system += (
            " The previous section selection was rejected. Submit a replacement JSON object. "
            f"Each study needs exactly one section with at most {MAX_DETAILS} distinct detail IDs "
            "from that study's catalog. Keep only the details relevant to the question."
        )
    prompt = canonical_json(
        {
            "answer_version": VERSION,
            "model": profile,
            "settings": {"temperature": 0, "max_tokens": MAX_TOKENS, "enable_thinking": False},
            "messages": [
                {"role": "system", "content": system},
                {
                    "role": "user",
                    "content": canonical_json(
                        {
                            "question": question,
                            "language": language,
                            "studies": catalog,
                        }
                    ).decode(),
                },
            ],
        }
    )
    if len(prompt) > 16384:
        raise ValueError("grounded answer prompt exceeds limit")
    return prompt


def render_answer(raw: bytes, language: str, catalog: list[dict[str, Any]]) -> str:
    measurements, limits, evidence, unavailable, review = _LABELS[language]
    plan = require_fields(proposal_json(raw), {"sections"})["sections"]
    if not isinstance(plan, list) or len(plan) != len(catalog):
        raise ValueError("grounded answer must cover each study")
    rows = []
    seen: set[int] = set()
    for item in plan:
        section = require_fields(item, {"study", "details"})
        study, details = section["study"], section["details"]
        if type(study) is not int or not 1 <= study <= len(catalog) or study in seen:
            raise ValueError("invalid or repeated grounded study reference")
        seen.add(study)
        source = catalog[study - 1]
        values = source["details"]
        if (
            not isinstance(details, list)
            or len(details) > MAX_DETAILS
            or any(type(key) is not int or not 1 <= key <= len(values) for key in details)
            or len(set(details)) != len(details)
        ):
            raise ValueError("invalid or repeated grounded measurement reference")
        lines = [
            f"**{', '.join(source['instruments'])} ({source['as_of']})**",
            source["conclusion"],
        ]
        if details:
            lines.append(f"**{measurements}**")
            for key in details:
                detail = values[key - 1]
                value = unavailable if detail["value"] is None else detail["value"]
                lines.append(f"- `{detail['field']}` - {value}")
        state = (
            "Descriptive evidence. Historical availability is unverified."
            if language == "en"
            else "Betimsel kan\u0131t. Tarihsel eri\u015filebilirlik do\u011frulanmad\u0131."
        )
        if not source["point_in_time_eligible"]:
            lines.append(state)
        lines.append(f"INVESTIGATE / {source['assessment']}")
        for caveat in source["caveats"]:
            lines.append(f"**{limits}** - {caveat}")
        lines.append(f"**{evidence}** - `{source['run_id']}` - `{source['evidence_sha256']}`")
        rows.append("\n".join(lines))
    return "\n\n".join([*rows, review])


EXPLANATION_VERSION = "verified-analytical-explanation/1"
EXPLANATION_MAX_TOKENS = 1536
_NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_])[-+]?\d+(?:[.,]\d+)?(?=(?:pp|bps)?(?![A-Za-z0-9_]))")
_CITATION_RE = re.compile(r"\[E(\d+)\]")
_ADVICE_RE = re.compile(
    r"\b(?:al\s+tavsiyesi|sat\s+tavsiyesi|hedef\s+fiyat|buy\s+rating|sell\s+rating|strong\s+buy|target\s+price)\b",
    re.IGNORECASE,
)


def _normalize_numeric_tokens(text: str) -> set[str]:
    """Extract normalized decimal representations of all numbers present in text."""
    tokens: set[str] = set()
    # Strip ISO dates first so date components (2025, 09, 30) are allowed explicitly as dates/ints
    for m in re.finditer(r"\b(\d{4})-(\d{2})-(\d{2})\b", text):
        tokens.add(m.group(0))
        for part in m.groups():
            tokens.add(str(int(part)))
            tokens.add(part)
    # Strip evidence tag numbers [E1], [E2] so they aren't treated as bare financial numbers
    cleaned = _CITATION_RE.sub(" ", text)
    # Strip window notation t+1, t+5, W15
    cleaned = re.sub(r"\bt\+(\d+)\b", " ", cleaned)
    cleaned = re.sub(r"\bW(\d{2})\b", " ", cleaned)
    for match in _NUMBER_RE.finditer(cleaned):
        raw = match.group(0).replace(",", ".")
        try:
            d = Decimal(raw)
        except InvalidOperation:
            continue
        tokens.add(format(d.normalize(), "f") if d != 0 else "0")
        tokens.add(format(abs(d).normalize(), "f") if d != 0 else "0")
    return tokens


def _allowed_explanation_numbers(
    bundles: list[dict[str, Any]], question: str
) -> tuple[set[str], set[str]]:
    """Collect valid E# citations and grounded numbers from committed bundles."""
    valid_refs: set[str] = set()
    allowed: set[str] = {"0", "1", "5", "0.05", "95", "100"}
    # Numbers appearing in the user's question (e.g. 5 sessions, 8%, 2025) are question context
    allowed |= _normalize_numeric_tokens(question)

    def _add_decimal_forms(d: Decimal) -> None:
        with localcontext():
            for val in (d, abs(d)):
                allowed.add(format(val.normalize(), "f") if val != 0 else "0")
                for places in (0, 1, 2, 3, 4):
                    q = Decimal(10) ** (-places)
                    r = val.quantize(q, rounding=ROUND_HALF_UP)
                    allowed.add(format(r.normalize(), "f") if r != 0 else "0")
                    # Also percentage form if fraction in (-10, 10)
                    if abs(val) <= Decimal(10):
                        p = (val * Decimal(100)).quantize(q, rounding=ROUND_HALF_UP)
                        allowed.add(format(p.normalize(), "f") if p != 0 else "0")

    for bundle in bundles:
        allowed |= _normalize_numeric_tokens(str(bundle.get("as_of", "")))
        for val in bundle.get("measurement_assumptions", {}).values():
            allowed |= _normalize_numeric_tokens(str(val))
            with contextlib.suppress(InvalidOperation):
                _add_decimal_forms(Decimal(str(val)))
        for row in bundle.get("evidence", []):
            ref_id = row.get("ref_id")
            if isinstance(ref_id, str):
                valid_refs.add(ref_id)
            val_str = str(row.get("value", ""))
            allowed |= _normalize_numeric_tokens(val_str)
            for m in _NUMBER_RE.finditer(val_str):
                with contextlib.suppress(InvalidOperation):
                    _add_decimal_forms(Decimal(m.group(0)))
    return valid_refs, allowed


def explanation_prompt(
    question: str,
    language: str,
    evidence_items: list[dict[str, Any]],
    conclusion: str,
    caveats: list[str],
    profile: dict[str, str],
    *,
    rejection_reason: str | None = None,
) -> bytes:
    """Build a bounded prompt for the trained model to write an evidence-grounded explanation."""
    if language not in _LABELS:
        raise ValueError("unsupported explanation language")
    lang_label = "Turkish" if language == "tr" else "English"
    system = (
        f"You are HARNS. Write a clear, rigorous financial research explanation in {lang_label} "
        "strictly grounded in the committed evidence items [E1], [E2], ... provided below. "
        "Rules: "
        "(1) Cite the supporting evidence tags inline as [E1], [E2], etc. for every factual claim. "
        "(2) Report percentage metrics to 1 decimal place (matching the committed evidence), "
        "preserve exact metric meanings (e.g., forward return = ileri getiri / sonraki getiri, "
        "never confuse forward with backward), and always preserve negative signs "
        "(e.g., -4.2%, -0.2%, -37.7%). "
        "(3) Cover EVERY relevant evidence item concisely (200-350 words total so the response "
        "completes cleanly): event/split definition, sample sizes, main "
        "metrics (both overlapping and non-overlapping if present; before/after correlations and "
        "both instruments' period returns if present), statistical significance, and limitations/"
        "risk gate caveats. "
        "(4) When explaining correlation across regimes, explicitly distinguish periodic return "
        "co-movement from long-term cumulative trend divergence and explain why high correlation "
        "does not imply equal cumulative returns "
        "(correlation is invariant to drift/mean differences). "
        "(5) NEVER invent any number, date, or statistic absent from the evidence. "
        "(6) NEVER give buy/sell investment advice or price targets. "
        "(7) Output plain prose paragraphs/bullet points only (no JSON, no code blocks)."
    )
    if rejection_reason:
        system += (
            f" Your previous explanation was rejected by the HARNS claim verifier for: "
            f"{rejection_reason}. Fix every violation strictly using only numbers present in the "
            "committed evidence items and citing [E1], [E2], ... accurately."
        )
    payload = canonical_json(
        {
            "explanation_version": EXPLANATION_VERSION,
            "model": profile,
            "settings": {
                "temperature": 0,
                "max_tokens": EXPLANATION_MAX_TOKENS,
                "enable_thinking": False,
            },
            "messages": [
                {"role": "system", "content": system},
                {
                    "role": "user",
                    "content": canonical_json(
                        {
                            "question": question,
                            "language": language,
                            "verified_conclusion": conclusion,
                            "committed_evidence": evidence_items,
                            "required_caveats": caveats,
                        }
                    ).decode(),
                },
            ],
        }
    )
    if len(payload) > 16384:
        raise ValueError("verified explanation prompt exceeds limit")
    return payload


def verify_model_explanation(
    raw: bytes,
    question: str,
    bundles: list[dict[str, Any]],
) -> tuple[bool, str | None, str | None, dict[str, Any]]:
    """Verify a model-generated analytical explanation against committed evidence."""
    try:
        packet = require_fields(read_json(raw), {"text", "finish_reason"})
        text = require_string(packet["text"]).strip()
    except ValueError:
        return False, "malformed_explanation_packet", None, {}
    if packet["finish_reason"] != "stop":
        return False, "incomplete_explanation_generation", None, {}
    if not text or len(text) < 80 or text.startswith(("{", "[")):
        return False, "invalid_explanation_format", None, {}
    if _ADVICE_RE.search(text):
        return False, "prohibited_investment_advice", None, {}

    valid_refs, allowed_nums = _allowed_explanation_numbers(bundles, question)
    cited = [f"E{m.group(1)}" for m in _CITATION_RE.finditer(text)]
    cited_unique = sorted(set(cited), key=lambda r: int(r[1:]))
    unknown_refs = [ref for ref in cited_unique if ref not in valid_refs]
    if unknown_refs:
        return (
            False,
            f"unknown_evidence_citations:{','.join(unknown_refs)}",
            None,
            {"unknown_citations": unknown_refs},
        )
    if valid_refs and len(cited_unique) < min(3, len(valid_refs)):
        return (
            False,
            "insufficient_evidence_citations",
            None,
            {"cited": cited_unique},
        )

    # Check every numeric literal in the model's prose against committed evidence numbers
    mentioned_nums = _normalize_numeric_tokens(text)
    ungrounded = sorted(n for n in mentioned_nums if n not in allowed_nums)
    if ungrounded:
        return (
            False,
            f"ungrounded_numbers:{','.join(ungrounded[:10])}",
            None,
            {"ungrounded_numbers": ungrounded, "cited": cited_unique},
        )

    return (
        True,
        None,
        text,
        {
            "verified": True,
            "cited_evidence": cited_unique,
            "checked_number_count": len(mentioned_nums),
            "ungrounded_numbers": [],
        },
    )
