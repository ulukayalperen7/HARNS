"""Retain a local human disposition separately from a study's measured assessment."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol
from uuid import UUID

from harns.application.study_interpretation import StudyInterpretation
from harns.application.verification import artifact_ref, require_fields, require_string
from harns.domain.reference import identifier
from harns.storage.errors import PublicationConflict

_DISPOSITIONS = {
    "ACCEPT": "Accept",
    "REJECT": "Reject",
    "REQUEST_MORE_ANALYSIS": "Request more analysis for",
}


class ReviewAuthenticationError(ValueError):
    """Local authentication was unavailable or did not complete."""


class ReviewHistoryConflict(PublicationConflict):
    """The review was prepared against a superseded disposition."""


@dataclass(frozen=True)
class ReviewRequest:
    review_id: UUID
    run_id: UUID
    attempt_id: UUID
    previous_review_id: UUID | None
    disposition: str
    note: str

    @classmethod
    def from_dict(cls, payload: object) -> "ReviewRequest":
        fields = require_fields(
            payload,
            {"review_id", "run_id", "attempt_id", "previous_review_id", "disposition", "note"},
        )
        previous = fields["previous_review_id"]
        request = cls(
            UUID(require_string(fields["review_id"])),
            UUID(require_string(fields["run_id"])),
            UUID(require_string(fields["attempt_id"])),
            None if previous is None else UUID(require_string(previous)),
            require_string(fields["disposition"]),
            require_string(fields["note"]).strip(),
        )
        for identity in (request.review_id, request.run_id, request.attempt_id):
            identifier(identity)
        if request.previous_review_id is not None:
            identifier(request.previous_review_id)
        if (
            request.disposition not in _DISPOSITIONS
            or not 0 < len(request.note) <= 1000
            or "\x00" in request.note
        ):
            raise ValueError("A review requires a supported disposition and a note.")
        return request

    def fields(self) -> dict[str, str | None]:
        return {
            "review_id": str(self.review_id),
            "run_id": str(self.run_id),
            "attempt_id": str(self.attempt_id),
            "previous_review_id": str(self.previous_review_id) if self.previous_review_id else None,
            "disposition": self.disposition,
            "note": self.note,
        }


def check_review_retry(record: dict[str, Any], request: ReviewRequest) -> None:
    if any(record[key] != value for key, value in request.fields().items()):
        raise PublicationConflict("study review differs from its retained identity")


def check_previous_review(latest: dict[str, Any] | None, request: ReviewRequest) -> None:
    previous_id = latest["review_id"] if latest else None
    if previous_id != request.fields()["previous_review_id"]:
        raise ReviewHistoryConflict("The review history changed. Refresh it and review again.")


class StudyReviewRepository(Protocol):
    def get(self, review_id: UUID) -> dict[str, Any] | None: ...

    def recent(self, run_id: UUID) -> list[dict[str, Any]]: ...

    def append(self, request: ReviewRequest, record: dict[str, Any]) -> dict[str, Any]: ...


class StudyReview:
    def __init__(
        self,
        interpretation: StudyInterpretation,
        repository: StudyReviewRepository,
        authenticate: Callable[[str], str | None] | None,
    ) -> None:
        self.interpretation = interpretation
        self.repository = repository
        self.authenticate = authenticate

    def recent(self, run_id: UUID) -> dict[str, Any]:
        identifier(run_id)
        return {
            "reviews": self.repository.recent(run_id),
            "can_record": self.authenticate is not None,
        }

    def record(self, request: ReviewRequest) -> dict[str, Any]:
        if self.authenticate is None:
            raise ReviewAuthenticationError(
                "Review requires the macOS desktop authentication window."
            )
        retained = self.repository.get(request.review_id)
        if retained is not None:
            check_review_retry(retained, request)
            return retained
        reviews = self.repository.recent(request.run_id)
        check_previous_review(reviews[0] if reviews else None, request)
        interpretation = self.interpretation.get(request.run_id, request.attempt_id)
        if interpretation is None or interpretation["state"] != "verified":
            raise ValueError("Review requires a verified interpretation of this study.")
        result = artifact_ref(interpretation["result"])
        disposition = _DISPOSITIONS[request.disposition]
        reviewer = self.authenticate(
            f"{disposition} study {str(request.run_id)[:8]} and save the review."
        )
        if not reviewer:
            raise ReviewAuthenticationError(
                "Device authentication did not complete. No review was saved."
            )
        record = {
            **request.fields(),
            "reviewer": reviewer,
            "at": datetime.now(UTC).isoformat(),
            "interpretation_result_digest": result.digest,
        }
        return self.repository.append(request, record)
