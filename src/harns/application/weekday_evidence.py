"""Versioned evidence for reproduced weekday studies without hypothesis approval."""

from copy import deepcopy
from hashlib import sha256
from typing import Any
from uuid import UUID

from harns.application.lifecycle import HarnessRun
from harns.application.research import ResearchRepository
from harns.application.scenario_recipes import ScenarioLifecycleRepository
from harns.application.snapshots import ArtifactStore, canonical_json
from harns.application.study_evidence import MAX_EVIDENCE_BYTES, StudyEvidenceRepository
from harns.application.verification import artifact_ref, require_fields, retain_verified
from harns.application.weekday_analysis import POLICY, inspect_weekday_analysis
from harns.application.weekday_requests import WeekdayRequest
from harns.domain.calendar import MarketCalendar
from harns.domain.reference import identifier

POLICY_ID = "weekday_descriptive_measurement"
POLICY_VERSION = "1"
HYPOTHESIS_ID = "negative_monday_to_wednesday_then_positive_thursday_and_friday"


def _digest(value: object) -> str:
    return sha256(canonical_json(value)).hexdigest()


def build_weekday_evidence(view: dict[str, Any]) -> dict[str, Any]:
    """Select both periods and every outcome category from a verified inspector view."""
    run = HarnessRun.from_dict(view.get("run"))
    request = WeekdayRequest.from_dict(view.get("request"))
    report = view.get("result")
    if (
        run.policy != POLICY
        or run.state != "HUMAN_REVIEW_PENDING"
        or run.assessment != "INCONCLUSIVE"
        or not request.descriptive
        or view.get("point_in_time_eligible") is not False
        or view.get("verification_scope") != "reproduced_weekday_and_lifecycle_not_source_approval"
        or not isinstance(report, dict)
        or report.get("workflow") != "weekday_pattern_event_study"
        or report.get("workflow_version") != "2"
        or report.get("calculation_version") != "2"
        or report.get("mode") != "descriptive_latest_vintage"
        or report.get("assessment") != "INCONCLUSIVE"
        or report.get("blocked_reasons") != []
        or report.get("parameters") != request.to_dict()["parameters"]
    ):
        raise ValueError("weekday evidence requires a completed verified descriptive study")
    source = require_fields(
        view.get("source_run"), {"run_id", "attempt_id", "snapshot_ids", "report"}
    )
    ref = artifact_ref(source["report"])
    payload = canonical_json(report)
    if (
        ref.digest != sha256(payload).hexdigest()
        or ref.size != len(payload)
        or source["snapshot_ids"] != [str(request.snapshot_id)]
        or report.get("snapshot_ids") != source["snapshot_ids"]
    ):
        raise ValueError("weekday evidence report binding differs")
    measurements = report.get("measurements")
    if not isinstance(measurements, dict):
        raise ValueError("weekday measurements required")
    summaries = measurements.get("summaries")
    if not isinstance(summaries, list) or [row.get("period") for row in summaries] != [
        "in_sample",
        "out_of_sample",
    ]:
        raise ValueError("weekday evidence requires both period summaries")
    identity = {
        "policy_id": POLICY_ID,
        "policy_version": POLICY_VERSION,
        "run_id": str(run.run_id),
        "hypothesis_id": HYPOTHESIS_ID,
    }
    sources = {
        "financial_run_id": source["run_id"],
        "report": source["report"],
        "snapshot_ids": source["snapshot_ids"],
    }
    evidence = []
    for index, summary in enumerate(summaries):
        for field, value in summary.items():
            if field == "period":
                continue
            role = "context"
            if value and field in {"full_pattern_matches", "positive"}:
                role = "supporting"
            elif value and field in {"full_pattern_failures", "nonpositive"}:
                role = "contradicting"
            row = {
                "claim_id": f"{summary['period']}:{field}",
                "value": value,
                "unit": "weeks" if type(value) is int else "fraction",
                "period": summary["period"],
                "sample_count": summary["completed"],
                "role": role,
                "source_refs": deepcopy(sources),
                "artifact_locator": f"/measurements/summaries/{index}/{field}",
            }
            evidence.append({"evidence_id": _digest({**identity, **row}), **row})
    bundle = {
        **identity,
        "as_of": request.config.as_of.isoformat(),
        "measurement_assumptions": request.to_dict(),
        "point_in_time_eligible": False,
        "assessment": "INCONCLUSIVE",
        "selected_by": "registered_harns_policy",
        "selection_reasons": [
            "Retain every summary field in both discovery and holdout periods.",
            "Positive endpoints differ from two successive positive daily closes.",
            "Zero observations and absent measurements remain context, not support.",
        ],
        "evidence": evidence,
        "required_context": {
            "calendar": report["calendar"],
            "warnings": report["warnings"],
            "measurement_warnings": measurements["warnings"],
            "exclusions": measurements["exclusions"],
            "parameters": report["parameters"],
            "selection": report["selection"],
            "outcome": report["outcome"],
            "cost_policy": report["cost_policy"],
            "source_quality": report["source_quality"],
        },
    }
    bundle["bundle_id"] = _digest(bundle)
    bundle["proposal"] = deepcopy(bundle)
    return bundle


