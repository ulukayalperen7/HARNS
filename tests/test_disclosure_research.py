"""Stored disclosure research uses authored evidence and pinned synthetic prices."""

import json
from dataclasses import replace
from datetime import UTC, datetime, time
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest

from harns.analytics.disclosure import DisclosureReactionConfig
from harns.application.disclosure_research import ReactionAssumptions, run_disclosure_reaction
from harns.application.disclosures import import_disclosure
from harns.application.research import replay_run
from harns.application.snapshots import canonical_json
from harns.data.bist_calendar import bist_calendar
from harns.storage.artifacts import ArtifactError
from harns.storage.prices import decode_prices, encode_prices
from tests.test_kap import document
from tests.test_weekday_research import inputs as price_inputs


def inputs(tmp_path: Path):  # type: ignore[no-untyped-def]
    artifacts, repository, first, _ = price_inputs(tmp_path)
    assert first.prices is not None
    ids = []
    for symbol in ("SYN", "INDEX", "P1", "P2"):
        identity = uuid4()
        details = json.loads(first.details_json)
        unit = "index-points" if symbol == "INDEX" else "quote-per-share"
        details["price_unit"] = unit
        bars = tuple(
            replace(bar, instrument_id=identity, price_unit=unit)
            for bar in decode_prices(artifacts.read(first.prices))
        )
        snapshot = replace(
            first,
            snapshot_id=uuid4(),
            attempt_id=uuid4(),
            instrument_id=identity,
            symbol=symbol,
            prices=artifacts.put(encode_prices(bars)),
            details_json=canonical_json(details).decode(),
        )
        repository.publish(snapshot)
        ids.append(snapshot.snapshot_id)
    source = document().replace(b"04.08.2026", b"07.01.2026")
    disclosure = import_disclosure(source, 123, datetime(2026, 11, 19, tzinfo=UTC), artifacts)
    config = DisclosureReactionConfig(
        "SYN", "INDEX", ("P1", "P2"), datetime(2026, 1, 23, 21, tzinfo=UTC), horizons=(1, 5, 20)
    )
    assumptions = ReactionAssumptions("Europe/Istanbul", time(18, 10), time(12, 40))
    return artifacts, repository, tuple(ids), (disclosure.evidence,), config, assumptions


def test_strict_gate_and_descriptive_assumptions_retry_replay(tmp_path: Path) -> None:
    a, r, ids, refs, config, assumptions = inputs(tmp_path)
    strict = run_disclosure_reaction(uuid4(), ids, refs, config, a, r, calendar=bist_calendar())
    report = replay_run(strict.run_id, a, r)
    assert report["analytical_state"] == "ANALYSIS_UNSAFE" and report["measurements"] is None
    attempt = uuid4()
    run = run_disclosure_reaction(
        attempt,
        ids,
        refs,
        config,
        a,
        r,
        calendar=bist_calendar(),
        descriptive=True,
        assumptions=assumptions,
    )
    assert (
        run_disclosure_reaction(
            attempt,
            ids,
            refs,
            config,
            a,
            r,
            calendar=bist_calendar(),
            descriptive=True,
            assumptions=assumptions,
        )
        == run
    )
    report = json.loads(a.read(run.report))
    assert replay_run(run.run_id, a, r) == report
    assert report["analytical_state"] == "INVESTIGATE"
    event = report["measurements"]["events"][0]
    assert event["published_at"] is event["known_at"] is None
    assert event["point_in_time_eligible"] is False
    assert event["availability_basis"] == "assumed_reported_time"
    assert event["anchor_session"] == "2026-01-07"
    assert Decimal(event["outcomes"][0]["benchmark_difference"]) == 0
    assert event["outcomes"][2]["reason"] == "incomplete_horizon"
    assert report["assumptions"]["full_close"] == "18:10:00"
    assert report["disclosures"][0]["evidence"]["digest"] == refs[0].digest
    assert "HINDSIGHT" not in a.read(run.report).decode()
    with pytest.raises(ValueError, match="conflict"):
        run_disclosure_reaction(
            attempt,
            ids,
            refs,
            config,
            a,
            r,
            calendar=bist_calendar(),
            descriptive=True,
            assumptions=replace(assumptions, full_close=time(18, 20)),
        )


