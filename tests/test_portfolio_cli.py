"""Portfolio CLI uses pinned local sources and sanitizes failures."""

import json
from pathlib import Path

import pytest

from harns.interfaces.cli import main
from tests.test_stability_research import performance


@pytest.mark.parametrize("include_holdings", [False, True])
@pytest.mark.parametrize("descriptive,expected", [(True, 0), (False, 1)])
def test_cli_publishes_exact_source_portfolio(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    descriptive: bool,
    expected: int,
    include_holdings: bool,
) -> None:
    import harns.interfaces.research as composition

    _, repo, source = performance(tmp_path, "A", descriptive)
    monkeypatch.setattr(composition, "SQLiteResearchStore", lambda _: repo)
    args = ["strategy-portfolio", "--source-run", str(source.run_id), "--artifacts", str(tmp_path)]
    if descriptive:
        args.append("--descriptive")
    if include_holdings:
        args.append("--include-holdings")
    assert main(args) == expected
    output = capsys.readouterr().out
    report = json.loads(output)["report"]
    assert report["workflow"] == "fixed_capital_portfolio"
    assert ("holdings_policy" in report) is include_holdings
    assert "never-disclose" not in output


def test_cli_rejects_duplicate_sources_without_connection_details(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    import harns.interfaces.research as composition

    _, repo, source = performance(tmp_path, "A")
    monkeypatch.setattr(composition, "SQLiteResearchStore", lambda _: repo)
    before = set(repo.runs)
    assert (
        main(
            [
                "strategy-portfolio",
                "--source-run",
                str(source.run_id),
                "--source-run",
                str(source.run_id),
                "--artifacts",
                str(tmp_path),
                "--descriptive",
            ]
        )
        == 2
    )
    output = capsys.readouterr().out
    assert json.loads(output)["error"] == "storage_operation_failed"
    assert "never-disclose" not in output and set(repo.runs) == before
