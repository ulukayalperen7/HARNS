"""Commit and recheck evidence derived from a verified saved study."""

from collections.abc import Callable
from hashlib import sha256
from typing import Any, Protocol
from uuid import UUID

from harns.application.evidence_verification import (
    POLICY_ID,
    POLICY_VERSION,
    build_fx_evidence,
    verify_fx_claims,
)
from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.application.verification import artifact_ref, retain_verified
from harns.domain.reference import identifier

MAX_EVIDENCE_BYTES = 65536


class ClaimVerificationError(ValueError):
    """The proposed structured claims cannot be verified against committed evidence."""


class StudyEvidenceRepository(Protocol):
    def register(
        self, run_id: UUID, policy_id: str, policy_version: str, ref: ArtifactRef
    ) -> dict[str, Any]: ...

    def get(self, run_id: UUID, policy_id: str, policy_version: str) -> dict[str, Any] | None: ...


class StudyEvidence:
    def __init__(
        self,
        artifacts: ArtifactStore,
        repository: StudyEvidenceRepository,
        inspect: Callable[[UUID], dict[str, Any]],
    ) -> None:
        self.artifacts = artifacts
        self.repository = repository
        self.inspect = inspect

    def _bundle(self, run_id: UUID) -> dict[str, Any]:
        view = self.inspect(run_id)
        if view["run"]["run_id"] != str(run_id):
            raise ValueError("verified evidence run identity mismatch")
        return build_fx_evidence(view)

    @staticmethod
    def _binding_ref(binding: dict[str, Any], run_id: UUID) -> ArtifactRef:
        if (binding["run_id"], binding["policy_id"], binding["policy_version"]) != (
            str(run_id),
            POLICY_ID,
            POLICY_VERSION,
        ):
            raise ValueError("saved study evidence identity differs")
        return artifact_ref(binding["evidence"])

    def commit(self, run_id: UUID) -> dict[str, Any]:
        identifier(run_id)
        bundle = self._bundle(run_id)
        payload = canonical_json(bundle)
        if len(payload) > MAX_EVIDENCE_BYTES:
            raise ValueError("study evidence size limit")
        ref = retain_verified(payload, self.artifacts)
        binding = self.repository.register(run_id, POLICY_ID, POLICY_VERSION, ref)
        if self._binding_ref(binding, run_id) != ref:
            raise ValueError("saved study evidence reference differs")
        return {"binding": binding, "bundle": bundle}

    def get(self, run_id: UUID) -> dict[str, Any] | None:
        identifier(run_id)
        binding = self.repository.get(run_id, POLICY_ID, POLICY_VERSION)
        if binding is None:
            return None
        ref = self._binding_ref(binding, run_id)
        if ref.size > MAX_EVIDENCE_BYTES:
            raise ValueError("study evidence size limit")
        bundle = self._bundle(run_id)
        payload = canonical_json(bundle)
        if (ref.digest, ref.size) != (
            sha256(payload).hexdigest(),
            len(payload),
        ) or self.artifacts.read(ref) != payload:
            raise ValueError("saved evidence differs from the verified study")
        return {"binding": binding, "bundle": bundle}

    def verify(self, run_id: UUID, proposal: object) -> dict[str, Any]:
        saved = self.get(run_id)
        if saved is None:
            raise ClaimVerificationError("Commit study evidence before verifying claims.")
        try:
            verdict = verify_fx_claims(saved["bundle"], proposal)
        except ValueError as error:
            raise ClaimVerificationError(str(error)) from error
        return {"binding": saved["binding"], "verification": verdict}
