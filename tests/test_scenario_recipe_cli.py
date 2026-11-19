"""Scenario commands expose registered requests, not arbitrary lifecycle mutations."""

import json
from pathlib import Path

import pytest

from harns.interfaces.cli import main
from tests.test_scenario_recipes import RecipeMemory
from tests.test_scenario_sources import source as make_source


@pytest.mark.parametrize("descriptive,code", [(True, 0), (False, 1)])
def test_cli_runs_and_inspects_the_same_pinned_review(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    descriptive: bool,
    code: int,
) -> None:
    import harns.interfaces.research as storage
    import harns.interfaces.scenario_recipes as composition

    _, repo, source, cutoff = make_source(tmp_path, "weekday", descriptive)
    lifecycle = RecipeMemory()
    monkeypatch.setenv("HARNS_DATABASE_URL", "never-print-credentials")
    monkeypatch.setattr(storage, "PostgresResearchStore", lambda _: repo)
    monkeypatch.setattr(composition, "PostgresLifecycleStore", lambda _: lifecycle)
    args = [
        "review-scenario",
        "--scenario",
        "weekday",
        "--source-run",
        str(source.run_id),
        "--as-of",
        cutoff.isoformat(),
        "--artifacts",
        str(tmp_path),
    ]
    if descriptive:
        args.append("--descriptive")
    assert main(args) == code
    output = capsys.readouterr().out
    result = json.loads(output)
    assert "never-print-credentials" not in output
    assert result["run"]["state"] == "HUMAN_REVIEW_PENDING"
    before = (dict(lifecycle.runs), dict(lifecycle.events))
    assert (
        main(
            ["inspect-scenario", "--run-id", result["run"]["run_id"], "--artifacts", str(tmp_path)]
        )
        == 0
    )
    assert json.loads(capsys.readouterr().out) == result
    assert (lifecycle.runs, lifecycle.events) == before


def test_cli_wrong_mode_is_sanitized_before_any_session(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import harns.interfaces.research as storage
    import harns.interfaces.scenario_recipes as composition

    _, repo, source, cutoff = make_source(tmp_path, "weekday", False)
    lifecycle = RecipeMemory()
    monkeypatch.setenv("HARNS_DATABASE_URL", "never-print-credentials")
    monkeypatch.setattr(storage, "PostgresResearchStore", lambda _: repo)
    monkeypatch.setattr(composition, "PostgresLifecycleStore", lambda _: lifecycle)
    assert (
        main(
            [
                "review-scenario",
                "--scenario",
                "weekday",
                "--source-run",
                str(source.run_id),
                "--as-of",
                cutoff.isoformat(),
                "--artifacts",
                str(tmp_path),
                "--descriptive",
            ]
        )
        == 2
    )
    output = capsys.readouterr().out
    assert json.loads(output)["error"] == "storage_operation_failed"
    assert "never-print-credentials" not in output and lifecycle.runs == {}
