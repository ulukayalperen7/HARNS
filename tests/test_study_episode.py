"""Closed episodes preserve identities without exposing later local knowledge."""

from dataclasses import asdict
from datetime import UTC, datetime, timedelta, timezone
from json import loads
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest

from harns.application import windows_study_runtime
from harns.application.fx_stock_analysis import inspect_fx_stock_analysis, start_fx_stock_analysis
from harns.application.fx_stock_requests import FxStockRequest
from harns.application.local_runtime import interpretation_model_profile
from harns.application.study_episode import list_study_episodes, replay_study_episode
from harns.application.study_evidence import StudyEvidence
from harns.application.study_interpretation import StudyInterpretation
from harns.application.study_review import ReviewRequest, StudyReview
from harns.application.weekday_analysis import POLICY as WEEKDAY_POLICY
from harns.interfaces import desktop_api
from harns.interfaces.cli import main
from harns.interfaces.desktop_api import DesktopAPI
from harns.storage.sqlite_lifecycle import SQLiteLifecycleStore
from harns.storage.sqlite_research import SQLiteResearchStore
from harns.storage.sqlite_study_evidence import SQLiteStudyEvidence
from harns.storage.sqlite_study_interpretations import SQLiteStudyInterpretations
from harns.storage.sqlite_study_reviews import SQLiteStudyReviews
from tests.test_desktop_api import weekday_payload
from tests.test_evidence_verification import retained_fx
from tests.test_study_interpretation import _response, _valid_reply
from tests.test_weekday_interpretation import _response as _weekday_response
from tests.test_weekday_interpretation import _valid_reply as _weekday_reply


def _closed(tmp_path: Path, database: Path | None = None) -> tuple[Any, ...]:
    view, _, artifacts, memory, _, calendar = retained_fx(tmp_path)
    path = database or tmp_path / "harns.sqlite"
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
    lifecycle = SQLiteLifecycleStore(path)
    reviews = SQLiteStudyReviews(path)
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


