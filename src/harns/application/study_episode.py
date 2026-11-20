"""Read-only possession replay of an authenticated, closed FX-study episode."""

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
) -> dict[str, Any]:
    cutoff = _instant(as_of.isoformat())
    if type(limit) is not int or type(offset) is not int or not 1 <= limit <= 20 or offset < 0:
        raise ValueError("select a limit of 1 to 20 and a nonnegative offset")
    if offset > 2**63 - 1:
        raise ValueError("episode offset is too large")
    window = candidates(cutoff, limit + 1, offset)
    entries = []
    unavailable = 0
    for run_id in window[:limit]:
        episode = replay(run_id, cutoff)
        if episode["state"] != "verified":
            if episode["reason"] != "episode_not_visible":
                unavailable += 1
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
    return {
        "state": "listed",
        "as_of": cutoff.isoformat(),
        "visibility_policy": VISIBILITY_POLICY,
        "point_in_time_eligible": False,
        "episodes": entries,
        "unavailable_count": unavailable,
        "next_offset": offset + limit if len(window) > limit else None,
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
) -> dict[str, Any]:
    """A closure witnesses retained inputs; earlier partial history is withheld."""
    identifier(run_id)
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
        return {
            **base,
            "state": "verified",
            "study": study,
            "evidence": saved,
            "interpretation": interpretation,
            "closing_review": review,
            "closure": {"at": closing.command.at.isoformat(), "receipt": asdict(receipt_ref)},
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
