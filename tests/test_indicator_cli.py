"""Stored indicator command routing and bounded observation summaries."""

import json
from argparse import Namespace
from datetime import date
from pathlib import Path
from uuid import uuid4

import pytest

from harns.interfaces.cli import main
from harns.interfaces.indicators import run_indicators
from tests.test_weekday_research import inputs


def test_indicator_cli_requires_configured_database(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("HARNS_DATABASE_URL", raising=False)
    assert (
        main(
            [
                "indicators",
                "--snapshot",
                str(uuid4()),
                "--start",
                "2024-01-01",
                "--as-of",
                "2026-09-10",
                "--artifacts",
                str(tmp_path),
            ]
        )
        == 2
    )
    assert json.loads(capsys.readouterr().out) == {"error": "missing HARNS_DATABASE_URL"}


@pytest.mark.parametrize("descriptive", [False, True])
def test_indicator_cli_emits_only_latest_requested_points(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], descriptive: bool
) -> None:
    store, repo, snapshot, _ = inputs(tmp_path)
    arguments = Namespace(
        attempt_id=uuid4(),
        snapshot=snapshot.snapshot_id,
        start=date(2026, 1, 20),
        as_of=date(2026, 1, 23),
        descriptive=descriptive,
    )
    assert run_indicators(arguments, store, repo) == (0 if descriptive else 1)
    result = json.loads(capsys.readouterr().out)
    assert result["run"]["snapshot_ids"] == [str(snapshot.snapshot_id)]
    if descriptive:
        assert result["summary"]["point_count"] == 4
        assert result["summary"]["latest_indicators"]["session_date"] == "2026-01-23"
        assert result["summary"]["latest_trend"]["session_date"] == "2026-01-23"
        assert "indicator_points" not in result["summary"]
        assert "trend_points" not in result["summary"]
    else:
        assert result["summary"] is None
