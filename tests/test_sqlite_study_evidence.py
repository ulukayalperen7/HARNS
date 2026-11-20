"""Study evidence follows its lifecycle run and preserves its first selection."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest

from harns.application.snapshots import ArtifactRef
from harns.storage.errors import PublicationConflict
from harns.storage.sqlite_connection import connect
from harns.storage.sqlite_study_evidence import SQLiteStudyEvidence
from tests.test_sqlite_lifecycle import setup

POLICY = "fx-stock-comovement"
VERSION = "1"


def test_first_selection_is_replayed_after_reopening(tmp_path: Path) -> None:
    service, run = setup(tmp_path)
    store = SQLiteStudyEvidence(tmp_path / "harns.sqlite")
    ref = service.artifacts.put(b"evidence")
    assert store.get(run.run_id, POLICY, VERSION) is None
    started = datetime.now(UTC)
    selected = store.register(run.run_id, POLICY, VERSION, ref)
    recorded = datetime.fromisoformat(selected["selected_at"])
    assert started <= recorded <= datetime.now(UTC)
    assert recorded.tzinfo == UTC
    assert selected == {
        "run_id": str(run.run_id),
        "policy_id": POLICY,
        "policy_version": VERSION,
        "evidence": {"key": ref.digest, "digest": ref.digest, "size": 8},
        "selected_at": recorded.isoformat(),
    }
    reopened = SQLiteStudyEvidence(store.path)
    assert reopened.get(run.run_id, POLICY, VERSION) == selected
    assert reopened.register(run.run_id, POLICY, VERSION, ref) == selected


def test_selection_conflicts_are_scoped_to_run_and_policy_revision(tmp_path: Path) -> None:
    service, run = setup(tmp_path)
    store = SQLiteStudyEvidence(tmp_path / "harns.sqlite")
    ref = service.artifacts.put(b"evidence")
    changed = service.artifacts.put(b"other evidence")
    selected = store.register(run.run_id, POLICY, VERSION, ref)
    for invalid in (changed, replace(ref, size=ref.size + 1)):
        with pytest.raises(PublicationConflict):
            store.register(run.run_id, POLICY, VERSION, invalid)
    assert store.get(run.run_id, POLICY, VERSION) == selected
    for run_id, policy_id, version in (
        (run.run_id, POLICY, "2"),
        (run.run_id, "other-policy", VERSION),
        (
            service.create(uuid4(), run.configuration, run.policy, at=run.created_at).run_id,
            POLICY,
            VERSION,
        ),
    ):
        assert store.get(run_id, policy_id, version) is None
        assert (
            store.register(run_id, policy_id, version, changed)["evidence"]["digest"]
            == changed.digest
        )


def test_competing_registration_keeps_one_selection(tmp_path: Path) -> None:
    service, run = setup(tmp_path)
    store = SQLiteStudyEvidence(tmp_path / "harns.sqlite")
    candidates = (service.artifacts.put(b"first"), service.artifacts.put(b"second"))

    def register(ref: ArtifactRef) -> str | None:
        try:
            selected = store.register(run.run_id, POLICY, VERSION, ref)
        except PublicationConflict:
            return None
        return str(selected["selected_at"])

    with ThreadPoolExecutor(max_workers=4) as pool:
        times = tuple(pool.map(register, candidates * 4))
    selected = store.get(run.run_id, POLICY, VERSION)
    assert selected is not None
    assert times.count(None) == 4
    assert times.count(selected["selected_at"]) == 4


def test_binding_requires_a_lifecycle_run(tmp_path: Path) -> None:
    service, _ = setup(tmp_path)
    store = SQLiteStudyEvidence(tmp_path / "harns.sqlite")
    unknown = uuid4()
    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
        store.register(unknown, POLICY, VERSION, service.artifacts.put(b"unbound"))
    assert store.get(unknown, POLICY, VERSION) is None


@pytest.mark.parametrize(
    "mutation",
    [
        "UPDATE study_evidence_bindings SET selected_at = selected_at",
        "DELETE FROM study_evidence_bindings",
        "INSERT OR REPLACE INTO study_evidence_bindings "
        "SELECT run_id, policy_id, policy_version, digest, artifact_size + 1, selected_at "
        "FROM study_evidence_bindings",
    ],
)
def test_sql_cannot_replace_or_remove_a_binding(tmp_path: Path, mutation: str) -> None:
    service, run = setup(tmp_path)
    store = SQLiteStudyEvidence(tmp_path / "harns.sqlite")
    selected = store.register(run.run_id, POLICY, VERSION, service.artifacts.put(b"evidence"))
    with pytest.raises(sqlite3.IntegrityError), connect(store.path, write=True) as connection:
        connection.execute(mutation)
    assert store.get(run.run_id, POLICY, VERSION) == selected


def test_missing_workspace_read_leaves_database_absent(tmp_path: Path) -> None:
    path = tmp_path / "absent.sqlite"
    with pytest.raises(sqlite3.OperationalError):
        SQLiteStudyEvidence(path).get(uuid4(), POLICY, VERSION)
    assert not path.exists()
