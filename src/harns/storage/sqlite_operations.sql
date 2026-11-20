CREATE TABLE study_operations (
    operation_id TEXT PRIMARY KEY NOT NULL,
    submission_id TEXT NOT NULL UNIQUE,
    attempt_id TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL,
    record TEXT NOT NULL CHECK(json_valid(record)),
    CHECK(length(CAST(record AS BLOB)) <= 131072),
    CHECK(COALESCE(json_extract(record, '$.operation_id') = operation_id, 0)),
    CHECK(COALESCE(json_extract(record, '$.submission_id') = submission_id, 0)),
    CHECK(COALESCE(json_extract(record, '$.attempt_id') = attempt_id, 0)),
    CHECK(COALESCE(json_extract(record, '$.created_at') = created_at, 0)),
    CHECK(COALESCE(json_extract(record, '$.kind') IN ('weekday', 'technical'), 0))
);
CREATE INDEX study_operation_order ON study_operations(created_at DESC, operation_id DESC);
CREATE TABLE study_operation_signals (
    operation_id TEXT PRIMARY KEY NOT NULL REFERENCES study_operations(operation_id),
    action TEXT NOT NULL CHECK(action IN ('dispatch', 'cancel')),
    at TEXT NOT NULL,
    record TEXT NOT NULL CHECK(json_valid(record)),
    CHECK(length(CAST(record AS BLOB)) <= 1024),
    CHECK(COALESCE(json_extract(record, '$.operation_id') = operation_id, 0)),
    CHECK(COALESCE(json_extract(record, '$.action') = action, 0)),
    CHECK(COALESCE(json_extract(record, '$.at') = at, 0))
);
CREATE TRIGGER immutable_study_operation_update BEFORE UPDATE ON study_operations
BEGIN SELECT RAISE(ABORT, 'study operation is immutable'); END;
CREATE TRIGGER immutable_study_operation_delete BEFORE DELETE ON study_operations
BEGIN SELECT RAISE(ABORT, 'study operation is immutable'); END;
CREATE TRIGGER immutable_study_signal_update BEFORE UPDATE ON study_operation_signals
BEGIN SELECT RAISE(ABORT, 'study operation signal is immutable'); END;
CREATE TRIGGER immutable_study_signal_delete BEFORE DELETE ON study_operation_signals
BEGIN SELECT RAISE(ABORT, 'study operation signal is immutable'); END;
