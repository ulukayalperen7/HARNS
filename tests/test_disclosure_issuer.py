"""Explicit unverified issuer evidence cannot bypass historical gates."""

import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest

from harns.application.disclosure_issuer import IssuerEvidenceBinding, assemble_issuer_evidence
from harns.application.disclosure_research import run_disclosure_reaction
from harns.application.issuer_transcription import import_issuer_transcription
from harns.application.research import replay_run
from harns.application.snapshots import canonical_json
from harns.data.bist_calendar import bist_calendar
from tests.test_disclosure_research import inputs
from tests.test_issuer_transcription import SOURCE, transcription


def binding(store, *, future_period: bool = False, future_price_level: bool = False):  # type: ignore[no-untyped-def]
    document = transcription()
    if not future_period:
        for item in document["measures"]:
            context = item["context"]
            context["period_end"] = context["price_level_date"] = "2025-09-30"
            context["period_start"] = {
                "quarter": "2025-07-01",
                "trailing_twelve_months": "2024-10-01",
                "instant": None,
            }[context["period_basis"]]
            if future_price_level:
                context["price_level_date"] = "2026-01-09"
    imported = import_issuer_transcription(json.dumps(document).encode(), (SOURCE,), store)
    return IssuerEvidenceBinding(
        123,
        "synthetic:issuer",
        datetime(2026, 1, 8, 9, tzinfo=UTC),
        canonical_json(imported.to_dict()),
    )


def test_optional_attachment_keeps_baseline_price_results_and_pins_unverified_values(
    tmp_path: Path,
) -> None:
    a, r, ids, refs, cfg, assumptions = inputs(tmp_path)
    baseline = run_disclosure_reaction(
        uuid4(),
        ids,
        refs,
        cfg,
        a,
        r,
        calendar=bist_calendar(),
        descriptive=True,
        assumptions=assumptions,
    )
    before = replay_run(baseline.run_id, a, r)
    chosen = binding(a)
    attempt = uuid4()
    kwargs = {"calendar": bist_calendar(), "descriptive": True, "assumptions": assumptions}
    attached = run_disclosure_reaction(
        attempt,
        ids,
        refs,
        cfg,
        a,
        r,
        issuer_evidence=(chosen,),
        **kwargs,
    )
    report = json.loads(a.read(attached.report))
    assert report["measurements"] == before["measurements"]
    assert report["workflow_version"] == "2" and before["workflow_version"] == "1"
    assert "issuer_evidence" not in before
    item = report["issuer_evidence"][0]
    assert item["disclosure_id"] == 123 and item["status"] == "descriptive_unverified"
    assert item["point_in_time_eligible"] is item["binding_verified"] is False
    assert item["report"]["result"]["metrics"][0]["value"] == "0.2"
    assert item["report"]["result"]["reported_ratios"][0]["value"] == "0.7"
    assert report["analytical_state"] == "INVESTIGATE"
    assert report["stages"].index("ISSUER_EVIDENCE_CHECKED") < report["stages"].index(
        "SNAPSHOTS_LOADED"
    )
    assert attached == run_disclosure_reaction(
        attempt,
        ids,
        refs,
        cfg,
        a,
        r,
        issuer_evidence=(chosen,),
        **kwargs,
    )
    with pytest.raises(ValueError, match="conflict"):
        run_disclosure_reaction(
            attempt,
            ids,
            refs,
            cfg,
            a,
            r,
            issuer_evidence=(
                replace(chosen, assumed_available_at=datetime(2026, 1, 9, tzinfo=UTC)),
            ),
            **kwargs,
        )
    # Removing attachment inputs leaves stored replay available.
    manifest = json.loads(chosen.manifest)
    (tmp_path / manifest["transcription"]["key"]).unlink()
    assert replay_run(attached.run_id, a, r) == report


