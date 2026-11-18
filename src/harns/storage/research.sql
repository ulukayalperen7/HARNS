CREATE TABLE completed_runs (
    run_id uuid PRIMARY KEY,
    attempt_id uuid NOT NULL UNIQUE,
    fingerprint text NOT NULL,
    record jsonb NOT NULL,
    completed_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (record->>'run_id' = run_id::text),
    CHECK (record->>'attempt_id' = attempt_id::text)
);

CREATE TABLE run_inputs (
    run_id uuid NOT NULL REFERENCES completed_runs(run_id),
    snapshot_id uuid NOT NULL REFERENCES snapshots(snapshot_id),
    PRIMARY KEY (run_id, snapshot_id)
);

CREATE TRIGGER immutable_run BEFORE UPDATE OR DELETE ON completed_runs
FOR EACH ROW EXECUTE FUNCTION immutable_record();

CREATE TRIGGER immutable_run_input BEFORE UPDATE OR DELETE ON run_inputs
FOR EACH ROW EXECUTE FUNCTION immutable_record();
