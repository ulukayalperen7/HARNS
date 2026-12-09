"""Commit and recheck evidence derived from a verified saved study."""

from collections.abc import Callable
from dataclasses import dataclass
from hashlib import sha256
from typing import Any, Protocol
from uuid import UUID

from harns.application import (
    catchup_evidence,
    disclosure_evidence,
    technical_evidence,
    weekday_evidence,
)
from harns.application import evidence_verification as fx_evidence
from harns.application.catchup_analysis import POLICY as CATCHUP_STUDY_POLICY
from harns.application.cross_instrument_study import (
    LEAD_LAG_EVIDENCE_POLICY_ID,
    LEAD_LAG_EVIDENCE_POLICY_VERSION,
    LEAD_LAG_POLICY,
    PAIR_CORR_EVIDENCE_POLICY_ID,
    PAIR_CORR_EVIDENCE_POLICY_VERSION,
    PAIR_CORR_POLICY,
    build_lead_lag_evidence,
    build_pair_correlation_evidence,
    verify_lead_lag_claims,
    verify_pair_correlation_claims,
)
from harns.application.disclosure_analysis import POLICY as DISCLOSURE_STUDY_POLICY
from harns.application.fx_stock_analysis import POLICY as FX_STUDY_POLICY
from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.application.technical_analysis import POLICY as TECHNICAL_STUDY_POLICY
from harns.application.verification import artifact_ref, retain_verified
from harns.application.weekday_analysis import POLICY as WEEKDAY_STUDY_POLICY
from harns.domain.reference import identifier

MAX_EVIDENCE_BYTES = 65536


@dataclass(frozen=True)
class EvidencePolicy:
    policy_id: str
    policy_version: str
    build: Callable[[dict[str, Any]], dict[str, Any]]
    verify: Callable[[dict[str, Any], object], dict[str, Any]]


EVIDENCE_POLICIES = {
    FX_STUDY_POLICY.name: EvidencePolicy(
        fx_evidence.POLICY_ID,
        fx_evidence.POLICY_VERSION,
        fx_evidence.build_fx_evidence,
        fx_evidence.verify_fx_claims,
    ),
    WEEKDAY_STUDY_POLICY.name: EvidencePolicy(
        weekday_evidence.POLICY_ID,
        weekday_evidence.POLICY_VERSION,
        weekday_evidence.build_weekday_evidence,
        weekday_evidence.verify_weekday_claims,
    ),
    TECHNICAL_STUDY_POLICY.name: EvidencePolicy(
        technical_evidence.POLICY_ID,
        technical_evidence.POLICY_VERSION,
        technical_evidence.build_technical_evidence,
        technical_evidence.verify_technical_claims,
    ),
    DISCLOSURE_STUDY_POLICY.name: EvidencePolicy(
        disclosure_evidence.POLICY_ID,
        disclosure_evidence.POLICY_VERSION,
        disclosure_evidence.build_disclosure_evidence,
        disclosure_evidence.verify_disclosure_claims,
    ),
    CATCHUP_STUDY_POLICY.name: EvidencePolicy(
        catchup_evidence.POLICY_ID,
        catchup_evidence.POLICY_VERSION,
        catchup_evidence.build_catchup_evidence,
        catchup_evidence.verify_catchup_claims,
    ),
    LEAD_LAG_POLICY.name: EvidencePolicy(
        LEAD_LAG_EVIDENCE_POLICY_ID,
        LEAD_LAG_EVIDENCE_POLICY_VERSION,
        build_lead_lag_evidence,
        verify_lead_lag_claims,
    ),
    PAIR_CORR_POLICY.name: EvidencePolicy(
        PAIR_CORR_EVIDENCE_POLICY_ID,
        PAIR_CORR_EVIDENCE_POLICY_VERSION,
        build_pair_correlation_evidence,
        verify_pair_correlation_claims,
    ),
}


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

    def _view(self, run_id: UUID) -> tuple[EvidencePolicy, dict[str, Any]]:
        view = self.inspect(run_id)
        if view["run"]["run_id"] != str(run_id):
            raise ValueError("verified evidence run identity mismatch")
        policy = EVIDENCE_POLICIES.get(view["run"]["policy"]["name"])
        if policy is None:
            raise ValueError("no registered evidence policy for this study")
        return policy, view

    @staticmethod
    def _binding_ref(binding: dict[str, Any], run_id: UUID, policy: EvidencePolicy) -> ArtifactRef:
        if (binding["run_id"], binding["policy_id"], binding["policy_version"]) != (
            str(run_id),
            policy.policy_id,
            policy.policy_version,
        ):
            raise ValueError("saved study evidence identity differs")
        return artifact_ref(binding["evidence"])

    def commit(self, run_id: UUID) -> dict[str, Any]:
        identifier(run_id)
        policy, view = self._view(run_id)
        bundle = policy.build(view)
        payload = canonical_json(bundle)
        if len(payload) > MAX_EVIDENCE_BYTES:
            raise ValueError("study evidence size limit")
        ref = retain_verified(payload, self.artifacts)
        binding = self.repository.register(run_id, policy.policy_id, policy.policy_version, ref)
        if self._binding_ref(binding, run_id, policy) != ref:
            raise ValueError("saved study evidence reference differs")
        return {"binding": binding, "bundle": bundle}

    def _saved(self, run_id: UUID) -> tuple[EvidencePolicy, dict[str, Any] | None]:
        identifier(run_id)
        policy, view = self._view(run_id)
        binding = self.repository.get(run_id, policy.policy_id, policy.policy_version)
        if binding is None:
            return policy, None
        ref = self._binding_ref(binding, run_id, policy)
        if ref.size > MAX_EVIDENCE_BYTES:
            raise ValueError("study evidence size limit")
        bundle = policy.build(view)
        payload = canonical_json(bundle)
        if (ref.digest, ref.size) != (
            sha256(payload).hexdigest(),
            len(payload),
        ) or self.artifacts.read(ref) != payload:
            raise ValueError("saved evidence differs from the verified study")
        return policy, {"binding": binding, "bundle": bundle}

    def get(self, run_id: UUID) -> dict[str, Any] | None:
        return self._saved(run_id)[1]

    def verify(self, run_id: UUID, proposal: object) -> dict[str, Any]:
        policy, saved = self._saved(run_id)
        if saved is None:
            raise ClaimVerificationError("Commit study evidence before verifying claims.")
        try:
            verdict = policy.verify(saved["bundle"], proposal)
        except ValueError as error:
            raise ClaimVerificationError(str(error)) from error
        return {"binding": saved["binding"], "verification": verdict}
