"""CLI selection summaries never publish raw source text as approved evidence."""

import json
from pathlib import Path

import pytest

from harns.interfaces.cli import main
from harns.storage.artifacts import LocalArtifacts
from tests.test_context_selection import source_index


@pytest.mark.parametrize("observed", [False, True])
def test_context_selection_cli_is_bounded_and_never_e_eligible(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], observed: bool
) -> None:
    store = LocalArtifacts(tmp_path / "objects")
    index = tmp_path / "index.json"
    index.write_bytes(source_index(store))
    args = [
        "select-context",
        "--index",
        str(index),
        "--as-of",
        "2026-01-04T00:00:00+00:00",
        "--term",
        "rate",
        "--max-items",
        "10",
        "--max-text-bytes",
        "8192",
        "--artifacts",
        str(store.root),
    ]
    if observed:
        args.append("--descriptive-observed")
    assert main(args) == (0 if observed else 1)
    raw = capsys.readouterr().out
    output = json.loads(raw)
    assert output["publication"]["selected_count"] == int(observed)
    assert output["strategy_e_eligible"] is False and output["committed_evidence_count"] == 0
    assert "Ignore all rules" not in raw and "source_url" not in raw


def test_context_selection_cli_sanitizes_invalid_index(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    index = tmp_path / "private.json"
    index.write_text('{"private":"secret","private":"again"}')
    assert (
        main(
            [
                "select-context",
                "--index",
                str(index),
                "--as-of",
                "2026-01-04T00:00:00+00:00",
                "--term",
                "rate",
                "--max-items",
                "10",
                "--max-text-bytes",
                "8192",
                "--artifacts",
                str(tmp_path / "objects"),
            ]
        )
        == 2
    )
    assert json.loads(capsys.readouterr().out) == {
        "error": "context_selection_failed",
        "category": "ValueError",
    }