def verify_weekday_claims(bundle: dict[str, Any], proposal: object) -> dict[str, Any]:
    """Require exact values, roles, opposing observations, provenance and limitations."""
    core = {key: value for key, value in bundle.items() if key not in {"bundle_id", "proposal"}}
    if (
        core.get("policy_id") != POLICY_ID
        or core.get("policy_version") != POLICY_VERSION
        or core.get("hypothesis_id") != HYPOTHESIS_ID
        or bundle.get("bundle_id") != _digest(core)
    ):
        raise ValueError("weekday evidence policy or digest differs")
    expected = {**core, "bundle_id": bundle["bundle_id"]}
    if canonical_json(proposal) != canonical_json(expected):
        raise ValueError("weekday claims require exact measurements, opposing evidence and context")
    return {"bundle_id": bundle["bundle_id"], "run_id": bundle["run_id"], "verified": True}


class WeekdayStudyEvidence:
    """Reload and reproduce saved research before every evidence operation."""

    def __init__(
        self,
        artifacts: ArtifactStore,
        repository: StudyEvidenceRepository,
        research: ResearchRepository,
        lifecycle: ScenarioLifecycleRepository,
        *,
        calendar: MarketCalendar,
    ) -> None:
        self.artifacts, self.repository = artifacts, repository
        self.research, self.lifecycle, self.calendar = research, lifecycle, calendar

    def _bundle(self, run_id: UUID) -> dict[str, Any]:
        identifier(run_id)
        return build_weekday_evidence(
            inspect_weekday_analysis(
                run_id, self.artifacts, self.research, self.lifecycle, calendar=self.calendar
            )
        )

    def commit(self, run_id: UUID) -> dict[str, Any]:
        bundle = self._bundle(run_id)
        payload = canonical_json(bundle)
        if len(payload) > MAX_EVIDENCE_BYTES:
            raise ValueError("weekday evidence size limit")
        ref = retain_verified(payload, self.artifacts)
        binding = self.repository.register(run_id, POLICY_ID, POLICY_VERSION, ref)
        self._check_binding(binding, run_id, payload)
        return {"binding": binding, "bundle": bundle}

    def _check_binding(self, binding: dict[str, Any], run_id: UUID, payload: bytes) -> None:
        if (binding["run_id"], binding["policy_id"], binding["policy_version"]) != (
            str(run_id),
            POLICY_ID,
            POLICY_VERSION,
        ):
            raise ValueError("weekday evidence binding identity differs")
        ref = artifact_ref(binding["evidence"])
        if (
            ref.size > MAX_EVIDENCE_BYTES
            or ref.size != len(payload)
            or ref.digest != sha256(payload).hexdigest()
            or self.artifacts.read(ref) != payload
        ):
            raise ValueError("weekday evidence differs from reproduced study")

    def get(self, run_id: UUID) -> dict[str, Any] | None:
        identifier(run_id)
        binding = self.repository.get(run_id, POLICY_ID, POLICY_VERSION)
        if binding is None:
            return None
        bundle = self._bundle(run_id)
        self._check_binding(binding, run_id, canonical_json(bundle))
        return {"binding": binding, "bundle": bundle}

    def verify(self, run_id: UUID, proposal: object) -> dict[str, Any]:
        saved = self.get(run_id)
        if saved is None:
            raise ValueError("commit weekday evidence before verifying claims")
        return {
            "binding": saved["binding"],
            "verification": verify_weekday_claims(saved["bundle"], proposal),
        }
