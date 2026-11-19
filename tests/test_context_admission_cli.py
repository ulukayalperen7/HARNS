"""The admission command exposes diagnostics, not private source text."""

import json
from dataclasses import asdict
from pathlib import Path

import pytest

from harns.application.context_selection import build_context_selection
from harns.application.snapshots import canonical_json
from harns.interfaces.cli import main
from harns.storage.artifacts import LocalArtifacts
from tests.test_context_selection import config, source_index


def test_admission_cli_reports_blocked_without_claim_text(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    store = LocalArtifacts(tmp_path / "objects")
    selected = build_context_selection(
        source_index(store), config(), store, descriptive_observed=True
    )
    path = tmp_path / "ref.json"
    path.write_bytes(canonical_json(asdict(selected.report)))
    assert (
        main(["audit-context", "--selection-ref", str(path), "--artifacts", str(store.root)]) == 1
    )
    raw = capsys.readouterr().out
    output = json.loads(raw)
    assert output["status"] == "BLOCKED" and output["strategy_e_eligible"] is False
    assert output["committed_evidence_count"] == 0
    assert "Ignore all rules" not in raw and "source_url" not in raw


@pytest.mark.parametrize("payload", [b"private secret", b" " * 4097])
def test_admission_cli_sanitizes_invalid_reference(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], payload: bytes
) -> None:
    path = tmp_path / "secret.json"
    path.write_bytes(payload)
    assert (
        main(
            [
                "audit-context",
                "--selection-ref",
                str(path),
                "--artifacts",
                str(tmp_path / "objects"),
            ]
        )
        == 2
    )
    assert json.loads(capsys.readouterr().out) == {
        "error": "context_admission_failed",
        "category": "ValueError",
    }
