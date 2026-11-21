"""Read-only possession replay of an authenticated, closed study episode."""

from collections.abc import Callable
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from harns.application.lifecycle import (
    REVIEW_CLOSURE_ACTOR,
    LifecycleRepository,
    LifecycleService,
)
from harns.application.snapshots import ArtifactStore
from harns.application.study_evidence import StudyEvidence
from harns.application.study_interpretation import InterpretationRepository, StudyInterpretation
from harns.application.study_review import StudyReviewRepository
from harns.application.verification import read_json, require_string
from harns.domain.reference import identifier

VISIBILITY_POLICY = "closed-episode-possession/1"


def _instant(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("aware episode timestamp required")
    return parsed.astimezone(UTC)


def list_study_episodes(
    as_of: datetime,
    candidates: Callable[[datetime, int, int], tuple[UUID, ...]],
    replay: Callable[[UUID, datetime], dict[str, Any]],
    *,
    limit: int,
    offset: int,
    symbol: str | None = None,
) -> dict[str, Any]:
    cutoff = _instant(as_of.isoformat())
    if type(limit) is not int or type(offset) is not int or not 1 <= limit <= 20 or offset < 0:
        raise ValueError("select a limit of 1 to 20 and a nonnegative offset")
    if offset > 2**63 - 1:
        raise ValueError("episode offset is too large")
    if symbol is not None:
        symbol = symbol.strip().upper().removesuffix(".IS")
        if not symbol or len(symbol) > 32 or not symbol.isascii() or not symbol.isalnum():
            raise ValueError("select a BIST symbol")
    scan_limit = 50 if symbol is not None else limit
    window = candidates(cutoff, scan_limit + 1, offset)
    entries = []
    unavailable = 0
    scanned = 0
    for run_id in window[:scan_limit]:
        scanned += 1
        episode = replay(run_id, cutoff)
        if episode["state"] != "verified":
            if episode["reason"] != "episode_not_visible":
                unavailable += 1
            continue
        if symbol is not None and not any(
            item["symbol"].upper().removesuffix(".IS") == symbol for item in episode["sources"]
        ):
            continue
        entries.append(
            {
                "run_id": episode["run_id"],
                "closed_at": episode["closure"]["at"],
                "closure_receipt": episode["closure"]["receipt"],
                "assessment": episode["study"]["run"]["assessment"],
                "disposition": episode["closing_review"]["disposition"],
            }
        )
        if len(entries) == limit:
            break
    return {
        "state": "listed",
        "as_of": cutoff.isoformat(),
        "visibility_policy": VISIBILITY_POLICY,
        "point_in_time_eligible": False,
        "episodes": entries,
        "unavailable_count": unavailable,
        "next_offset": offset + scanned if len(window) > scanned else None,
    }


def replay_study_episode(
    run_id: UUID,
    as_of: datetime,
    artifacts: ArtifactStore,
    lifecycle: LifecycleRepository,
    evidence: StudyEvidence,
    interpretations: InterpretationRepository,
    reviews: StudyReviewRepository,
    inspect: Callable[[UUID], dict[str, Any]],
    *,
    memory: str | None = None,
) -> dict[str, Any]:
    """A closure witnesses retained inputs; earlier partial history is withheld."""
    identifier(run_id)
    if memory not in {None, "temporal", "episodic", "procedural"}:
        raise ValueError("select a supported research memory")
    cutoff = _instant(as_of.isoformat())
    base = {
        "run_id": str(run_id),
        "as_of": cutoff.isoformat(),
        "visibility_policy": VISIBILITY_POLICY,
        "mode": "stored_view_replay",
        "point_in_time_eligible": False,
    }
    try:
        run, events = LifecycleService(artifacts, lifecycle).inspect(run_id)
        if run.state != "CLOSED" or not events:
            raise ValueError("closed episode required")
        closing = events[-1]
        if closing.command.at > cutoff:
            return {**base, "state": "unsafe_to_answer", "reason": "episode_not_visible"}
        if closing.command.actor_id != REVIEW_CLOSURE_ACTOR:
            raise ValueError("authenticated closure required")
        receipt_ref = closing.command.artifact
        assert receipt_ref is not None
        receipt = read_json(artifacts.read(receipt_ref))
        assert isinstance(receipt, dict)
        review = receipt["closing_review"]
        if reviews.get(UUID(review["review_id"])) != review:
            raise ValueError("closing review is unavailable")
        attempt_id = UUID(review["attempt_id"])
        attempt = interpretations.get(attempt_id)
        if attempt is None or attempt.run_id != run_id or attempt.result is None:
            raise ValueError("closing interpretation is unavailable")
        # The authenticated review anchors the result before closure; reservations
        # alone have no result timestamp and cannot establish historical visibility.
        review_at = _instant(review["at"])
        if not run.created_at <= _instant(attempt.created_at) <= review_at <= closing.command.at:
            raise ValueError("episode timestamp order differs")
        if attempt.request.size > 16384:
            raise ValueError("interpretation request size limit")
        request = read_json(artifacts.read(attempt.request))
        if not isinstance(request, dict) or not isinstance(request.get("model"), dict):
            raise ValueError("retained model profile required")
        profile = {
            require_string(key): require_string(value) for key, value in request["model"].items()
        }

        def no_inference(_: bytes) -> bytes:
            raise AssertionError("episode replay cannot invoke a model")

        interpretation = StudyInterpretation(
            evidence, artifacts, interpretations, profile, no_inference
        ).get(run_id, attempt_id)
        if (
            interpretation is None
            or interpretation["state"] != "verified"
            or attempt.result.digest != review["interpretation_result_digest"]
        ):
            raise ValueError("closing interpretation differs")
        saved = evidence.get(run_id)
        if (
            saved is None
            or not run.created_at <= _instant(saved["binding"]["selected_at"]) <= review_at
        ):
            raise ValueError("evidence timestamp differs")
        study = inspect(run_id)
        config = read_json(artifacts.read(run.configuration))
        if not isinstance(config, dict):
            raise ValueError("pinned study configuration required")
        manifests = config["snapshots"] if "snapshots" in config else [config["snapshot"]]
        sources = [
            {key: manifest[key] for key in ("symbol", "instrument_id", "snapshot_id")}
            for manifest in manifests
        ]
        closure = {"at": closing.command.at.isoformat(), "receipt": asdict(receipt_ref)}
        if memory is not None:
            bundle = saved["bundle"]
            recalled = {
                **base,
                "state": "verified",
                "memory": memory,
                "closure": closure,
                "sources": sources,
                "measurement_as_of": bundle["as_of"],
                "evidence": saved["binding"],
                "assessment": run.assessment,
            }
            if memory == "temporal":
                return {
                    **recalled,
                    "observations": bundle["evidence"],
                    "caveats": bundle["caveats"],
                    "assumptions": bundle["measurement_assumptions"],
                }
            if memory == "procedural":
                return {
                    **recalled,
                    "workflow": asdict(run.policy),
                    "request": study["request"],
                    "transitions": [
                        {
                            "stage": event.command.target,
                            "actor_role": event.command.actor_role,
                            "skip_reason": event.command.skip_reason,
                        }
                        for event in events
                    ],
                    "selection_reasons": bundle["selection_reasons"],
                    "prompt_version": interpretation["prompt_version"],
                    "schema_version": interpretation["schema_version"],
                    "interpretation_request": interpretation["request"],
                    "interpretation_instructions": request["messages"][0]["content"],
                    "inference_settings": request["settings"],
                    "model": profile,
                }
            return {
                **recalled,
                "request": study["request"],
                "financial_run": study["source_run"],
                "interpretation": interpretation["interpretation"],
                "interpretation_result": interpretation["result"],
                "closing_review": review,
            }
        return {
            **base,
            "state": "verified",
            "sources": sources,
            "study": study,
            "evidence": saved,
            "interpretation": interpretation,
            "closing_review": review,
            "closure": closure,
            "limitations": [
                "Recorded possession at authenticated closure; not public-information replay.",
                "Descriptive financial eligibility and measured assessment remain unchanged.",
                "Only the closing interpretation and review are returned.",
                "Retained policies are reverified with installed code; no inference.",
            ],
        }
    except (ValueError, OSError, KeyError, TypeError):
        return {
            **base,
            "state": "unsafe_to_answer",
            "reason": "retained_episode_unavailable_or_invalid",
        }
