"""Market diagnostics use the same bounded local storage composition as other studies."""

import json
from pathlib import Path

import pytest

from harns.interfaces.cli import main
from tests.test_market_regime_research import inputs


@pytest.mark.parametrize("descriptive,exit_code", [(True, 0), (False, 1)])
def test_cli_reports_descriptive_or_strict_blocked_result(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    descriptive: bool,
    exit_code: int,
) -> None:
    import harns.interfaces.research as composition

    _, repo, source, index = inputs(tmp_path, descriptive=descriptive)
    monkeypatch.setenv("HARNS_DATABASE_URL", "private-not-printed")
    monkeypatch.setattr(composition, "PostgresResearchStore", lambda _: repo)
    args = [
        "strategy-market-regimes",
        "--source-run",
        str(source.run_id),
        "--index-snapshot",
        str(index.snapshot_id),
        "--lookback",
        "2",
        "--trend-band",
        ".05",
        "--high-volatility",
        ".3",
        "--sessions-per-year",
        "252",
        "--artifacts",
        str(tmp_path),
    ]
    if descriptive:
        args.append("--descriptive")
    assert main(args) == exit_code
    output = capsys.readouterr().out
    report = json.loads(output)["report"]
    assert report["workflow"] == "reproduced_strategy_market_regimes"
    assert report["point_in_time_eligible"] is False and "private-not-printed" not in output


def test_cli_invalid_config_does_not_publish_or_disclose_connection(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    import harns.interfaces.research as composition

    _, repo, source, index = inputs(tmp_path)
    before = set(repo.runs)
    monkeypatch.setenv("HARNS_DATABASE_URL", "private-not-printed")
    monkeypatch.setattr(composition, "PostgresResearchStore", lambda _: repo)
    args = [
        "strategy-market-regimes",
        "--source-run",
        str(source.run_id),
        "--index-snapshot",
        str(index.snapshot_id),
        "--lookback",
        "1",
        "--trend-band",
        ".05",
        "--high-volatility",
        ".3",
        "--sessions-per-year",
        "252",
        "--artifacts",
        str(tmp_path),
        "--descriptive",
    ]
    assert main(args) == 2
    output = capsys.readouterr().out
    assert json.loads(output)["error"] == "storage_operation_failed"
    assert "private-not-printed" not in output and set(repo.runs) == before