@pytest.mark.parametrize(
    "case,reason",
    [
        ("strict", "issuer_historical_eligibility_unverified"),
        ("future", "assumed_source_after_cutoff"),
        ("before_disclosure", "assumed_source_before_disclosure"),
        ("future_period", "observation_after_assumed_source_availability"),
        ("future_price_level", "observation_after_assumed_source_availability"),
    ],
)
def test_ineligible_attachments_are_reference_only_without_source_values(
    tmp_path: Path,
    case: str,
    reason: str,
) -> None:
    a, r, ids, refs, cfg, assumptions = inputs(tmp_path)
    chosen = binding(
        a,
        future_period=case == "future_period",
        future_price_level=case == "future_price_level",
    )
    if case == "future":
        chosen = replace(chosen, assumed_available_at=datetime(2026, 1, 24, tzinfo=UTC))
    elif case == "before_disclosure":
        chosen = replace(chosen, assumed_available_at=datetime(2026, 1, 6, tzinfo=UTC))
    strict = case == "strict"
    run = run_disclosure_reaction(
        uuid4(),
        ids,
        refs,
        cfg,
        a,
        r,
        calendar=bist_calendar(),
        descriptive=not strict,
        assumptions=None if strict else assumptions,
        issuer_evidence=(chosen,),
    )
    report = json.loads(a.read(run.report))
    item = report["issuer_evidence"][0]
    assert item["report"] is None and item["exclusion_reason"] == reason
    assert "measures" not in item
    assert report["analytical_state"] == ("ANALYSIS_UNSAFE" if strict else "INVESTIGATE")
    assert (report["measurements"] is None) == strict


@pytest.mark.parametrize(
    "available_at",
    [
        datetime.fromisoformat("2026-01-07T18:24:32+03:00"),
        datetime.fromisoformat("2026-01-24T00:00:00+03:00"),
    ],
)
def test_inclusive_disclosure_and_cutoff_boundaries_use_aware_instants(
    tmp_path: Path,
    available_at: datetime,
) -> None:
    a, r, ids, refs, cfg, assumptions = inputs(tmp_path)
    chosen = replace(binding(a), assumed_available_at=available_at)
    run = run_disclosure_reaction(
        uuid4(),
        ids,
        refs,
        cfg,
        a,
        r,
        calendar=bist_calendar(),
        descriptive=True,
        assumptions=assumptions,
        issuer_evidence=(chosen,),
    )
    assert json.loads(a.read(run.report))["issuer_evidence"][0]["exclusion_reason"] is None


@pytest.mark.parametrize("case", ["unknown_disclosure", "issuer", "duplicate", "naive", "zero_id"])
def test_invalid_bindings_cannot_publish(tmp_path: Path, case: str) -> None:
    a, r, ids, refs, cfg, assumptions = inputs(tmp_path)
    chosen = binding(a)
    with pytest.raises(ValueError):
        if case == "unknown_disclosure":
            chosen = replace(chosen, disclosure_id=124)
        elif case == "issuer":
            chosen = replace(chosen, issuer_ref="another:issuer")
        elif case == "naive":
            chosen = replace(chosen, assumed_available_at=datetime(2026, 1, 8))
        elif case == "zero_id":
            chosen = replace(chosen, disclosure_id=0)
        run_disclosure_reaction(
            uuid4(),
            ids,
            refs,
            cfg,
            a,
            r,
            calendar=bist_calendar(),
            descriptive=True,
            assumptions=assumptions,
            issuer_evidence=(chosen, chosen) if case == "duplicate" else (chosen,),
        )


