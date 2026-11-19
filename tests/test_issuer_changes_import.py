"""Separate period-change artifacts preserve retained issuer report identity."""

import json
from decimal import localcontext
from pathlib import Path

import pytest

from harns.application.issuer_changes import publish_issuer_changes
from harns.application.issuer_transcription import import_issuer_transcription
from harns.application.snapshots import canonical_json
from harns.storage.artifacts import LocalArtifacts
from tests.test_issuer_transcription import SOURCE, transcription


def imported(tmp_path: Path):  # type: ignore[no-untyped-def]
    store = LocalArtifacts(tmp_path)
    document = transcription()
    prior = json.loads(json.dumps(document["measures"][:2]))
    for item in prior:
        item["context"]["period_start"] = "2025-04-01"
        item["context"]["period_end"] = "2025-06-30"
        if item["name"] == "issuer_ebitda":
            item["value"] = "15"
    document["measures"].extend(prior)
    base = import_issuer_transcription(json.dumps(document).encode(), (SOURCE,), store)
    return store, base


def test_standalone_publication_retains_source_chain_and_existing_report(tmp_path: Path) -> None:
    store, base = imported(tmp_path)
    baseline = store.read(base.publication.report)
    strict = publish_issuer_changes(canonical_json(base.to_dict()), store)
    assert strict.computed_count == 0
    descriptive = publish_issuer_changes(canonical_json(base.to_dict()), store, descriptive=True)
    packet = json.loads(store.read(descriptive.report))
    assert descriptive.computed_count == 1
    assert packet["computed_count"] == descriptive.computed_count
    assert packet["excluded_count"] == descriptive.excluded_count
    assert packet["comparisons"][0]["difference"] == "0.05"
    assert packet["source_report"]["digest"] == base.publication.report.digest
    assert packet["point_in_time_eligible"] is False
    assert store.read(base.publication.report) == baseline
    with localcontext() as context:
        context.prec = 2
        context.capitals = 0
        assert descriptive == publish_issuer_changes(
            canonical_json(base.to_dict()), store, descriptive=True
        )


def test_missing_source_chain_prevents_change_publication(tmp_path: Path) -> None:
    store, base = imported(tmp_path)
    (tmp_path / base.transcription.key).unlink()
    with pytest.raises(ValueError):
        publish_issuer_changes(canonical_json(base.to_dict()), store, descriptive=True)


def test_cli_publishes_changes_and_sanitizes_missing_manifest(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from harns.interfaces.cli import main

    store, base = imported(tmp_path)
    manifest = tmp_path / "private-manifest.json"
    manifest.write_bytes(canonical_json(base.to_dict()))
    args = [
        "issuer-changes",
        "--manifest",
        str(manifest),
        "--artifacts",
        str(tmp_path),
        "--descriptive",
    ]
    assert main(args) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["publication"]["computed_count"] == 1
    assert output["report"]["comparisons"][0]["difference"] == "0.05"
    manifest.unlink()
    assert main(args) == 2
    failed = capsys.readouterr().out
    assert json.loads(failed)["error"] == "issuer_changes_failed"
    assert "private-manifest" not in failed
