"""CPI CLI summaries omit histories and sanitize malformed local input."""

import json
from pathlib import Path

import pytest

from harns.interfaces.cli import main
from harns.storage.artifacts import LocalArtifacts
from tests.test_inflation_context import index


@pytest.mark.parametrize("descriptive", [False, True])
def test_cpi_context_cli_has_bounded_active_output(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], descriptive: bool
) -> None:
    store = LocalArtifacts(tmp_path / "objects")
    path = tmp_path / "index.json"
    path.write_bytes(index(store))
    args = [
        "inflation-context",
        "--index",
        str(path),
        "--start-month",
        "2024-01-01",
        "--as-of",
        "2024-03-04T07:00:00+00:00",
        "--max-age-days",
        "30",
        "--artifacts",
        str(store.root),
    ]
    if descriptive:
        args.append("--descriptive")
    assert main(args) == (0 if descriptive else 1)
    output = json.loads(capsys.readouterr().out)
    assert (output["active"] is not None) == descriptive
    assert "observations" not in output and "excluded" not in output
    assert output["publication"]["selected_count"] == int(descriptive)


def test_cpi_context_cli_sanitizes_invalid_index(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "index.json"
    path.write_text('{"secret-private":"oops","secret-private":"again"}')
    assert (
        main(
            [
                "inflation-context",
                "--index",
                str(path),
                "--start-month",
                "2024-01-01",
                "--as-of",
                "2024-03-04T07:00:00+00:00",
                "--max-age-days",
                "30",
                "--artifacts",
                str(tmp_path / "objects"),
            ]
        )
        == 2
    )
    assert json.loads(capsys.readouterr().out) == {
        "error": "inflation_context_failed",
        "category": "ValueError",
    }


@pytest.mark.parametrize("timestamp", ["9999-12-31T23:59:59-23:59", "0001-01-01T00:00:00+23:59"])
def test_availability_timezone_overflow_is_sanitized(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], timestamp: str
) -> None:
    store = LocalArtifacts(tmp_path / "objects")
    path = tmp_path / "index.json"
    path.write_bytes(index(store, timestamp))
    assert (
        main(
            [
                "inflation-context",
                "--index",
                str(path),
                "--start-month",
                "2024-01-01",
                "--as-of",
                "2024-03-04T07:00:00+00:00",
                "--max-age-days",
                "30",
                "--descriptive",
                "--artifacts",
                str(store.root),
            ]
        )
        == 2
    )
    assert json.loads(capsys.readouterr().out) == {
        "error": "inflation_context_failed",
        "category": "ValueError",
    }
