"""Actual offline CLI publication and bounded, secret-safe input failures."""

import json
from pathlib import Path

import pytest

from harns.application.snapshots import ArtifactRef
from harns.storage.artifacts import LocalArtifacts
from tests import test_cli
from tests.test_cli import RunCli
from tests.test_issuer_transcription import SOURCE, transcription

run_cli = test_cli.run_cli


def test_import_command_retains_local_evidence_without_database(
    run_cli: RunCli,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("HARNS_DATABASE_URL", "private-unusable-connection")
    source = tmp_path / "private-source.pdf"
    source.write_bytes(SOURCE)
    data = tmp_path / "private-transcription.json"
    payload = json.dumps(transcription()).encode()
    data.write_bytes(payload)
    target = tmp_path / "objects"
    args = (
        "import-issuer-metrics",
        "--input",
        str(data),
        "--source",
        str(source),
        "--artifacts",
        str(target),
    )
    first = run_cli(*args)
    assert first.returncode == 0, first.stderr
    manifest = json.loads(first.stdout)
    assert manifest["status"] == "evidence_only"
    assert manifest["publication"]["computed_count"] == 3
    store = LocalArtifacts(target)
    assert store.read(ArtifactRef(**manifest["transcription"])) == payload
    report = store.read(ArtifactRef(**manifest["publication"]["report"]))
    assert str(tmp_path).encode() not in report
    assert json.loads(report)["transcription_verified"] is False
    second = run_cli(*args)
    assert second.returncode == 0 and second.stdout == first.stdout
    assert "private-unusable" not in first.stdout + first.stderr


@pytest.mark.parametrize(
    "case",
    [
        "missing",
        "bad_json",
        "wrong_source",
        "empty_source",
        "large_json",
        "large_source",
        "deep_json",
        "numeric_text",
    ],
)
def test_input_failures_return_sanitized_error_without_manifest(
    run_cli: RunCli,
    tmp_path: Path,
    case: str,
) -> None:
    source = tmp_path / "private-secret-source"
    source.write_bytes(SOURCE)
    data = tmp_path / "private-secret-transcription"
    doc = transcription()
    data.write_text(json.dumps(doc))
    if case == "missing":
        data.unlink()
    elif case == "bad_json":
        data.write_bytes(b"private-secret-json")
    elif case == "wrong_source":
        source.write_bytes(b"private-secret-content")
    elif case == "empty_source":
        source.write_bytes(b"")
    elif case == "large_json":
        with data.open("wb") as stream:
            stream.truncate(2 * 1024 * 1024 + 1)
    elif case == "large_source":
        with source.open("wb") as stream:
            stream.truncate(32 * 1024 * 1024 + 1)
    elif case == "deep_json":
        data.write_bytes(b"[" * 2000 + b"]" * 2000)
    else:
        doc["measures"][0]["value"] = "private-secret-number"
        data.write_text(json.dumps(doc))
    result = run_cli(
        "import-issuer-metrics",
        "--input",
        str(data),
        "--source",
        str(source),
        "--artifacts",
        str(tmp_path / "objects"),
    )
    assert result.returncode == 2
    assert json.loads(result.stdout)["error"] == "issuer_transcription_import_failed"
    assert "private-secret" not in result.stdout + result.stderr
    assert "Traceback" not in result.stdout + result.stderr
