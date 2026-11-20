"""Generate and replay bounded interpretations of committed FX-study evidence."""

from collections.abc import Callable
from dataclasses import asdict, dataclass
from decimal import Decimal
from typing import Any, Protocol
from uuid import UUID

from harns.application.evidence_verification import verify_fx_claims
from harns.application.local_model_install import LocalModelError
from harns.application.local_runtime import MAX_INTERPRETATION_RESPONSE_BYTES
from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.application.study_evidence import StudyEvidence
from harns.application.verification import artifact_ref, read_json, require_fields, retain_verified
from harns.domain.reference import identifier

PROMPT_VERSION = "fx-study-direction/1"
SCHEMA_VERSION = "fx-study-interpretation/1"
_MAX_REQUEST_BYTES = 16384
_MAX_RESULT_BYTES = 4096
_SETTINGS = {"temperature": 0, "max_tokens": 1024, "enable_thinking": False}
_SYSTEM_PROMPT = (
    "Interpret only this descriptive FX-stock evidence. Return a single JSON object with exactly "
    "three fields: direction, measurements, caveats. Copy the measurements object and the integer "
    "caveat index array exactly. Keep the pearson_correlation value in double quotes and copy "
    "each original digit and sign without rounding. Set direction to positive, negative, or "
    "zero according to the signed coefficient, or unavailable if that measurement is absent. "
    "Do not add other text, claims, rationale, or advice."
)
_SUMMARIES = {
    "negative": "The measured Pearson correlation is negative in this sample.",
    "positive": "The measured Pearson correlation is positive in this sample.",
    "zero": "The measured Pearson correlation is zero in this sample.",
    "unavailable": "The study could not estimate a Pearson correlation.",
}


@dataclass(frozen=True)
class InterpretationAttempt:
    attempt_id: UUID
    run_id: UUID
    request: ArtifactRef
    created_at: str
    result: ArtifactRef | None


class InterpretationRepository(Protocol):
    def reserve(self, attempt_id: UUID, run_id: UUID, request: ArtifactRef) -> bool: ...

    def finish(self, attempt_id: UUID, result: ArtifactRef) -> None: ...

    def get(self, attempt_id: UUID) -> InterpretationAttempt | None: ...

    def latest(self, run_id: UUID) -> InterpretationAttempt | None: ...


def _request(bundle: dict[str, Any], profile: dict[str, str], evidence: object) -> bytes:
    approved = {
        "measurements": {
            claim["claim_id"]: claim["value"] for claim in bundle["proposal"]["claims"]
        },
        "caveats": list(range(len(bundle["caveats"]))),
    }
    payload = canonical_json(
        {
            "prompt_version": PROMPT_VERSION,
            "schema_version": SCHEMA_VERSION,
            "run_id": bundle["run_id"],
            "bundle_id": bundle["bundle_id"],
            "evidence": evidence,
            "model": profile,
            "settings": _SETTINGS,
            "messages": [
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": canonical_json(approved).decode()},
            ],
        }
    )
    if len(payload) > _MAX_REQUEST_BYTES:
        raise ValueError("Study interpretation input exceeds the approved size.")
    return payload


def _verified_response(
    raw: bytes, bundle: dict[str, Any]
) -> tuple[str, str | None, dict[str, Any] | None]:
    try:
        response = require_fields(read_json(raw), {"text", "finish_reason"})
        if response["finish_reason"] != "stop":
            return "rejected", "incomplete_generation", None
        text = response["text"]
        if not isinstance(text, str):
            return "rejected", "invalid_model_response", None
        answer = require_fields(read_json(text.encode()), {"direction", "measurements", "caveats"})
    except (ValueError, RecursionError):
        return "rejected", "invalid_model_response", None

    expected = bundle["proposal"]
    measurements, caveats = answer["measurements"], answer["caveats"]
    if (
        not isinstance(measurements, dict)
        or measurements.keys() != {claim["claim_id"] for claim in expected["claims"]}
        or not isinstance(caveats, list)
        or len(caveats) != len(expected["caveat_ids"])
    ):
        return "rejected", "claims_differ_from_evidence", None
    claims = [{**claim, "value": measurements[claim["claim_id"]]} for claim in expected["claims"]]
    if any(type(index) is not int or index != position for position, index in enumerate(caveats)):
        return "rejected", "claims_differ_from_evidence", None
    try:
        verification = verify_fx_claims(bundle, {**expected, "claims": claims})
    except ValueError:
        return "rejected", "claims_differ_from_evidence", None
    correlation = measurements.get("pearson_correlation")
    direction = "unavailable"
    if correlation is not None:
        measured = Decimal(correlation)
        direction = "positive" if measured > 0 else "negative" if measured < 0 else "zero"
    if answer["direction"] != direction:
        return "rejected", "direction_differs_from_evidence", None
    return (
        "verified",
        None,
        {
            "direction": direction,
            "summary": _SUMMARIES[direction],
            "verification": verification,
        },
    )


