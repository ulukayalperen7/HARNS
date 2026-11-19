CREATE TABLE harness_sessions (
    run_id uuid PRIMARY KEY,
    creation_attempt uuid NOT NULL UNIQUE,
    record jsonb NOT NULL,
    CHECK (record->>'run_id' = run_id::text),
    CHECK (record->>'creation_attempt' = creation_attempt::text),
    CHECK (jsonb_typeof(record->'revision') = 'number')
);

CREATE TABLE lifecycle_events (
    attempt_id uuid PRIMARY KEY,
    run_id uuid NOT NULL REFERENCES harness_sessions(run_id),
    revision integer NOT NULL CHECK (revision > 0),
    record jsonb NOT NULL,
    UNIQUE (run_id, revision),
    CHECK (record->'command'->>'attempt_id' = attempt_id::text),
    CHECK (record->'before'->>'run_id' = run_id::text),
    CHECK (record->'after'->>'run_id' = run_id::text),
    CHECK ((record->'after'->>'revision')::integer = revision)
);

CREATE TRIGGER immutable_lifecycle_event BEFORE UPDATE OR DELETE ON lifecycle_events
FOR EACH ROW EXECUTE FUNCTION immutable_record();

CREATE FUNCTION guard_harness_session() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    matched boolean;
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'harness session deletion is forbidden';
    END IF;
    IF TG_OP = 'INSERT' THEN
        IF NEW.record->>'state' IS DISTINCT FROM 'CREATED'
           OR NEW.record->>'revision' IS DISTINCT FROM '0'
           OR NEW.record->'assessment' IS DISTINCT FROM 'null'::jsonb
           OR COALESCE(NEW.record->'last_event_at', 'null'::jsonb) <> 'null'::jsonb THEN
            RAISE EXCEPTION 'harness session must begin at creation';
        END IF;
        RETURN NEW;
    END IF;
    IF OLD.record->>'state' IN ('FAILED', 'CANCELLED', 'CLOSED') THEN
        RAISE EXCEPTION 'terminal harness session is immutable';
    END IF;
    IF NEW.run_id <> OLD.run_id OR NEW.creation_attempt <> OLD.creation_attempt
       OR NEW.record - ARRAY['state', 'revision', 'assessment', 'last_event_at']
          <> OLD.record - ARRAY['state', 'revision', 'assessment', 'last_event_at']
       OR (NEW.record->>'revision')::integer <> (OLD.record->>'revision')::integer + 1 THEN
        RAISE EXCEPTION 'harness session identity or revision differs';
    END IF;
    EXECUTE format(
        'SELECT EXISTS (SELECT 1 FROM %I.lifecycle_events '
        'WHERE run_id = $1 AND revision = $2 AND record->''before'' = $3 '
        'AND record->''after'' = $4)', TG_TABLE_SCHEMA
    ) INTO matched USING OLD.run_id, (NEW.record->>'revision')::integer, OLD.record, NEW.record;
    IF NOT matched THEN
        RAISE EXCEPTION 'harness header requires its corresponding journal event';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER guarded_harness_session BEFORE INSERT OR UPDATE OR DELETE ON harness_sessions
FOR EACH ROW EXECUTE FUNCTION guard_harness_session();
