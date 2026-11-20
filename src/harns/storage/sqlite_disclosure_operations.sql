ALTER TABLE study_operations RENAME TO migration_study_operations;
ALTER TABLE study_operation_signals RENAME TO migration_study_operation_signals;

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
    CHECK(COALESCE(json_extract(record, '$.kind') IN (
        'weekday', 'technical', 'catch-up', 'disclosure-reaction'
    ), 0))
);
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

INSERT INTO study_operations (operation_id, submission_id, attempt_id, created_at, record)
    SELECT operation_id, submission_id, attempt_id, created_at, record FROM migration_study_operations;
INSERT INTO study_operation_signals (operation_id, action, at, record)
    SELECT operation_id, action, at, record FROM migration_study_operation_signals;
DROP TABLE migration_study_operation_signals;
DROP TABLE migration_study_operations;

CREATE INDEX study_operation_order ON study_operations(created_at DESC, operation_id DESC);
CREATE INDEX study_operation_chat_origin ON study_operations(
    json_extract(record, '$.origin.conversation_id'),
    json_extract(record, '$.origin.turn_id'),
    created_at DESC,
    operation_id DESC
);
CREATE TRIGGER immutable_study_operation_update BEFORE UPDATE ON study_operations
BEGIN SELECT RAISE(ABORT, 'study operation is immutable'); END;
CREATE TRIGGER immutable_study_operation_delete BEFORE DELETE ON study_operations
BEGIN SELECT RAISE(ABORT, 'study operation is immutable'); END;
CREATE TRIGGER immutable_study_signal_update BEFORE UPDATE ON study_operation_signals
BEGIN SELECT RAISE(ABORT, 'study operation signal is immutable'); END;
CREATE TRIGGER immutable_study_signal_delete BEFORE DELETE ON study_operation_signals
BEGIN SELECT RAISE(ABORT, 'study operation signal is immutable'); END;

CREATE TABLE desktop_disclosure_inputs (
    digest TEXT PRIMARY KEY,
    ref TEXT NOT NULL CHECK (json_valid(ref))
) STRICT;
