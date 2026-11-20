"""Coverage is counted from verified retained chains, never inferred from ratios."""

import json
from pathlib import Path

import pytest

from harns.application.issuer_coverage import inspect_issuer_coverage
from harns.application.issuer_transcription import import_issuer_transcription
from harns.application.snapshots import canonical_json
from harns.storage.artifacts import LocalArtifacts
from tests.test_issuer_transcription import SOURCE, transcription


def test_coverage_separates_quarter_metrics_reported_ratios_and_strict_gates(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = LocalArtifacts(tmp_path)
    imported = import_issuer_transcription(canonical_json(transcription()), (SOURCE,), store)
    monkeypatch.setattr(store, "put", lambda _: pytest.fail("coverage attempted an artifact write"))
    before = sorted(tmp_path.rglob("*"))
    rows = inspect_issuer_coverage((canonical_json(imported.to_dict()),), store)
    assert len(rows) == 1
    row = rows[0]
    assert row.report == imported.publication.report
    assert row.standalone_quarter_margin_count == 1
    assert row.computed_leverage_count == 1
    assert row.reported_leverage_count == 1
    assert row.exclusions == ()
    assert row.point_in_time_eligible is False
    assert row.historical_gates == (
        "publication_and_availability_unverified",
        "original_source_vintage_unverified",
        "transcription_and_definitions_unverified",
    )
    assert sorted(tmp_path.rglob("*")) == before


def test_missing_ttm_and_annual_margins_do_not_supply_quarter_coverage(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    document = transcription()
    document["measures"] = [
        m for m in document["measures"] if m["context"]["period_basis"] != "trailing_twelve_months"
    ]
    imported = import_issuer_transcription(canonical_json(document), (SOURCE,), store)
    row = inspect_issuer_coverage((canonical_json(imported.to_dict()),), store)[0]
    assert row.computed_leverage_count == 0
    assert row.reported_leverage_count == 1
    assert row.exclusions == (("twelve_month_ebitda_unavailable", 1),)
    for measure in document["measures"]:
        if measure["context"]["period_basis"] == "quarter":
            measure["context"].update(
                period_basis="annual", period_start="2026-01-01", period_end="2026-12-31"
            )
    # Use only the income pair: annual figures must not become standalone Q4.
    document["measures"] = document["measures"][:2]
    imported = import_issuer_transcription(canonical_json(document), (SOURCE,), store)
    row = inspect_issuer_coverage((canonical_json(imported.to_dict()),), store)[0]
    assert row.standalone_quarter_margin_count == 0
    assert row.computed_margin_count == 1


def test_coverage_rejects_duplicate_and_tampered_manifests(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    imported = import_issuer_transcription(canonical_json(transcription()), (SOURCE,), store)
    manifest = canonical_json(imported.to_dict())
    with pytest.raises(ValueError, match="duplicate"):
        inspect_issuer_coverage((manifest, manifest), store)
    forged = json.loads(manifest)
    forged["publication"]["computed_count"] += 1
    with pytest.raises(ValueError):
        inspect_issuer_coverage((canonical_json(forged),), store)


def test_coverage_cli_emits_source_bound_windows_and_sanitizes_failures(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from harns.interfaces.cli import main

    store = LocalArtifacts(tmp_path / "artifacts")
    imported = import_issuer_transcription(canonical_json(transcription()), (SOURCE,), store)
    manifest = tmp_path / "private-manifest.json"
    manifest.write_bytes(canonical_json(imported.to_dict()))
    args = [
        "issuer-coverage",
        "--manifest",
        str(manifest),
        "--artifacts",
        str(tmp_path / "artifacts"),
    ]
    assert main(args) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["point_in_time_eligible"] is False
    assert result["reports"][0]["windows"][0]["context"]["period_basis"] == "quarter"
    assert str(tmp_path) not in json.dumps(result)
    for payload in (b"x" * 65537, b"[" * 10000 + b"]" * 10000, b""):
        manifest.write_bytes(payload)
        assert main(args) == 2
        failure = capsys.readouterr().out
        assert json.loads(failure)["error"] == "issuer_coverage_failed"
        assert "private-manifest" not in failure


def test_coverage_bounds_manifest_selection(tmp_path: Path) -> None:
    for selected in ((), (b"{}",) * 65):
        with pytest.raises(ValueError, match="one and 64"):
            inspect_issuer_coverage(selected, LocalArtifacts(tmp_path))


def test_coverage_order_is_stable_and_missing_source_bytes_fail(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    first = import_issuer_transcription(canonical_json(transcription()), (SOURCE,), store)
    document = transcription()
    for measure in document["measures"]:
        measure["context"]["issuer_ref"] = "synthetic:another"
    second = import_issuer_transcription(canonical_json(document), (SOURCE,), store)
    manifests = (canonical_json(first.to_dict()), canonical_json(second.to_dict()))
    assert inspect_issuer_coverage(manifests, store) == inspect_issuer_coverage(
        manifests[::-1], store
    )
    from hashlib import sha256

    (tmp_path / sha256(SOURCE).hexdigest()).unlink()
    with pytest.raises(ValueError, match="unavailable"):
        inspect_issuer_coverage(manifests, store)


def test_coverage_cli_does_not_create_missing_artifact_root(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from harns.interfaces.cli import main

    manifest = tmp_path / "manifest.json"
    manifest.write_bytes(b"{}")
    root = tmp_path / "absent"
    assert main(["issuer-coverage", "--manifest", str(manifest), "--artifacts", str(root)]) == 2
    assert json.loads(capsys.readouterr().out)["error"] == "issuer_coverage_failed"
    assert not root.exists()
