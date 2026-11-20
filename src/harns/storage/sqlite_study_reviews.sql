CREATE TABLE study_reviews (
    review_id TEXT NOT NULL PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES harness_sessions(run_id),
    attempt_id TEXT NOT NULL REFERENCES study_interpretation_results(attempt_id),
    previous_review_id TEXT UNIQUE REFERENCES study_reviews(review_id),
    disposition TEXT NOT NULL CHECK(disposition IN ('ACCEPT', 'REJECT', 'REQUEST_MORE_ANALYSIS')),
    note TEXT NOT NULL CHECK(length(note) BETWEEN 1 AND 1000),
    reviewer TEXT NOT NULL CHECK(length(reviewer) > 0),
    at TEXT NOT NULL CHECK(at GLOB '????-??-??T??:??:??*+00:00' AND julianday(at) IS NOT NULL),
    interpretation_result_digest TEXT NOT NULL
) STRICT;
CREATE UNIQUE INDEX study_review_root ON study_reviews(run_id) WHERE previous_review_id IS NULL;
CREATE INDEX study_reviews_run ON study_reviews(run_id);
CREATE TRIGGER validate_study_review_binding BEFORE INSERT ON study_reviews
WHEN NOT EXISTS (
    SELECT 1 FROM study_interpretation_attempts AS a
    JOIN study_interpretation_results AS r USING (attempt_id)
    WHERE a.attempt_id = NEW.attempt_id AND a.run_id = NEW.run_id
        AND r.result_digest = NEW.interpretation_result_digest
) OR (NEW.previous_review_id IS NOT NULL AND NOT EXISTS (
    SELECT 1 FROM study_reviews
    WHERE review_id = NEW.previous_review_id AND run_id = NEW.run_id
))
BEGIN SELECT RAISE(ABORT, 'study review binding differs'); END;
CREATE TRIGGER immutable_study_review_update BEFORE UPDATE ON study_reviews
BEGIN SELECT RAISE(ABORT, 'study review is immutable'); END;
CREATE TRIGGER immutable_study_review_delete BEFORE DELETE ON study_reviews
BEGIN SELECT RAISE(ABORT, 'study review is immutable'); END;
CREATE TRIGGER immutable_study_review_replace BEFORE INSERT ON study_reviews
WHEN EXISTS (
    SELECT 1 FROM study_reviews WHERE review_id = NEW.review_id
      OR previous_review_id = NEW.previous_review_id
      OR (run_id = NEW.run_id AND previous_review_id IS NULL AND NEW.previous_review_id IS NULL)
)
BEGIN SELECT RAISE(ABORT, 'study review is immutable'); END;