def _closed_weekday(
    workspace: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[UUID, datetime, dict[str, Any]]:
    def generate(raw: bytes, **_: object) -> bytes:
        return _weekday_response(_weekday_reply(raw))

    monkeypatch.setattr(desktop_api, "run_interpretation_model", generate)
    monkeypatch.setattr(
        windows_study_runtime.WindowsStudyWorker, "generate", lambda _worker, raw: generate(raw)
    )
    api = DesktopAPI(workspace, authenticate_review=lambda _reason: "reviewer (macOS UID 501)")
    started = api.start_weekday(weekday_payload(workspace))
    assert started["ok"], started
    scope = {"run_id": started["data"]["view"]["run"]["run_id"]}
    assert api.commit_study_evidence(scope)["ok"]
    attempt = scope | {"attempt_id": str(uuid4())}
    assert api.start_study_interpretation(attempt)["data"]["state"] == "verified"
    review = attempt | {
        "review_id": str(uuid4()),
        "previous_review_id": None,
        "disposition": "ACCEPT",
        "note": "Holdout sample is small.",
    }
    recorded = api.record_study_review(review)
    assert recorded["ok"], recorded
    assert api.close_study_run(scope | {"review_id": review["review_id"]})["ok"]
    run_id = UUID(scope["run_id"])
    closed_at = SQLiteLifecycleStore(workspace / "harns.sqlite").get(run_id).last_event_at
    assert closed_at is not None
    return run_id, closed_at, recorded["data"]


def _episode_cli(
    capsys: pytest.CaptureFixture[str], workspace: Path, command: str, *options: str
) -> tuple[int, dict[str, Any]]:
    code = main(
        [
            "--database",
            str(workspace / "harns.sqlite"),
            command,
            "--artifacts",
            str(workspace / "artifacts"),
            *options,
        ]
    )
    result = loads(capsys.readouterr().out)
    assert isinstance(result, dict)
    return code, result


def test_cli_lists_and_replays_closed_weekday_episode_after_closure_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    run_id, closed_at, recorded = _closed_weekday(tmp_path, monkeypatch)
    replay = ("replay-study-episode", "--run-id", str(run_id), "--as-of")
    code, episode = _episode_cli(capsys, tmp_path, *replay, closed_at.isoformat())
    assert (code, episode["state"]) == (0, "verified")
    assert episode["study"]["run"]["policy"]["name"] == WEEKDAY_POLICY.name
    assert episode["evidence"]["binding"]["policy_id"] == "weekday_descriptive_measurement"
    assert episode["closing_review"] == recorded
    assert episode["interpretation"]["result"]["digest"] == recorded["interpretation_result_digest"]
    assert episode["point_in_time_eligible"] is False

    code, listed = _episode_cli(
        capsys, tmp_path, "list-study-episodes", "--as-of", closed_at.isoformat()
    )
    assert code == 0
    assert listed["episodes"] == [
        {
            "run_id": str(run_id),
            "closed_at": closed_at.isoformat(),
            "closure_receipt": episode["closure"]["receipt"],
            "assessment": episode["study"]["run"]["assessment"],
            "disposition": "ACCEPT",
        }
    ]
    assert (listed["unavailable_count"], listed["next_offset"]) == (0, None)

    early = (closed_at - timedelta(microseconds=1)).isoformat()
    code, hidden = _episode_cli(capsys, tmp_path, *replay, early)
    assert (code, hidden["state"], hidden["reason"]) == (
        1,
        "unsafe_to_answer",
        "episode_not_visible",
    )
    assert not {"study", "evidence", "interpretation", "closing_review", "closure"} & hidden.keys()
    _, before = _episode_cli(capsys, tmp_path, "list-study-episodes", "--as-of", early)
    assert (before["episodes"], before["unavailable_count"]) == ([], 0)


def test_cli_episode_list_merges_policies_with_exact_pagination(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    database = tmp_path / "harns.sqlite"
    _, oldest_id, _, _, _, oldest = _closed(tmp_path / "artifacts", database)
    weekday_id, weekday_at, _ = _closed_weekday(tmp_path, monkeypatch)
    _, newest_id, _, _, _, newest = _closed(tmp_path / "artifacts", database)
    assert oldest.last_event_at < weekday_at < newest.last_event_at

    def page(cutoff: datetime, limit: int, offset: int) -> dict[str, Any]:
        code, result = _episode_cli(
            capsys,
            tmp_path,
            "list-study-episodes",
            "--as-of",
            cutoff.isoformat(),
            "--limit",
            str(limit),
            "--offset",
            str(offset),
        )
        assert (code, result["unavailable_count"]) == (0, 0)
        return result

    def ids(result: dict[str, Any]) -> list[str]:
        return [row["run_id"] for row in result["episodes"]]

    expected = [str(newest_id), str(weekday_id), str(oldest_id)]
    assert ids(page(newest.last_event_at, 20, 0)) == expected
    for offset, run_id in enumerate(expected):
        single = page(newest.last_event_at, 1, offset)
        assert ids(single) == [run_id]
        assert single["next_offset"] == (offset + 1 if offset < 2 else None)
    pair = page(newest.last_event_at, 2, 1)
    assert (ids(pair), pair["next_offset"]) == (expected[1:], None)
    assert ids(page(weekday_at, 20, 0)) == expected[1:]
    assert ids(page(weekday_at - timedelta(microseconds=1), 20, 0)) == expected[2:]


def test_research_memory_preserves_recorded_facts_case_and_method(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _, run_id, lifecycle, _, review, closed = _closed(
        tmp_path / "artifacts", tmp_path / "harns.sqlite"
    )
    args = ("replay-study-episode", "--run-id", str(run_id), "--as-of")
    at = closed.last_event_at
    _, original = _episode_cli(capsys, tmp_path, *args, at.isoformat())
    recalled = {}
    for kind in ("temporal", "episodic", "procedural"):
        code, view = _episode_cli(capsys, tmp_path, *args, at.isoformat(), "--memory", kind)
        assert code == 0 and view["state"] == "verified" and view["memory"] == kind
        assert view["closure"] == original["closure"]
        assert view["point_in_time_eligible"] is False
        assert view["measurement_as_of"] == original["evidence"]["bundle"]["as_of"]
        assert [row["snapshot_id"] for row in view["sources"]] == original["study"]["source_run"][
            "snapshot_ids"
        ]
        assert [row["symbol"] for row in view["sources"]] == ["SYNTH.IS"]
        recalled[kind] = view
        code, early = _episode_cli(
            capsys, tmp_path, *args, (at - timedelta(microseconds=1)).isoformat(), "--memory", kind
        )
        assert code == 1 and early["reason"] == "episode_not_visible" and "sources" not in early

    assert recalled["temporal"]["observations"] == original["evidence"]["bundle"]["evidence"]
    assert recalled["temporal"]["caveats"] == original["evidence"]["bundle"]["caveats"]
    assert recalled["episodic"]["closing_review"] == review
    assert recalled["episodic"]["financial_run"] == original["study"]["source_run"]
    procedure = recalled["procedural"]
    assert procedure["workflow"] == original["study"]["run"]["policy"]
    assert procedure["interpretation_request"] == original["interpretation"]["request"]
    pinned = loads(
        (tmp_path / "artifacts" / procedure["interpretation_request"]["key"]).read_bytes()
    )
    assert procedure["interpretation_instructions"] == pinned["messages"][0]["content"]
    assert procedure["inference_settings"] == pinned["settings"]
    assert [row["stage"] for row in procedure["transitions"]] == [
        event.command.target for event in lifecycle.history(run_id)[1]
    ]

    ref = original["evidence"]["binding"]["evidence"]
    (tmp_path / "artifacts" / ref["key"]).unlink()
    code, invalid = _episode_cli(capsys, tmp_path, *args, at.isoformat(), "--memory", "procedural")
    assert code == 1 and invalid["reason"] == "retained_episode_unavailable_or_invalid"
    assert "transitions" not in invalid


def test_memory_search_combines_inclusive_local_time_symbol_and_policy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    database = tmp_path / "harns.sqlite"
    _, first, _, _, _, older = _closed(tmp_path / "artifacts", database)
    _, middle, _ = _closed_weekday(tmp_path, monkeypatch)
    _, last, _, _, _, newest = _closed(tmp_path / "artifacts", database)
    local = timezone(timedelta(hours=3))
    at = newest.last_event_at.astimezone(local)

    def search(*options: str) -> dict[str, Any]:
        code, view = _episode_cli(
            capsys, tmp_path, "list-study-episodes", "--as-of", at.isoformat(), *options
        )
        assert code == 0
        return view

    options = ("--symbol", "synth", "--policy", "fx_stock_analysis", "--limit", "1")
    page = search(*options, "--closed-since", older.last_event_at.astimezone(local).isoformat())
    assert [r["run_id"] for r in page["episodes"]] == [str(last)]
    assert [
        r["run_id"] for r in search(*options, "--offset", str(page["next_offset"]))["episodes"]
    ] == [str(first)]
    assert [
        r["run_id"]
        for r in search(
            "--symbol",
            "SYNTH.IS",
            "--policy",
            "fx_stock_analysis",
            "--closed-since",
            middle.isoformat(),
        )["episodes"]
    ] == [str(last)]
    assert search("--closed-since", at.isoformat())["episodes"][0]["run_id"] == str(last)
    assert search("--symbol", "OTHER")["episodes"] == []
    for extra in (
        ("--policy", "unsupported"),
        ("--symbol", "."),
        ("--closed-since", "2020-01-01"),
        ("--closed-since", (at + timedelta(microseconds=1)).isoformat()),
    ):
        code, invalid = _episode_cli(
            capsys, tmp_path, "list-study-episodes", "--as-of", at.isoformat(), *extra
        )
        assert code == 1 and "episodes" not in invalid


def test_sparse_symbol_search_continues_at_first_unscanned_candidate() -> None:
    ids = tuple(uuid4() for _ in range(53))
    cutoff = datetime.now(UTC)

    def candidates(at: datetime, count: int, offset: int) -> tuple[UUID, ...]:
        assert at == cutoff
        return ids[offset : offset + count]

    def replay(identity: UUID, at: datetime) -> dict[str, Any]:
        if identity == ids[51]:
            return {
                "state": "unsafe_to_answer",
                "reason": "retained_episode_unavailable_or_invalid",
            }
        return {
            "state": "verified",
            "sources": [{"symbol": "TARGET.IS" if identity in (ids[50], ids[52]) else "PEER.IS"}],
            "run_id": str(identity),
            "study": {"run": {"assessment": "INCONCLUSIVE"}},
            "closure": {"at": at.isoformat(), "receipt": {}},
            "closing_review": {"disposition": "REJECT"},
        }

    def page(offset: int) -> dict[str, Any]:
        return list_study_episodes(
            cutoff, candidates, replay, limit=1, offset=offset, symbol="target"
        )

    first = page(0)
    assert (first["episodes"], first["next_offset"]) == ([], 50)
    second = page(first["next_offset"])
    assert ([row["run_id"] for row in second["episodes"]], second["next_offset"]) == (
        [str(ids[50])],
        51,
    )
    last = page(second["next_offset"])
    assert (
        [row["run_id"] for row in last["episodes"]],
        last["unavailable_count"],
        last["next_offset"],
    ) == ([str(ids[52])], 1, None)
