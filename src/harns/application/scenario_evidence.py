"""Complete descriptive evidence records from reproduced saved scenarios."""

from hashlib import sha256
from typing import Any
from uuid import UUID

from harns.application.catchup_analysis import inspect_catchup_analysis
from harns.application.disclosure_analysis import inspect_disclosure_reaction_analysis
from harns.application.lifecycle import HarnessRun
from harns.application.research import ResearchRepository
from harns.application.retained_measurements import measurement_summaries
from harns.application.scenario_recipes import ScenarioLifecycleRepository
from harns.application.snapshots import ArtifactStore, canonical_json
from harns.application.study_evidence import MAX_EVIDENCE_BYTES, StudyEvidenceRepository
from harns.application.technical_analysis import inspect_technical_analysis
from harns.application.verification import artifact_ref, retain_verified
from harns.domain.calendar import MarketCalendar
from harns.domain.reference import identifier

POLICIES = {
    "technical-events": (
        "technical_analysis",
        "reproduced_technical_and_lifecycle_not_source_approval",
        "technical_event_catalog_study",
        {"2"},
    ),
    "catch-up": (
        "catchup_analysis",
        "reproduced_catchup_and_lifecycle",
        "sector_catchup_price_event_study",
        {"5", "6"},
    ),
    "disclosure-reaction": (
        "disclosure_reaction_analysis",
        "reproduced_disclosure_reaction_and_lifecycle",
        "disclosure_price_reaction_event_study",
        {"1", "2", "3", "4"},
    ),
}


def verify_scenario_claims(bundle: dict[str, Any], proposal: object) -> dict[str, Any]:
    registered = {kind.replace("-", "_") + "_complete_descriptive_record" for kind in POLICIES}
    policy_id = str(bundle.get("policy_id"))
    if (
        not any(policy_id == item or policy_id.startswith(item + ":") for item in registered)
        or bundle.get("policy_version") != "1"
    ):
        raise ValueError("scenario evidence policy differs")
    core = {key: value for key, value in bundle.items() if key != "bundle_id"}
    if bundle.get("bundle_id") != sha256(canonical_json(core)).hexdigest():
        raise ValueError("scenario evidence digest differs")
    if canonical_json(proposal) != canonical_json(bundle):
        raise ValueError("complete exact record including opposing evidence required")
    return {
        "verified": True,
        "bundle_id": bundle["bundle_id"],
        "claim_scope": "exact_descriptive_record_only",
    }