@pytest.mark.parametrize("mode,with_assumptions", [(True, False), (False, True)])
def test_assumptions_and_mode_must_be_explicitly_paired(
    tmp_path: Path, mode: bool, with_assumptions: bool
) -> None:
    a, r, ids, refs, config, assumptions = inputs(tmp_path)
    with pytest.raises(ValueError, match="assumptions"):
        run_disclosure_reaction(
            uuid4(),
            ids,
            refs,
            config,
            a,
            r,
            calendar=bist_calendar(),
            descriptive=mode,
            assumptions=assumptions if with_assumptions else None,
        )


@pytest.mark.parametrize("change", ["currency", "price_role", "rejected", "same_instrument"])
def test_semantic_and_identity_gates(tmp_path: Path, change: str) -> None:
    a, r, ids, refs, config, assumptions = inputs(tmp_path)
    snapshot = r.get_snapshot(ids[-1])
    details = json.loads(snapshot.details_json)
    if change == "currency":
        details["currency"] = details["quote_asset"] = "USD"
        assert snapshot.prices is not None
        bars = tuple(replace(bar, currency="USD") for bar in decode_prices(a.read(snapshot.prices)))
        snapshot = replace(snapshot, prices=a.put(encode_prices(bars)))
    elif change == "price_role":
        details["price_unit"] = "index-points"
    elif change == "rejected":
        snapshot = replace(snapshot, prices=None, row_count=0)
    else:
        snapshot = replace(snapshot, instrument_id=r.get_snapshot(ids[0]).instrument_id)
    r.records[ids[-1]] = replace(snapshot, details_json=canonical_json(details).decode())
    if change == "same_instrument":
        with pytest.raises(ValueError, match="distinct"):
            run_disclosure_reaction(
                uuid4(),
                ids,
                refs,
                config,
                a,
                r,
                calendar=bist_calendar(),
                descriptive=True,
                assumptions=assumptions,
            )
    else:
        run = run_disclosure_reaction(
            uuid4(),
            ids,
            refs,
            config,
            a,
            r,
            calendar=bist_calendar(),
            descriptive=True,
            assumptions=assumptions,
        )
        assert replay_run(run.run_id, a, r)["measurements"] is None


def test_report_replay_survives_source_removal_but_retry_does_not(tmp_path: Path) -> None:
    a, r, ids, refs, config, assumptions = inputs(tmp_path)
    run = run_disclosure_reaction(
        uuid4(),
        ids,
        refs,
        config,
        a,
        r,
        calendar=bist_calendar(),
        descriptive=True,
        assumptions=assumptions,
    )
    before = replay_run(run.run_id, a, r)
    (tmp_path / refs[0].key).unlink()
    assert replay_run(run.run_id, a, r) == before
    with pytest.raises(ArtifactError):
        run_disclosure_reaction(
            uuid4(),
            ids,
            refs,
            config,
            a,
            r,
            calendar=bist_calendar(),
            descriptive=True,
            assumptions=assumptions,
        )


def test_modified_evidence_cannot_claim_verification(tmp_path: Path) -> None:
    a, r, ids, refs, config, assumptions = inputs(tmp_path)
    source = json.loads(a.read(refs[0]))
    source["disclosure"]["point_in_time_eligible"] = True
    forged = a.put(canonical_json(source))
    with pytest.raises(ValueError, match="evidence"):
        run_disclosure_reaction(
            uuid4(),
            ids,
            (forged,),
            config,
            a,
            r,
            calendar=bist_calendar(),
            descriptive=True,
            assumptions=assumptions,
        )


