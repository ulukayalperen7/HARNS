"""Bounded publication of the declared course selection."""

import json
from pathlib import Path

import pytest

from harns.interfaces.cli import main


def arguments(root: Path) -> list[str]:
    return [
        "course-cohort",
        "--start",
        "2024-01-01",
        "--as-of",
        "2026-09-10",
        "--frozen-at",
        "2026-11-19T12:00:00Z",
        "--symbol",
        "EREGL",
        "--artifacts",
        str(root),
    ]


def test_course_cli_publishes_exact_peers_and_stable_ref(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    args = arguments(tmp_path / "artifacts")
    assert main(args) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["member_count"] == 30 and result["point_in_time_eligible"] is False
    assert result["lookup"] == {
        "symbol": "EREGL",
        "sector_label": "Basic Metals / Steel",
        "peer_codes": ["KRDMD"],
    }
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out) == result
    assert len(list((tmp_path / "artifacts").iterdir())) == 1


def test_course_cli_unknown_symbol_writes_no_configuration(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    args = arguments(tmp_path / "artifacts")
    args[args.index("--symbol") + 1] = "eregl"
    assert main(args) == 2
    assert json.loads(capsys.readouterr().out)["error"] == "course_cohort_failed"
    assert not (tmp_path / "artifacts").exists()
