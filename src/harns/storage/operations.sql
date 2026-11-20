CREATE TABLE study_operations (
    operation_id uuid PRIMARY KEY,
    submission_id uuid NOT NULL UNIQUE,
    attempt_id uuid NOT NULL UNIQUE,
    created_at timestamptz NOT NULL,
    record jsonb NOT NULL,
    CHECK (octet_length(record::text) <= 131072),
    CHECK (COALESCE(record->>'operation_id' = operation_id::text, false)),
    CHECK (COALESCE(record->>'submission_id' = submission_id::text, false)),
    CHECK (COALESCE(record->>'attempt_id' = attempt_id::text, false)),
    CHECK (COALESCE((record->>'created_at')::timestamptz = created_at, false)),
    CHECK (COALESCE(record->>'kind' IN ('weekday', 'technical'), false))
);
CREATE INDEX study_operation_order ON study_operations(created_at DESC, operation_id DESC);
CREATE TABLE study_operation_signals (
    operation_id uuid PRIMARY KEY REFERENCES study_operations(operation_id),
    action text NOT NULL CHECK (action IN ('dispatch', 'cancel')),
    at timestamptz NOT NULL,
    record jsonb NOT NULL,
    CHECK (octet_length(record::text) <= 1024),
    CHECK (COALESCE(record->>'operation_id' = operation_id::text, false)),
    CHECK (COALESCE(record->>'action' = action, false)),
    CHECK (COALESCE((record->>'at')::timestamptz = at, false))
);
CREATE TRIGGER immutable_study_operation BEFORE UPDATE OR DELETE ON study_operations
FOR EACH ROW EXECUTE FUNCTION immutable_record();
CREATE TRIGGER immutable_study_signal BEFORE UPDATE OR DELETE ON study_operation_signals
FOR EACH ROW EXECUTE FUNCTION immutable_record();
