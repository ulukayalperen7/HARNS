"""Closed episodes preserve identities without exposing later local knowledge."""

from dataclasses import asdict
from datetime import UTC, datetime, timedelta, timezone
from json import loads
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest

from harns.application.fx_stock_analysis import inspect_fx_stock_analysis, start_fx_stock_analysis
from harns.application.fx_stock_requests import FxStockRequest
from harns.application.local_runtime import interpretation_model_profile
from harns.application.study_episode import replay_study_episode
from harns.application.study_evidence import StudyEvidence
from harns.application.study_interpretation import StudyInterpretation
from harns.application.study_review import ReviewRequest, StudyReview
from harns.interfaces.cli import main
from harns.storage.sqlite_lifecycle import SQLiteLifecycleStore
from harns.storage.sqlite_research import SQLiteResearchStore
from harns.storage.sqlite_study_evidence import SQLiteStudyEvidence
from harns.storage.sqlite_study_interpretations import SQLiteStudyInterpretations
from harns.storage.sqlite_study_reviews import SQLiteStudyReviews
from tests.test_evidence_verification import retained_fx
from tests.test_study_interpretation import _response, _valid_reply


def _closed(tmp_path: Path) -> tuple[Any, ...]:
    view, _, artifacts, memory, _, calendar = retained_fx(tmp_path)
    path = tmp_path / "harns.sqlite"
    research = SQLiteResearchStore(path)
    research.migrate()
    for snapshot in memory.records.values():
        research.publish(snapshot)
    lifecycle = SQLiteLifecycleStore(path)
    run = start_fx_stock_analysis(
        uuid4(),
        FxStockRequest.from_dict(view["request"]),
        artifacts,
        research,
        lifecycle,
        calendar=calendar,
    )
    run_id = run.run_id
    evidence = StudyEvidence(
        artifacts,
        SQLiteStudyEvidence(path),
        lambda identity: inspect_fx_stock_analysis(
            identity, artifacts, research, lifecycle, calendar=calendar
        ),
    )
    evidence.commit(run_id)
    service = StudyInterpretation(
        evidence,
        artifacts,
        SQLiteStudyInterpretations(path),
        interpretation_model_profile(),
        lambda request: _response(_valid_reply(request)),
    )
    attempt_id = uuid4()
    service.start(run_id, attempt_id)
    lifecycle = SQLiteLifecycleStore(tmp_path / "harns.sqlite")
    reviews = SQLiteStudyReviews(tmp_path / "harns.sqlite")
    review = StudyReview(service, reviews, lambda _: "local-user", service.artifacts, lifecycle)
    request = ReviewRequest(uuid4(), run_id, attempt_id, None, "REJECT", "Descriptive only.")
    recorded = review.record(request)
    closed = review.close(run_id, request.review_id)
    return service, run_id, lifecycle, reviews, recorded, closed


def _replay(parts: tuple[Any, ...], cutoff: datetime) -> dict[str, Any]:
    service, run_id, lifecycle, reviews, _, _ = parts
    return replay_study_episode(
        run_id,
        cutoff,
        service.artifacts,
        lifecycle,
        service.evidence,
        service.repository,
        reviews,
        service.evidence.inspect,
    )


def test_episode_pins_closing_result_without_inference_or_writes(tmp_path: Path) -> None:
    parts = _closed(tmp_path)
    service, run_id, lifecycle, reviews, recorded, closed = parts
    assert closed.last_event_at is not None

    def durable_files() -> dict[str, bytes]:
        return {
            str(path): path.read_bytes()
            for path in tmp_path.rglob("*")
            if path.is_file() and not path.name.endswith(("-shm", "-wal"))
        }

    before = durable_files()
    result = _replay(parts, closed.last_event_at)
    assert result["state"] == "verified"
    assert result["closing_review"] == recorded
    assert result["study"]["run"]["assessment"] == "INCONCLUSIVE"
    assert result["interpretation"]["result"]["digest"] == recorded["interpretation_result_digest"]
    assert result["study"]["source_run"]
    assert result["study"]["run"]["policy"]
    assert result["point_in_time_eligible"] is False
    assert result["interpretation"]["model"] == service.profile
    assert before == durable_files()
    # A subsequent model and human disposition are not part of this episode.
    later_attempt = uuid4()
    service.start(run_id, later_attempt)
    later = StudyReview(service, reviews, lambda _: "local-user", service.artifacts, lifecycle)
    later.record(
        ReviewRequest(
            uuid4(), run_id, later_attempt, UUID(recorded["review_id"]), "ACCEPT", "Later view."
        )
    )
    assert _replay(parts, closed.last_event_at) == result


