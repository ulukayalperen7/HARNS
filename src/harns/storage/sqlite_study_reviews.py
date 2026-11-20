"""Append-only review records linked to verified interpretation results."""

from pathlib import Path
from typing import Any
from uuid import UUID

from harns.application.study_review import ReviewRequest, check_previous_review, check_review_retry
from harns.storage.sqlite_connection import connect, database_path

_RECENT = "SELECT * FROM study_reviews WHERE run_id = ? ORDER BY rowid DESC"


class SQLiteStudyReviews:
    def __init__(self, path: Path) -> None:
        self.path = database_path(path)

    def get(self, review_id: UUID) -> dict[str, Any] | None:
        with connect(self.path) as connection:
            row = connection.execute(
                "SELECT * FROM study_reviews WHERE review_id = ?", (str(review_id),)
            ).fetchone()
        return None if row is None else dict(row)

    def recent(self, run_id: UUID) -> list[dict[str, Any]]:
        with connect(self.path) as connection:
            return [dict(row) for row in connection.execute(_RECENT + " LIMIT 20", (str(run_id),))]

    def append(self, request: ReviewRequest, record: dict[str, Any]) -> dict[str, Any]:
        with connect(self.path, write=True) as connection:
            row = connection.execute(
                "SELECT * FROM study_reviews WHERE review_id = ?", (str(request.review_id),)
            ).fetchone()
            if row is not None:
                retained = dict(row)
                check_review_retry(retained, request)
                return retained
            previous = connection.execute(_RECENT + " LIMIT 1", (str(request.run_id),)).fetchone()
            check_previous_review(dict(previous) if previous is not None else None, request)
            row = connection.execute(
                "INSERT INTO study_reviews (review_id, run_id, attempt_id, previous_review_id, "
                "disposition, note, reviewer, at, interpretation_result_digest) VALUES "
                "(:review_id, :run_id, :attempt_id, :previous_review_id, :disposition, :note, "
                ":reviewer, :at, :interpretation_result_digest) RETURNING *",
                record,
            ).fetchone()
            assert row is not None
            return dict(row)