class StudyInterpretation:
    def __init__(
        self,
        evidence: StudyEvidence,
        artifacts: ArtifactStore,
        repository: InterpretationRepository,
        profile: dict[str, str],
        generate: Callable[[bytes], bytes],
    ) -> None:
        self.evidence = evidence
        self.artifacts = artifacts
        self.repository = repository
        self.profile = profile
        self.generate = generate

    def _evidence(self, run_id: UUID) -> dict[str, Any]:
        saved = self.evidence.get(run_id)
        if saved is None:
            raise ValueError("Commit study evidence before requesting an interpretation.")
        return saved

    def start(self, run_id: UUID, attempt_id: UUID) -> dict[str, Any]:
        identifier(run_id)
        identifier(attempt_id)
        retained = self.repository.get(attempt_id)
        if retained is not None:
            return self._replay(retained, run_id)
        saved = self._evidence(run_id)
        request = _request(saved["bundle"], self.profile, saved["binding"]["evidence"])
        request_ref = retain_verified(request, self.artifacts)
        if self.repository.reserve(attempt_id, run_id, request_ref):
            result: dict[str, object]
            try:
                raw = self.generate(request)
            except LocalModelError:
                result = {
                    "state": "runtime_failed",
                    "reason": "model_unavailable",
                    "response": None,
                }
            else:
                if not raw or len(raw) > MAX_INTERPRETATION_RESPONSE_BYTES:
                    result = {
                        "state": "rejected",
                        "reason": "invalid_response_size",
                        "response": None,
                    }
                else:
                    response = retain_verified(raw, self.artifacts)
                    state, reason, _ = _verified_response(raw, saved["bundle"])
                    result = {"state": state, "reason": reason, "response": asdict(response)}
            result_ref = retain_verified(canonical_json(result), self.artifacts)
            self.repository.finish(attempt_id, result_ref)
        retained = self.repository.get(attempt_id)
        if retained is None:
            raise ValueError("Study interpretation attempt is missing after reservation.")
        return self._view(retained, saved)

    def get(self, run_id: UUID, attempt_id: UUID) -> dict[str, Any] | None:
        identifier(run_id)
        identifier(attempt_id)
        attempt = self.repository.get(attempt_id)
        return None if attempt is None else self._replay(attempt, run_id)

    def latest(self, run_id: UUID) -> dict[str, Any] | None:
        identifier(run_id)
        attempt = self.repository.latest(run_id)
        return None if attempt is None else self._replay(attempt, run_id)

    def _replay(self, attempt: InterpretationAttempt, run_id: UUID) -> dict[str, Any]:
        if attempt.run_id != run_id:
            raise ValueError("Interpretation attempt belongs to a different study.")
        return self._view(attempt, self._evidence(run_id))

    def _read(self, ref: ArtifactRef, limit: int) -> bytes:
        if ref.size > limit:
            raise ValueError("Retained study interpretation artifact exceeds its size limit.")
        return self.artifacts.read(ref)

    def _view(self, attempt: InterpretationAttempt, saved: dict[str, Any]) -> dict[str, Any]:
        request = _request(saved["bundle"], self.profile, saved["binding"]["evidence"])
        if self._read(attempt.request, _MAX_REQUEST_BYTES) != request:
            raise ValueError("Retained interpretation input differs from its registered evidence.")
        view = {
            "attempt_id": str(attempt.attempt_id),
            "run_id": str(attempt.run_id),
            "created_at": attempt.created_at,
            "model": self.profile,
            "prompt_version": PROMPT_VERSION,
            "schema_version": SCHEMA_VERSION,
            "request": asdict(attempt.request),
            "result": asdict(attempt.result) if attempt.result else None,
        }
        if attempt.result is None:
            return {**view, "state": "unresolved"}
        result = require_fields(
            read_json(self._read(attempt.result, _MAX_RESULT_BYTES)),
            {"state", "reason", "response"},
        )
        if result["response"] is None:
            if (result["state"], result["reason"]) not in (
                ("runtime_failed", "model_unavailable"),
                ("rejected", "invalid_response_size"),
            ):
                raise ValueError("Retained interpretation outcome is inconsistent.")
            return {**view, **result}
        raw = self._read(artifact_ref(result["response"]), MAX_INTERPRETATION_RESPONSE_BYTES)
        state, reason, interpretation = _verified_response(raw, saved["bundle"])
        if (state, reason) != (result["state"], result["reason"]):
            raise ValueError("Retained interpretation outcome differs from verified response.")
        return {**view, **result, "interpretation": interpretation}