def test_cutoff_before_closure_withholds_entire_episode(tmp_path: Path) -> None:
    parts = _closed(tmp_path)
    closed = parts[-1]
    result = _replay(parts, closed.last_event_at - timedelta(microseconds=1))
    assert result["state"] == "unsafe_to_answer"
    assert result["reason"] == "episode_not_visible"
    assert not {"study", "evidence", "interpretation", "closing_review", "closure"} & result.keys()


@pytest.mark.parametrize("target", ["request", "result", "response", "evidence", "closure"])
def test_missing_retained_artifact_is_explicitly_unsafe(tmp_path: Path, target: str) -> None:
    parts = _closed(tmp_path)
    service, _, lifecycle, _, _, closed = parts
    result = _replay(parts, datetime.now(UTC))
    if target == "evidence":
        ref = result["evidence"]["binding"]["evidence"]
    elif target == "closure":
        ref = asdict(lifecycle.history(closed.run_id)[1][-1].command.artifact)
    else:
        ref = result["interpretation"][target]
    (service.artifacts.root / ref["key"]).unlink()
    unsafe = _replay(parts, datetime.now(UTC))
    assert unsafe["state"] == "unsafe_to_answer"
    assert "interpretation" not in unsafe


def test_naive_cutoff_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="aware"):
        _replay(_closed(tmp_path), datetime(2026, 1, 1))


def test_cli_replays_existing_episode_and_requires_existing_workspace(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    parts = _closed(tmp_path)
    service, run_id, _, _, _, closed = parts
    arguments = [
        "--database",
        str(tmp_path / "harns.sqlite"),
        "replay-study-episode",
        "--run-id",
        str(run_id),
        "--as-of",
        closed.last_event_at.isoformat(),
        "--artifacts",
        str(service.artifacts.root),
    ]
    assert main(arguments) == 0
    assert loads(capsys.readouterr().out)["state"] == "verified"
    arguments[1] = str(tmp_path / "absent.sqlite")
    assert main(arguments) == 1
    assert loads(capsys.readouterr().out)["state"] == "unsafe_to_answer"
    assert not (tmp_path / "absent.sqlite").exists()


def test_cli_episode_list_keeps_cutoff_ordering_and_pinned_summaries(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    first_parts = _closed(tmp_path)
    service, first_id, _, _, _, first = first_parts
    _, second_id, _, _, _, second = _closed(tmp_path)
    args = ["--database", str(tmp_path / "harns.sqlite"), "list-study-episodes"]

    def page(cutoff: datetime, *paging: str) -> dict[str, Any]:
        assert (
            main(
                [
                    *args,
                    "--artifacts",
                    str(service.artifacts.root),
                    "--as-of",
                    cutoff.isoformat(),
                    *paging,
                ]
            )
            == 0
        )
        result = loads(capsys.readouterr().out)
        assert isinstance(result, dict)
        return result

    first_cutoff = first.last_event_at.astimezone(timezone(timedelta(hours=3)))
    assert page(first_cutoff - timedelta(microseconds=1))["episodes"] == []
    early_page = page(first_cutoff)
    assert early_page["next_offset"] is None
    [summary] = early_page["episodes"]
    assert summary == {
        "run_id": str(first_id),
        "closed_at": first.last_event_at.isoformat(),
        "assessment": "INCONCLUSIVE",
        "disposition": "REJECT",
        "closure_receipt": _replay(first_parts, first_cutoff)["closure"]["receipt"],
    }
    newest = page(second.last_event_at, "--limit", "1")
    assert [row["run_id"] for row in newest["episodes"]] == [str(second_id)]
    assert newest["next_offset"] == 1
    older = page(second.last_event_at, "--limit", "1", "--offset", "1")
    assert [row["run_id"] for row in older["episodes"]] == [str(first_id)]
    assert older["next_offset"] is None

    (service.artifacts.root / summary["closure_receipt"]["key"]).unlink()
    unavailable = page(first_cutoff)
    assert unavailable["episodes"] == []
    assert unavailable["unavailable_count"] == 1
