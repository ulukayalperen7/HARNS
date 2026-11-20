CREATE TABLE snapshots (
    snapshot_id TEXT PRIMARY KEY NOT NULL,
    attempt_id TEXT NOT NULL UNIQUE,
    fingerprint TEXT NOT NULL,
    manifest TEXT NOT NULL CHECK(json_valid(manifest)),
    CHECK(COALESCE(json_extract(manifest, '$.snapshot_id') = snapshot_id, 0)),
    CHECK(COALESCE(json_extract(manifest, '$.attempt_id') = attempt_id, 0))
);
CREATE TABLE completed_runs (
    run_id TEXT PRIMARY KEY NOT NULL,
    attempt_id TEXT NOT NULL UNIQUE,
    fingerprint TEXT NOT NULL,
    record TEXT NOT NULL CHECK(json_valid(record)),
    CHECK(COALESCE(json_extract(record, '$.run_id') = run_id, 0)),
    CHECK(COALESCE(json_extract(record, '$.attempt_id') = attempt_id, 0))
);
CREATE TABLE run_inputs (
    run_id TEXT NOT NULL REFERENCES completed_runs(run_id),
    snapshot_id TEXT NOT NULL REFERENCES snapshots(snapshot_id),
    PRIMARY KEY(run_id, snapshot_id)
);
CREATE TABLE harness_sessions (
    run_id TEXT PRIMARY KEY NOT NULL,
    creation_attempt TEXT NOT NULL UNIQUE,
    record TEXT NOT NULL CHECK(json_valid(record)),
    CHECK(COALESCE(json_extract(record, '$.run_id') = run_id, 0)),
    CHECK(COALESCE(json_extract(record, '$.creation_attempt') = creation_attempt, 0)),
    CHECK(json_type(record, '$.revision') IS 'integer')
);
CREATE TABLE lifecycle_events (
    attempt_id TEXT PRIMARY KEY NOT NULL,
    run_id TEXT NOT NULL REFERENCES harness_sessions(run_id),
    revision INTEGER NOT NULL CHECK(revision > 0),
    record TEXT NOT NULL CHECK(json_valid(record)),
    UNIQUE(run_id, revision),
    CHECK(COALESCE(json_extract(record, '$.command.attempt_id') = attempt_id, 0)),
    CHECK(COALESCE(json_extract(record, '$.before.run_id') = run_id, 0)),
    CHECK(COALESCE(json_extract(record, '$.after.run_id') = run_id, 0)),
    CHECK(COALESCE(json_extract(record, '$.after.revision') = revision, 0))
);
CREATE TRIGGER immutable_snapshot_update BEFORE UPDATE ON snapshots
BEGIN SELECT RAISE(ABORT, 'published snapshot is immutable'); END;
CREATE TRIGGER immutable_snapshot_delete BEFORE DELETE ON snapshots
BEGIN SELECT RAISE(ABORT, 'published snapshot is immutable'); END;
CREATE TRIGGER immutable_run_update BEFORE UPDATE ON completed_runs
BEGIN SELECT RAISE(ABORT, 'completed run is immutable'); END;
CREATE TRIGGER immutable_run_delete BEFORE DELETE ON completed_runs
BEGIN SELECT RAISE(ABORT, 'completed run is immutable'); END;
CREATE TRIGGER immutable_input_update BEFORE UPDATE ON run_inputs
BEGIN SELECT RAISE(ABORT, 'run input is immutable'); END;
CREATE TRIGGER immutable_input_delete BEFORE DELETE ON run_inputs
BEGIN SELECT RAISE(ABORT, 'run input is immutable'); END;
CREATE TRIGGER immutable_event_update BEFORE UPDATE ON lifecycle_events
BEGIN SELECT RAISE(ABORT, 'lifecycle event is immutable'); END;
CREATE TRIGGER immutable_event_delete BEFORE DELETE ON lifecycle_events
BEGIN SELECT RAISE(ABORT, 'lifecycle event is immutable'); END;
CREATE TRIGGER guard_session_insert BEFORE INSERT ON harness_sessions
WHEN json_extract(NEW.record, '$.state') IS NOT 'CREATED'
  OR json_extract(NEW.record, '$.revision') IS NOT 0
  OR json_type(NEW.record, '$.assessment') IS NOT 'null'
  OR json_type(NEW.record, '$.last_event_at') IS NOT 'null'
BEGIN SELECT RAISE(ABORT, 'initial lifecycle creation required'); END;
CREATE TRIGGER guard_session_delete BEFORE DELETE ON harness_sessions
BEGIN SELECT RAISE(ABORT, 'harness session deletion is forbidden'); END;
CREATE TRIGGER guard_session_update BEFORE UPDATE ON harness_sessions
BEGIN
    SELECT CASE WHEN json_extract(OLD.record, '$.state') IN ('FAILED', 'CANCELLED', 'CLOSED')
      THEN RAISE(ABORT, 'terminal harness session is immutable') END;
    SELECT CASE WHEN NEW.run_id IS NOT OLD.run_id
      OR NEW.creation_attempt IS NOT OLD.creation_attempt
      OR json_remove(NEW.record, '$.state', '$.revision', '$.assessment', '$.last_event_at')
         IS NOT json_remove(OLD.record, '$.state', '$.revision', '$.assessment', '$.last_event_at')
      OR json_extract(NEW.record, '$.revision') IS NOT json_extract(OLD.record, '$.revision') + 1
      THEN RAISE(ABORT, 'harness session identity or revision differs') END;
    SELECT CASE WHEN NOT EXISTS (
      SELECT 1 FROM lifecycle_events WHERE run_id = OLD.run_id
      AND revision = json_extract(NEW.record, '$.revision')
      AND json_extract(record, '$.before') = OLD.record
      AND json_extract(record, '$.after') = NEW.record
    ) THEN RAISE(ABORT, 'harness header requires its corresponding event') END;
END;
