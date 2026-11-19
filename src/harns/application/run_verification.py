"""Read-only repository guard for exact retained strategy reproduction."""

from uuid import UUID

from harns.application.research import CompletedRun, ResearchRepository
from harns.application.snapshots import SnapshotManifest


class ReproducedResearch:
    def __init__(self, repository: ResearchRepository, source: CompletedRun) -> None:
        self.repository = repository
        self.source = source
        self.verified = False

    def publish(self, manifest: SnapshotManifest) -> SnapshotManifest:
        raise ValueError("baseline verification cannot publish snapshots")

    def get_snapshot(self, snapshot_id: UUID) -> SnapshotManifest:
        return self.repository.get_snapshot(snapshot_id)

    def get_run(self, run_id: UUID) -> CompletedRun:
        return self.repository.get_run(run_id)

    def save_run(self, record: CompletedRun) -> CompletedRun:
        if (
            self.verified
            or record.fingerprint != self.source.fingerprint
            or record.snapshot_ids != self.source.snapshot_ids
            or record.report != self.source.report
        ):
            raise ValueError("baseline reproduction does not match retained source run")
        self.verified = True
        return self.source
