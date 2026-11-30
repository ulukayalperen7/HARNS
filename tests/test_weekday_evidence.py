"""Saved weekday evidence keeps opposing measurements and rechecks retained inputs."""

from copy import deepcopy
from json import dumps, loads
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest

from harns.application.research import CompletedRun
from harns.application.snapshots import canonical_json
from harns.application.study_evidence import StudyEvidence
from harns.application.weekday_analysis import inspect_weekday_analysis
from harns.application.weekday_evidence import build_weekday_evidence
from harns.data.bist_calendar import bist_calendar
from harns.interfaces.chat_study_result import weekday_chat_result
from harns.interfaces.cli import main
from harns.interfaces.desktop_api import DesktopAPI
from harns.storage.artifacts import LocalArtifacts
from harns.storage.sqlite_lifecycle import SQLiteLifecycleStore
from harns.storage.sqlite_research import SQLiteResearchStore
from harns.storage.sqlite_study_evidence import SQLiteStudyEvidence
from tests.test_desktop_api import weekday_payload


def setup(tmp_path: Path, descriptive: bool = True) -> tuple[StudyEvidence, UUID, dict[str, Any]]:
    payload = weekday_payload(tmp_path)
    payload["request"]["descriptive"] = descriptive
    api = DesktopAPI(tmp_path)
    view = api.start_weekday(payload)["data"]["view"]
    database = tmp_path / "harns.sqlite"
    artifacts, research = LocalArtifacts(tmp_path / "artifacts"), SQLiteResearchStore(database)
    lifecycle, calendar = SQLiteLifecycleStore(database), bist_calendar()
    service = StudyEvidence(
        artifacts,
        SQLiteStudyEvidence(database),
        lambda run_id: inspect_weekday_analysis(
            run_id, artifacts, research, lifecycle, calendar=calendar
        ),
    )
    return service, UUID(view["run"]["run_id"]), view


def test_commit_reopen_exact_claims_and_immutable_source(tmp_path: Path) -> None:
    service, run_id, view = setup(tmp_path)
    ref = view["source_run"]["report"]
    source = (tmp_path / "artifacts" / ref["digest"]).read_bytes()
    saved = service.commit(run_id)
    assert service.commit(run_id) == saved == service.get(run_id)
    assert service.verify(run_id, saved["bundle"]["proposal"])["verification"]["verified"]
    evidence = saved["bundle"]["evidence"]
    assert {row["period"] for row in evidence} == {"in_sample", "out_of_sample"}
    assert {row["claim_id"].split(":")[1] for row in evidence} >= {
        "positive",
        "nonpositive",
        "full_pattern_matches",
        "full_pattern_failures",
        "mean_cost_sensitivity_return",
        "unconditional_mean_return",
        "incomplete",
    }
    assert saved["bundle"]["assessment"] == "INCONCLUSIVE"
    assert (tmp_path / "artifacts" / ref["digest"]).read_bytes() == source
    (tmp_path / "artifacts" / ref["digest"]).write_bytes(b"corrupt")
    with pytest.raises(ValueError):
        service.get(run_id)


@pytest.mark.parametrize(
    "mutation", ["number", "role", "opposing", "warning", "period", "source", "cutoff", "approval"]
)
def test_proposals_cannot_change_measurements_or_omit_context(
    tmp_path: Path, mutation: str
) -> None:
    service, run_id, _ = setup(tmp_path)
    proposal = deepcopy(service.commit(run_id)["bundle"]["proposal"])
    if mutation == "number":
        proposal["evidence"][0]["value"] = 999
    elif mutation == "role":
        proposal["evidence"][0]["role"] = "supporting"
    elif mutation == "opposing":
        proposal["evidence"] = [
            row for row in proposal["evidence"] if not row["claim_id"].endswith(":nonpositive")
        ]
    elif mutation == "warning":
        proposal["required_context"]["warnings"] = []
    elif mutation == "period":
        proposal["evidence"][0]["period"] = "out_of_sample"
    elif mutation == "source":
        proposal["evidence"][0]["source_refs"]["report"]["digest"] = "0" * 64
    elif mutation == "cutoff":
        proposal["as_of"] = "2099-01-01"
    else:
        proposal["point_in_time_eligible"] = True
    with pytest.raises(ValueError, match="exact measurements"):
        service.verify(run_id, proposal)


