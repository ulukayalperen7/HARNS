CREATE TABLE study_evidence_bindings (
    run_id TEXT NOT NULL REFERENCES harness_sessions(run_id),
    policy_id TEXT NOT NULL CHECK(length(policy_id) > 0),
    policy_version TEXT NOT NULL CHECK(length(policy_version) > 0),
    digest TEXT NOT NULL CHECK(length(digest) = 64 AND digest NOT GLOB '*[^0-9a-f]*'),
    artifact_size INTEGER NOT NULL CHECK(artifact_size > 0),
    selected_at TEXT NOT NULL CHECK(
        selected_at GLOB '????-??-??T??:??:??*+00:00' AND julianday(selected_at) IS NOT NULL
    ),
    PRIMARY KEY(run_id, policy_id, policy_version)
) STRICT;
CREATE TRIGGER immutable_study_evidence_update BEFORE UPDATE ON study_evidence_bindings
BEGIN SELECT RAISE(ABORT, 'study evidence binding is immutable'); END;
CREATE TRIGGER immutable_study_evidence_delete BEFORE DELETE ON study_evidence_bindings
BEGIN SELECT RAISE(ABORT, 'study evidence binding is immutable'); END;
CREATE TRIGGER immutable_study_evidence_replace BEFORE INSERT ON study_evidence_bindings
WHEN EXISTS (
    SELECT 1 FROM study_evidence_bindings
    WHERE run_id = NEW.run_id AND policy_id = NEW.policy_id AND policy_version = NEW.policy_version
)
BEGIN SELECT RAISE(ABORT, 'study evidence binding is immutable'); END;