def test_unfinished_cutoff_day_bar_does_not_affect_validation_or_measurements(
    tmp_path: Path,
) -> None:
    a, r, ids, refs, config, assumptions = inputs(tmp_path)
    cfg = replace(config, as_of=datetime(2026, 1, 14, 12, tzinfo=UTC))
    before = run_disclosure_reaction(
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
    for identity in ids:
        snapshot = r.get_snapshot(identity)
        assert snapshot.prices is not None
        bars = tuple(
            replace(bar, close=Decimal(-1)) if bar.session_date >= cfg.as_of.date() else bar
            for bar in decode_prices(a.read(snapshot.prices))
        )
        r.records[identity] = replace(snapshot, prices=a.put(encode_prices(bars)))
    after = run_disclosure_reaction(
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
    assert replay_run(before.run_id, a, r) == replay_run(after.run_id, a, r)


@pytest.mark.parametrize(
    "payload",
    [
        b"[]",
        b"{}",
        b'{"schema_version":"1","parser_version":"1","source_kind":"kap_public_html_local_file","capture":null}',
    ],
)
def test_malformed_evidence_has_a_safe_validation_failure(tmp_path: Path, payload: bytes) -> None:
    a, r, ids, _, config, assumptions = inputs(tmp_path)
    with pytest.raises(ValueError):
        run_disclosure_reaction(
            uuid4(),
            ids,
            (a.put(payload),),
            config,
            a,
            r,
            calendar=bist_calendar(),
            descriptive=True,
            assumptions=assumptions,
        )


@pytest.mark.parametrize("change", ["duplicate", "issuer"])
def test_duplicate_or_cross_issuer_filings_cannot_enter_one_study(
    tmp_path: Path, change: str
) -> None:
    a, r, ids, refs, config, assumptions = inputs(tmp_path)
    if change == "issuer":
        source = (
            document()
            .replace(b"/en/Bildirim/123", b"/en/Bildirim/124")
            .replace(b"999-synthetic", b"888-other")
        )
        second = import_disclosure(source, 124, datetime(2026, 11, 19, tzinfo=UTC), a).evidence
    else:
        second = refs[0]
    with pytest.raises(ValueError):
        run_disclosure_reaction(
            uuid4(),
            ids,
            (*refs, second),
            config,
            a,
            r,
            calendar=bist_calendar(),
            descriptive=True,
            assumptions=assumptions,
        )


def test_missing_intermediate_peer_bar_excludes_longer_horizons(tmp_path: Path) -> None:
    a, r, ids, refs, config, assumptions = inputs(tmp_path)
    snapshot = r.get_snapshot(ids[-1])
    assert snapshot.prices is not None
    bars = tuple(
        bar
        for bar in decode_prices(a.read(snapshot.prices))
        if bar.session_date.isoformat() != "2026-01-09"
    )
    r.records[ids[-1]] = replace(snapshot, prices=a.put(encode_prices(bars)), row_count=len(bars))
    run = run_disclosure_reaction(
        uuid4(),
        ids,
        refs,
        config,
        a,
        r,
        calendar=bist_calendar(),
        descriptive=True,
        assumptions=assumptions,
    )
    event = json.loads(a.read(run.report))["measurements"]["events"][0]
    assert event["outcomes"][0]["reason"] is None
    assert event["outcomes"][1]["reason"] == "missing_price"
    assert event["outcomes"][1]["missing_symbols"] == ["P2"]


@pytest.mark.parametrize("include_summary", [False, True])
def test_cli_stores_descriptive_run_and_safely_rejects_missing_assumptions(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    include_summary: bool,
) -> None:
    import harns.interfaces.research as composition
    from harns.interfaces.cli import main

    _, r, ids, refs, config, _ = inputs(tmp_path)
    manifest = tmp_path / "import.json"
    manifest.write_bytes(
        canonical_json(
            {
                "schema_version": "2",
                "status": "evidence_only",
                "evidence": {"key": refs[0].key, "digest": refs[0].digest, "size": refs[0].size},
            }
        )
    )
    monkeypatch.setenv("HARNS_DATABASE_URL", "not-printed-secret")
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
        str(manifest),
        "--as-of",
        config.as_of.isoformat(),
        "--artifacts",
        str(tmp_path),
        "--descriptive",
    ]
    if include_summary:
        args.append("--include-summary")
    assert main(args) == 2
    output = capsys.readouterr().out
    assert json.loads(output)["error"] == "storage_operation_failed"
    assert "not-printed-secret" not in output and str(manifest) not in output
    args.extend(
        (
            "--publication-timezone",
            "Europe/Istanbul",
            "--full-close",
            "18:10",
            "--half-close",
            "12:40",
        )
    )
    assert main(args) == 0
    report = json.loads(capsys.readouterr().out)["report"]
    assert report["analytical_state"] == "INVESTIGATE"
    assert report["assumptions"]["publication_timezone"] == "Europe/Istanbul"
    assert report["workflow_version"] == ("4" if include_summary else "1")
    assert ("horizon_summaries" in report) is include_summary


@pytest.mark.parametrize("payload", [b"[]", b"{}", b"private malformed json", b" " * 65537])
def test_manifest_errors_do_not_include_paths_or_source(tmp_path: Path, payload: bytes) -> None:
    from harns.interfaces.disclosure_research import read_manifest

    manifest = tmp_path / "secret-file.json"
    manifest.write_bytes(payload)
    with pytest.raises(ValueError, match="^invalid local disclosure manifest$"):
        read_manifest(manifest)


def test_strict_validation_ignores_unfinished_cutoff_day_prices(tmp_path: Path) -> None:
    a, r, ids, refs, config, _ = inputs(tmp_path)
    cfg = replace(config, as_of=datetime(2026, 1, 14, 12, tzinfo=UTC))
    before = run_disclosure_reaction(uuid4(), ids, refs, cfg, a, r, calendar=bist_calendar())
    for identity in ids:
        snapshot = r.get_snapshot(identity)
        assert snapshot.prices is not None
        bars = tuple(
            replace(bar, close=Decimal(-1)) if bar.session_date >= cfg.as_of.date() else bar
            for bar in decode_prices(a.read(snapshot.prices))
        )
        r.records[identity] = replace(snapshot, prices=a.put(encode_prices(bars)))
    after = run_disclosure_reaction(uuid4(), ids, refs, cfg, a, r, calendar=bist_calendar())
    assert replay_run(before.run_id, a, r) == replay_run(after.run_id, a, r)


@pytest.mark.parametrize("case", ["source", "cutoff"])
def test_each_filing_and_cutoff_must_fit_calendar_coverage(tmp_path: Path, case: str) -> None:
    a, r, ids, refs, config, assumptions = inputs(tmp_path)
    if case == "source":
        source = document().replace(b"04.08.2026", b"04.08.2028")
        refs = (import_disclosure(source, 123, datetime(2026, 11, 19, tzinfo=UTC), a).evidence,)
    else:
        config = replace(config, as_of=datetime(9999, 12, 31, 23, tzinfo=UTC))
    with pytest.raises(ValueError, match="calendar coverage"):
        run_disclosure_reaction(
            uuid4(),
            ids,
            refs,
            config,
            a,
            r,
            calendar=bist_calendar(),
            descriptive=True,
            assumptions=assumptions,
        )


@pytest.mark.parametrize(
    "wall_date,wall_time", [(b"08.03.2026", b"02:30:00"), (b"01.11.2026", b"01:30:00")]
)
def test_nonexistent_or_ambiguous_publication_wall_time_is_rejected(
    tmp_path: Path, wall_date: bytes, wall_time: bytes
) -> None:
    a, r, ids, _, config, assumptions = inputs(tmp_path)
    source = document().replace(b"04.08.2026", wall_date).replace(b"18:24:32", wall_time)
    ref = import_disclosure(source, 123, datetime(2026, 11, 19, tzinfo=UTC), a).evidence
    with pytest.raises(ValueError, match="wall time"):
        run_disclosure_reaction(
            uuid4(),
            ids,
            (ref,),
            config,
            a,
            r,
            calendar=bist_calendar(),
            descriptive=True,
            assumptions=replace(assumptions, publication_timezone="America/New_York"),
        )