def test_blocked_and_uncommitted_runs_cannot_verify(tmp_path: Path) -> None:
    service, run_id, _ = setup(tmp_path, False)
    assert service.get(run_id) is None
    with pytest.raises(ValueError, match="completed verified"):
        service.commit(run_id)
    with pytest.raises(ValueError, match="Commit study evidence"):
        service.verify(run_id, {})
    with pytest.raises(KeyError):
        service.verify(uuid4(), {})


def test_cli_selection_and_reopening(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _, run_id, _ = setup(tmp_path)
    proposal_path = tmp_path / "proposal.json"
    base = ["--database", str(tmp_path / "harns.sqlite")]
    for command in ("select-weekday-evidence", "inspect-weekday-evidence"):
        assert (
            main(
                base
                + [command, "--run-id", str(run_id), "--artifacts", str(tmp_path / "artifacts")]
            )
            == 0
        )
        result = loads(capsys.readouterr().out)
        assert result["bundle"]["policy_id"] == "weekday_descriptive_measurement"
        proposal_path.write_text(dumps(result["bundle"]["proposal"]))
    verify_command = base + [
        "verify-weekday-claims",
        "--run-id",
        str(run_id),
        "--artifacts",
        str(tmp_path / "artifacts"),
        "--proposal",
        str(proposal_path),
    ]
    assert main(verify_command) == 0
    assert loads(capsys.readouterr().out)["verification"]["verified"]
    proposal_path.write_text("{}")
    assert main(verify_command) == 1
    assert loads(capsys.readouterr().out)["error"] == "weekday_claim_verification_failed"


def test_calendar_provenance_is_retained_once_for_bounded_bundles(tmp_path: Path) -> None:
    _, _, view = setup(tmp_path)
    bundle = build_weekday_evidence(view)
    assert bundle["required_context"]["calendar"] == view["result"]["calendar"]
    assert all("calendar" not in row["source_refs"] for row in bundle["evidence"])
    assert len(canonical_json(bundle)) < 65536


def test_weekday_chat_card_uses_the_receipted_evidence(tmp_path: Path) -> None:
    service, run_id, _ = setup(tmp_path)
    data = service.commit(run_id)
    bundle = data["bundle"]
    verdict = service.verify(run_id, bundle["proposal"])["verification"]
    trace = {
        "tool": "start_weekday",
        "reason": "human_review_pending",
        "question": "Hafta içi örüntüsü?",
        "study_run_id": str(run_id),
        "evidence": data["binding"]["evidence"],
        "answer": {
            "holdout_pattern": "unavailable",
            "summary": "Unavailable",
            "verification": verdict,
        },
    }
    research = SQLiteResearchStore(tmp_path / "harns.sqlite")
    receipt = research.save_run(
        CompletedRun(uuid4(), uuid4(), (), service.artifacts.put(canonical_json(trace)))
    )
    turn = {
        "runtime": "remote_study",
        "status": "completed",
        "prompt": trace["question"],
        "routing_receipt_id": str(receipt.run_id),
        "cited_run_ids": [str(run_id)],
    }
    card = weekday_chat_result(turn, research, service.artifacts)
    assert card is not None and card["language"] == "tr"
    assert card["receipt_id"] == str(receipt.run_id)
    for period, key in zip(card["periods"], ("in_sample", "out_of_sample"), strict=True):
        retained = {r["claim_id"]: r["value"] for r in bundle["evidence"]}
        assert period["rows"][0]["value"] == (
            f"{retained[key + ':full_pattern_matches']} / {retained[key + ':completed']}"
        )
        assert period["rows"][-1]["value"] == str(retained[key + ":unconditional_completed"])
    assert weekday_chat_result(turn | {"cited_run_ids": []}, research, service.artifacts) is None