def test_cli_binds_saved_manifest_and_sanitizes_input_failures(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    import harns.interfaces.research as composition
    from harns.interfaces.cli import main

    a, r, ids, refs, cfg, _ = inputs(tmp_path)
    chosen = binding(a)
    manifest = tmp_path / "issuer-secret.json"
    manifest.write_bytes(chosen.manifest)
    disclosure = tmp_path / "disclosure.json"
    from dataclasses import asdict

    disclosure.write_bytes(
        canonical_json(
            {
                "schema_version": "3",
                "status": "evidence_only",
                "evidence": asdict(refs[0]),
            }
        )
    )
    monkeypatch.setenv("HARNS_DATABASE_URL", "unusable-secret")
    monkeypatch.setattr(composition, "PostgresResearchStore", lambda _: r)
    args = [
        "disclosure-reaction",
        "--stock-snapshot",
        str(ids[0]),
        "--benchmark-snapshot",
        str(ids[1]),
        "--peer-snapshot",
        str(ids[2]),
        "--peer-snapshot",
        str(ids[3]),
        "--disclosure-manifest",
        str(disclosure),
        "--as-of",
        cfg.as_of.isoformat(),
        "--artifacts",
        str(tmp_path),
        "--descriptive",
        "--publication-timezone",
        "Europe/Istanbul",
        "--full-close",
        "18:10",
        "--half-close",
        "12:40",
        "--issuer-evidence",
        "123",
        "synthetic:issuer",
        chosen.assumed_available_at.isoformat(),
        str(manifest),
    ]
    assert main(args) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["report"]["issuer_evidence"][0]["report"] is not None
    assert str(manifest) not in canonical_json(output).decode()
    forged = json.loads(chosen.manifest)
    forged["transcription"] = asdict(a.put(b"[" * 10000 + b"]" * 10000))
    for payload in (b"x" * 65537, b"[" * 10000 + b"]" * 10000, canonical_json(forged)):
        manifest.write_bytes(payload)
        assert main(args) == 2
        failed = capsys.readouterr().out
        assert json.loads(failed)["error"] == "storage_operation_failed"
        assert "issuer-secret" not in failed and "unusable-secret" not in failed


def test_one_issuer_study_cannot_attach_two_declared_issuers(tmp_path: Path) -> None:
    a, _, _, _, cfg, _ = inputs(tmp_path)
    first = binding(a)
    original = json.loads(first.manifest)
    from harns.application.snapshots import ArtifactRef

    document = json.loads(a.read(ArtifactRef(**original["transcription"])))
    for item in document["measures"]:
        item["context"]["issuer_ref"] = "another:issuer"
    imported = import_issuer_transcription(json.dumps(document).encode(), (SOURCE,), a)
    second = replace(
        first,
        disclosure_id=124,
        issuer_ref="another:issuer",
        manifest=canonical_json(imported.to_dict()),
    )
    assumed = datetime(2026, 1, 7, 16, tzinfo=UTC)
    with pytest.raises(ValueError, match="one declared issuer"):
        assemble_issuer_evidence(
            (first, second),
            {123: assumed, 124: assumed},
            cfg.as_of,
            a,
            descriptive=True,
        )


def test_optional_period_changes_preserve_baseline_and_exclude_strict_or_future_values(
    tmp_path: Path,
) -> None:
    a, r, ids, refs, cfg, assumptions = inputs(tmp_path)
    chosen = binding(a)
    common = {"calendar": bist_calendar(), "descriptive": True, "assumptions": assumptions}
    baseline = run_disclosure_reaction(
        uuid4(),
        ids,
        refs,
        cfg,
        a,
        r,
        issuer_evidence=(chosen,),
        **common,
    )
    run = run_disclosure_reaction(
        uuid4(),
        ids,
        refs,
        cfg,
        a,
        r,
        issuer_evidence=(chosen,),
        compare_issuer_periods=True,
        **common,
    )
    report = json.loads(a.read(run.report))
    assert report["workflow_version"] == "3"
    assert report["measurements"] == json.loads(a.read(baseline.report))["measurements"]
    assert "period_changes" not in json.loads(a.read(baseline.report))["issuer_evidence"][0]
    changes = report["issuer_evidence"][0]["period_changes"]
    assert changes["report"]["source_report"] == report["issuer_evidence"][0]["metric_report_ref"]
    assert all(not item["accounting_comparable"] for item in changes["report"]["comparisons"])
    for mode, item in (
        (False, chosen),
        (True, replace(chosen, assumed_available_at=datetime(2026, 1, 24, tzinfo=UTC))),
    ):
        excluded = run_disclosure_reaction(
            uuid4(),
            ids,
            refs,
            cfg,
            a,
            r,
            issuer_evidence=(item,),
            compare_issuer_periods=True,
            calendar=bist_calendar(),
            descriptive=mode,
            assumptions=assumptions if mode else None,
        )
        assert json.loads(a.read(excluded.report))["issuer_evidence"][0]["period_changes"] is None
    with pytest.raises(ValueError):
        run_disclosure_reaction(
            uuid4(),
            ids,
            refs,
            cfg,
            a,
            r,
            compare_issuer_periods=True,
            **common,
        )