class ScenarioStudyEvidence:
    """Reload and reproduce saved research before every evidence operation."""

    def __init__(
        self,
        artifacts: ArtifactStore,
        repository: StudyEvidenceRepository,
        research: ResearchRepository,
        lifecycle: ScenarioLifecycleRepository,
        *,
        calendar: MarketCalendar,
        kind: str,
        family: str | None = None,
        cohort: str | None = None,
        horizon: int | None = None,
    ) -> None:
        if kind not in POLICIES:
            raise ValueError("unregistered scenario evidence policy")
        self.filters: dict[str, object] = {
            "family": family,
            "cohort": cohort,
            "horizon": horizon,
            "period": None,
        }
        if kind == "technical-events":
            if not family or not cohort or type(horizon) is not int or not 1 <= horizon <= 252:
                raise ValueError("technical evidence requires family, cohort and horizon scope")
        elif any(value is not None for value in self.filters.values()):
            raise ValueError("measurement filters require technical evidence")
        self.kind = kind
        self.policy_id = kind.replace("-", "_") + "_complete_descriptive_record"
        if kind == "technical-events":
            self.policy_id += ":" + sha256(canonical_json(self.filters)).hexdigest()
        elif kind == "disclosure-reaction":
            self.policy_id += ":price-reactions"
        self.artifacts, self.repository = artifacts, repository
        self.research, self.lifecycle, self.calendar = research, lifecycle, calendar

    def _bundle(self, run_id: UUID) -> dict[str, Any]:
        identifier(run_id)
        inspector = {
            "technical-events": inspect_technical_analysis,
            "catch-up": inspect_catchup_analysis,
            "disclosure-reaction": inspect_disclosure_reaction_analysis,
        }[self.kind]
        view = inspector(
            run_id, self.artifacts, self.research, self.lifecycle, calendar=self.calendar
        )
        run = HarnessRun.from_dict(view.get("run"))
        policy, scope, workflow, versions = POLICIES[self.kind]
        request, report, source = view.get("request"), view.get("result"), view.get("source_run")
        if (
            run.run_id != run_id
            or run.policy.name != policy
            or run.policy.version != "1"
            or run.state != "HUMAN_REVIEW_PENDING"
            or run.assessment != "INCONCLUSIVE"
            or view.get("verification_scope") != scope
            or view.get("point_in_time_eligible") is not False
            or not isinstance(request, dict)
            or request.get("descriptive") is not True
            or not isinstance(report, dict)
            or not isinstance(source, dict)
        ):
            raise ValueError("completed reproduced descriptive scenario required")
        if (
            report.get("workflow") != workflow
            or report.get("workflow_version") not in versions
            or report.get("assessment") != "INCONCLUSIVE"
            or report.get("analytical_state") != "INVESTIGATE"
            or report.get("blocked_reasons") != []
            or not isinstance(report.get("measurements"), dict)
            or not report.get("calendar_coverage")
            or not report.get("calendar")
            or any(key not in report for key in ("warnings", "source_quality"))
            or report.get("snapshot_ids") != source.get("snapshot_ids")
        ):
            raise ValueError("scenario measurements, coverage and quality gates required")
        payload = canonical_json(report)
        ref = artifact_ref(source.get("report"))
        if ref.size != len(payload) or ref.digest != sha256(payload).hexdigest():
            raise ValueError("scenario evidence report binding differs")
        selection = None
        if self.kind == "technical-events":
            selection = measurement_summaries(view, ref.digest, self.filters, 0, 20)
            if selection["matched_count"] == 0 or selection["next_offset"] is not None:
                raise ValueError("complete technical scope exceeds bounded evidence selection")
            measures = report["measurements"]
            report = {
                **report,
                "measurements": {
                    **{
                        key: value
                        for key, value in measures.items()
                        if key not in {"events", "summaries"}
                    },
                    "summaries": selection["rows"],
                },
            }
            selection = {
                **{key: value for key, value in selection.items() if key != "rows"},
                "filters": self.filters,
                "omissions": {
                    "raw_events": len(measures["events"]),
                    "out_of_scope_summaries": (
                        selection["full_catalog_count"] - selection["matched_count"]
                    ),
                    "reason": (
                        "Scope retains every summary field and all periods for one "
                        "family/cohort/horizon. Event vectors remain in the source report."
                    ),
                },
            }
        elif self.kind == "disclosure-reaction":
            selection = {
                "scope": "disclosure_price_reactions",
                "omissions": {
                    "issuer_evidence_attachments": len(report.get("issuer_evidence", [])),
                    "reason": (
                        "Issuer financial measurements and comparisons remain in the "
                        "pinned source report. This scope verifies price reactions."
                    ),
                },
            }
            report = {key: value for key, value in report.items() if key != "issuer_evidence"}
        bundle = {
            "policy_id": self.policy_id,
            "policy_version": "1",
            "run_id": str(run_id),
            "selection_policy": "complete_scope_without_directional_selection",
            "selection": selection,
            "claim_scope": "exact_descriptive_record_only",
            "point_in_time_eligible": False,
            "assessment": "INCONCLUSIVE",
            "limitations": [
                "Reproduction does not approve historical source eligibility.",
                "The full report retains opposing outcomes, exclusions and unavailable measures.",
                "No hypothesis approval, causal claim or AI publication is authorized.",
            ],
            "request": request,
            "source_run": source,
            "report": report,
        }
        bundle["bundle_id"] = sha256(canonical_json(bundle)).hexdigest()
        return bundle

    def commit(self, run_id: UUID) -> dict[str, Any]:
        bundle = self._bundle(run_id)
        payload = canonical_json(bundle)
        if len(payload) > MAX_EVIDENCE_BYTES:
            raise ValueError("scenario evidence size limit")
        ref = retain_verified(payload, self.artifacts)
        binding = self.repository.register(run_id, self.policy_id, "1", ref)
        self._check_binding(binding, run_id, payload)
        return {"binding": binding, "bundle": bundle}

    def _check_binding(self, binding: dict[str, Any], run_id: UUID, payload: bytes) -> None:
        if (binding["run_id"], binding["policy_id"], binding["policy_version"]) != (
            str(run_id),
            self.policy_id,
            "1",
        ):
            raise ValueError("scenario evidence binding identity differs")
        ref = artifact_ref(binding["evidence"])
        if (
            ref.size > MAX_EVIDENCE_BYTES
            or ref.size != len(payload)
            or ref.digest != sha256(payload).hexdigest()
            or self.artifacts.read(ref) != payload
        ):
            raise ValueError("scenario evidence differs from reproduced study")

    def get(self, run_id: UUID) -> dict[str, Any] | None:
        identifier(run_id)
        binding = self.repository.get(run_id, self.policy_id, "1")
        if binding is None:
            return None
        if artifact_ref(binding["evidence"]).size > MAX_EVIDENCE_BYTES:
            raise ValueError("scenario evidence size limit")
        bundle = self._bundle(run_id)
        self._check_binding(binding, run_id, canonical_json(bundle))
        return {"binding": binding, "bundle": bundle}

    def verify(self, run_id: UUID, proposal: object) -> dict[str, Any]:
        saved = self.get(run_id)
        if saved is None:
            raise ValueError("commit scenario evidence before verifying claims")
        return {
            "binding": saved["binding"],
            "verification": verify_scenario_claims(saved["bundle"], proposal),
        }
