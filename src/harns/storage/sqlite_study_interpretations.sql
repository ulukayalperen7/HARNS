CREATE TABLE study_interpretation_attempts (
    attempt_id TEXT NOT NULL PRIMARY KEY,
    run_id TEXT NOT NULL,
    policy_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    request_digest TEXT NOT NULL CHECK(
        length(request_digest) = 64 AND request_digest NOT GLOB '*[^0-9a-f]*'
    ),
    request_size INTEGER NOT NULL CHECK(request_size > 0),
    created_at TEXT NOT NULL CHECK(
        created_at GLOB '????-??-??T??:??:??*+00:00' AND julianday(created_at) IS NOT NULL
    ),
    FOREIGN KEY(run_id, policy_id, policy_version)
        REFERENCES study_evidence_bindings(run_id, policy_id, policy_version)
) STRICT;
CREATE TABLE study_interpretation_results (
    attempt_id TEXT NOT NULL PRIMARY KEY REFERENCES study_interpretation_attempts(attempt_id),
    result_digest TEXT NOT NULL CHECK(
        length(result_digest) = 64 AND result_digest NOT GLOB '*[^0-9a-f]*'
    ),
    result_size INTEGER NOT NULL CHECK(result_size > 0)
) STRICT;
CREATE TRIGGER immutable_study_interpretation_attempt_update
BEFORE UPDATE ON study_interpretation_attempts
BEGIN SELECT RAISE(ABORT, 'study interpretation attempt is immutable'); END;
CREATE TRIGGER immutable_study_interpretation_attempt_delete
BEFORE DELETE ON study_interpretation_attempts
BEGIN SELECT RAISE(ABORT, 'study interpretation attempt is immutable'); END;
CREATE TRIGGER immutable_study_interpretation_attempt_replace
BEFORE INSERT ON study_interpretation_attempts
WHEN EXISTS (SELECT 1 FROM study_interpretation_attempts WHERE attempt_id = NEW.attempt_id)
BEGIN SELECT RAISE(ABORT, 'study interpretation attempt is immutable'); END;
CREATE TRIGGER immutable_study_interpretation_result_update
BEFORE UPDATE ON study_interpretation_results
BEGIN SELECT RAISE(ABORT, 'study interpretation result is immutable'); END;
CREATE TRIGGER immutable_study_interpretation_result_delete
BEFORE DELETE ON study_interpretation_results
BEGIN SELECT RAISE(ABORT, 'study interpretation result is immutable'); END;
CREATE TRIGGER immutable_study_interpretation_result_replace
BEFORE INSERT ON study_interpretation_results
WHEN EXISTS (SELECT 1 FROM study_interpretation_results WHERE attempt_id = NEW.attempt_id)
BEGIN SELECT RAISE(ABORT, 'study interpretation result is immutable'); END;
