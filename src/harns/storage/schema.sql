CREATE TABLE snapshots (
    snapshot_id uuid PRIMARY KEY,
    attempt_id uuid NOT NULL UNIQUE,
    fingerprint text NOT NULL,
    manifest jsonb NOT NULL,
    published_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (manifest->>'snapshot_id' = snapshot_id::text),
    CHECK (manifest->>'attempt_id' = attempt_id::text)
);

CREATE FUNCTION immutable_record() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'published research records are immutable';
END;
$$;

CREATE TRIGGER immutable_snapshot BEFORE UPDATE OR DELETE ON snapshots
FOR EACH ROW EXECUTE FUNCTION immutable_record();
