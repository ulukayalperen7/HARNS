"""Offline policy/CPI imports and bounded effective-state summaries."""

import json
from pathlib import Path

import pytest

from harns.interfaces.cli import main
from tests.test_inflation import cpi
from tests.test_policy import cbrt


def test_policy_cli_import_and_context(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source = tmp_path / "source.html"
    source.write_bytes(cbrt())
    store = tmp_path / "artifacts"
    assert (
        main(
            [
                "import-policy",
                "--input",
                str(source),
                "--source",
                "cbrt",
                "--retrieved-at",
                "2026-11-19T00:00:00Z",
                "--artifacts",
                str(store),
            ]
        )
        == 0
    )
    manifest = json.loads(capsys.readouterr().out)["manifest"]
    index = tmp_path / "index.json"
    index.write_text(json.dumps({"schema_version": "1", "manifests": [manifest]}))
    args = [
        "policy-context",
        "--index",
        str(index),
        "--start",
        "2024-01-01",
        "--as-of",
        "2024-01-05T00:00:00Z",
        "--artifacts",
        str(store),
    ]
    assert main(args) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["summary"] == {}
    assert main(args + ["--descriptive", "--assumed-effective-time", "09:00"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["summary"]["cbrt_one_week_repo"]["active"]["lower_percent"] == "12.75"
    assert "changes" not in result["summary"]["cbrt_one_week_repo"]


def test_cpi_cli_invalid_input_is_sanitized(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = tmp_path / "sensitive-source.html"
    source.write_bytes(b"<script>not a CPI table</script>")
    assert (
        main(
            [
                "import-cbrt-cpi",
                "--input",
                str(source),
                "--retrieved-at",
                "2026-11-19T00:00:00Z",
                "--artifacts",
                str(tmp_path / "artifacts"),
            ]
        )
        == 2
    )
    result = capsys.readouterr().out
    assert "sensitive-source" not in result and "script" not in result
    assert json.loads(result) == {"error": "cpi_import_failed", "category": "ValueError"}


def test_cpi_cli_retains_claims_and_metadata_mismatch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = tmp_path / "cpi.html"
    source.write_bytes(cpi())
    assert (
        main(
            [
                "import-cbrt-cpi",
                "--input",
                str(source),
                "--retrieved-at",
                "2026-11-19T00:00:00Z",
                "--artifacts",
                str(tmp_path / "artifacts"),
            ]
        )
        == 0
    )
    manifest = json.loads(capsys.readouterr().out)["manifest"]
    assert manifest["base_label_mismatch"] is True
    assert manifest["point_in_time_eligible"] is False
    assert manifest["row_count"] == 1
