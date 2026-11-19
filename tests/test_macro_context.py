"""Explicit assumed FX clocks, cutoff exclusion, units and gaps."""

import json
from datetime import UTC, date, datetime, time
from pathlib import Path

import pytest

from harns.application.macro import import_cbrt_fx
from harns.application.macro_context import (
    MacroContextConfig,
    build_macro_context,
    load_macro_context,
)
from harns.application.snapshots import canonical_json
from harns.storage.artifacts import LocalArtifacts
from tests.test_cbrt import bulletin


def source_index(store: LocalArtifacts) -> bytes:
    manifests = []
    for day, rate in ((8, b"2.0000"), (10, b"3.0000"), (11, b"4.0000")):
        payload = (
            bulletin()
            .replace(b"10.09.2026", f"{day:02}.09.2026".encode())
            .replace(
                b"09/10/2026",
                f"09/{day:02}/2026".encode(),
            )
            .replace(b"2.1000", rate)
            .replace(b"2.2000", rate)
        )
        manifests.append(
            import_cbrt_fx(
                payload, date(2026, 9, day), datetime(2026, 11, 19, tzinfo=UTC), store
            ).to_dict()
        )
    return canonical_json(
        {
            "schema_version": "1",
            "manifests": manifests,
            "unavailable": [{"date": "2026-09-09", "reason": "HTTP404"}],
        }
    )


def test_strict_context_exposes_no_fx_values(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    result = build_macro_context(
        source_index(store),
        MacroContextConfig(date(2026, 9, 8), datetime(2026, 9, 10, 21, tzinfo=UTC)),
        store,
    )
    report = json.loads(store.read(result.report))
    assert report["observations"] == [] and report["summary"] == {}
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    assert report["point_in_time_eligible"] is False
    assert all("quotes" not in item for item in report["excluded_sources"])


def test_descriptive_context_normalizes_units_preserves_missing_and_excludes_future(
    tmp_path: Path,
) -> None:
    store = LocalArtifacts(tmp_path)
    index = source_index(store)
    config = MacroContextConfig(
        date(2026, 9, 8), datetime(2026, 9, 10, 21, tzinfo=UTC), time(16, 30)
    )
    result = build_macro_context(index, config, store, descriptive=True)
    packet = json.loads(store.read(result.report))
    assert result.observation_count == 2
    assert packet["summary"]["USD"]["forex_buying_change"] == "0.5"
    assert packet["summary"]["EUR"]["last_forex_buying"] == "3.0000"
    assert packet["unavailable"] == [{"date": "2026-09-09", "reason": "HTTP404"}]
    assert packet["excluded_sources"][0]["reason"] == "assumed_source_after_cutoff"
    assert packet["analytical_state"] == "INVESTIGATE"
    assert build_macro_context(index, config, store, descriptive=True) == result
    verified = load_macro_context(result.report, store)
    assert verified["summary"] == packet["summary"]
    packet["summary"]["USD"]["forex_buying_change"] = "999"
    with pytest.raises(ValueError):
        load_macro_context(store.put(canonical_json(packet)), store)


def test_intraday_cutoff_does_not_include_unfinished_assumed_fixing(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    config = MacroContextConfig(
        date(2026, 9, 8), datetime(2026, 9, 10, 12, tzinfo=UTC), time(16, 30)
    )
    result = build_macro_context(source_index(store), config, store, descriptive=True)
    assert result.observation_count == 1
    summary = json.loads(store.read(result.report))["summary"]["USD"]
    assert summary["forex_buying_change"] is None
    assert summary["change_reason"] == "insufficient_observations"


@pytest.mark.parametrize("descriptive,clock", [(True, None), (False, time(16, 30))])
def test_mode_and_assumed_clock_must_be_paired(
    tmp_path: Path, descriptive: bool, clock: time | None
) -> None:
    store = LocalArtifacts(tmp_path)
    config = MacroContextConfig(date(2026, 9, 8), datetime(2026, 9, 10, tzinfo=UTC), clock)
    with pytest.raises(ValueError):
        build_macro_context(source_index(store), config, store, descriptive=descriptive)


def test_duplicate_or_contradictory_source_dates_cannot_select_a_vintage(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    document = json.loads(source_index(store))
    config = MacroContextConfig(date(2026, 9, 8), datetime(2026, 9, 10, tzinfo=UTC))
    document["manifests"].append(document["manifests"][0])
    with pytest.raises(ValueError):
        build_macro_context(canonical_json(document), config, store)
    document["manifests"].pop()
    document["unavailable"][0]["date"] = "2026-09-08"
    with pytest.raises(ValueError):
        build_macro_context(canonical_json(document), config, store)


def test_macro_context_cli_emits_bounded_summary_with_retained_full_report(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from harns.interfaces.cli import main

    store = LocalArtifacts(tmp_path)
    path = tmp_path / "index.json"
    path.write_bytes(source_index(store))
    assert (
        main(
            [
                "macro-context",
                "--index",
                str(path),
                "--start",
                "2026-09-08",
                "--as-of",
                "2026-09-10T23:59:59+03:00",
                "--descriptive",
                "--assumed-fixing-time",
                "16:30",
                "--artifacts",
                str(tmp_path),
            ]
        )
        == 0
    )
    output = json.loads(capsys.readouterr().out)
    assert output["publication"]["observation_count"] == 2
    assert output["summary"]["USD"]["forex_buying_change"] == "0.5"
    assert "observations" not in output


def test_malformed_macro_mode_is_rejected_with_validation_error(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    config = MacroContextConfig(date(2026, 9, 8), datetime(2026, 9, 10, tzinfo=UTC))
    result = build_macro_context(source_index(store), config, store)
    report = json.loads(store.read(result.report))
    report["mode"] = []
    with pytest.raises(ValueError):
        load_macro_context(store.put(canonical_json(report)), store)
