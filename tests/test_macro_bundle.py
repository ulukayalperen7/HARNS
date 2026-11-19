"""Same-cutoff macro components cannot hide unavailable required evidence."""

import json
from dataclasses import asdict
from datetime import UTC, date, datetime, time
from pathlib import Path

import pytest

from harns.application.inflation import import_cbrt_cpi
from harns.application.inflation_context import InflationContextConfig, build_inflation_context
from harns.application.macro import load_cbrt_fx
from harns.application.macro_bundle import build_macro_bundle, load_macro_bundle
from harns.application.macro_context import (
    MacroContextConfig,
    build_macro_context,
    load_macro_context,
)
from harns.application.policy import load_policy
from harns.application.policy_context import (
    PolicyContextConfig,
    build_policy_context,
    load_policy_context,
)
from harns.application.snapshots import ArtifactRef, canonical_json
from harns.storage.artifacts import LocalArtifacts
from tests.test_inflation import cpi
from tests.test_macro_context import source_index
from tests.test_policy_context import sources


def fixture(
    tmp_path: Path,
    *,
    descriptive: bool = True,
    has_cpi: bool = True,
    cutoff: datetime = datetime(2026, 9, 10, 21, tzinfo=UTC),
) -> tuple[LocalArtifacts, tuple[ArtifactRef, ArtifactRef, ArtifactRef]]:
    store = LocalArtifacts(tmp_path)
    start = date(2024, 1, 1)
    fx = build_macro_context(
        source_index(store),
        MacroContextConfig(start, cutoff, time(16, 30) if descriptive else None),
        store,
        descriptive=descriptive,
    )
    policy = build_policy_context(
        sources(store),
        PolicyContextConfig(start, cutoff, time(9) if descriptive else None),
        store,
        descriptive=descriptive,
    )
    imported = import_cbrt_cpi(
        cpi("<tr><td>08-2026</td><td>9.13</td><td>0.42</td></tr>"),
        datetime(2026, 11, 19, tzinfo=UTC),
        store,
    )
    index = canonical_json(
        {
            "schema_version": "1",
            "manifest": imported.to_dict(),
            "availability": [
                {
                    "observation_month": "2026-08-01",
                    "assumed_available_at": "2026-09-03T10:00:00+03:00",
                }
            ]
            if has_cpi
            else [],
        }
    )
    inflation = build_inflation_context(
        index, InflationContextConfig(start, cutoff, 45), store, descriptive=descriptive
    )
    return store, (fx.report, policy.report, inflation.report)


def test_all_required_components_available_and_replay_is_read_only(tmp_path: Path) -> None:
    store, refs = fixture(tmp_path)
    result = build_macro_bundle(*refs, 3, store)

    class ReadOnly:
        def read(self, ref: ArtifactRef) -> bytes:
            return store.read(ref)

        def put(self, payload: bytes) -> ArtifactRef:
            raise AssertionError("source writes forbidden")

    report = load_macro_bundle(result.report, ReadOnly())
    assert result.available_count == 5 and report["analytical_state"] == "INVESTIGATE"
    assert report["point_in_time_eligible"] is False
    assert set(report["components"]) == {
        "USD_TRY",
        "EUR_TRY",
        "cbrt_one_week_repo",
        "fed_target_range",
        "CPI",
    }
    assert all(item["status"] == "available" for item in report["components"].values())
    assert report["components"]["USD_TRY"]["value"]["buying_per_unit"] == "3.0000"
    assert report["components"]["CPI"]["value"]["year_to_year_percent"] == "9.13"
    assert build_macro_bundle(*refs, 3, store) == result


def test_missing_cpi_blocks_complete_bundle_but_preserves_other_components(tmp_path: Path) -> None:
    store, refs = fixture(tmp_path, has_cpi=False)
    result = build_macro_bundle(*refs, 3, store)
    report = json.loads(store.read(result.report))
    assert result.available_count == 4 and report["analytical_state"] == "ANALYSIS_UNSAFE"
    assert report["components"]["CPI"]["value"] is None
    assert report["components"]["USD_TRY"]["value"] is not None


def test_strict_bundle_has_no_numeric_component_values(tmp_path: Path) -> None:
    store, refs = fixture(tmp_path, descriptive=False)
    result = build_macro_bundle(*refs, 3, store)
    report = json.loads(store.read(result.report))
    assert result.available_count == 0
    assert all(item["value"] is None for item in report["components"].values())


def test_stale_fx_does_not_make_persistent_policy_states_stale(tmp_path: Path) -> None:
    store, refs = fixture(tmp_path, cutoff=datetime(2026, 9, 15, 21, tzinfo=UTC))
    result = build_macro_bundle(*refs, 3, store)
    report = json.loads(store.read(result.report))
    assert result.available_count == 3
    assert report["components"]["USD_TRY"]["reason"] == "fx_observation_stale"
    assert report["components"]["fed_target_range"]["status"] == "available"


@pytest.mark.parametrize("mismatch", ["cutoff", "mode", "window"])
def test_context_parameters_must_align(tmp_path: Path, mismatch: str) -> None:
    store, refs = fixture(tmp_path)
    report = json.loads(store.read(refs[2]))
    index_ref = ArtifactRef(**report["source_index"])
    config = InflationContextConfig(
        date(2024, 2, 1) if mismatch == "window" else date(2024, 1, 1),
        datetime(2026, 9, 11, 21, tzinfo=UTC)
        if mismatch == "cutoff"
        else datetime(2026, 9, 10, 21, tzinfo=UTC),
        45,
    )
    alternate = build_inflation_context(
        store.read(index_ref), config, store, descriptive=mismatch != "mode"
    )
    with pytest.raises(ValueError, match="match"):
        build_macro_bundle(refs[0], refs[1], alternate.report, 3, store)


def test_forged_source_summary_and_bundle_values_are_rejected(tmp_path: Path) -> None:
    store, refs = fixture(tmp_path)
    report = json.loads(store.read(refs[0]))
    report["summary"]["USD"]["last_forex_buying"] = "999"
    with pytest.raises(ValueError):
        build_macro_bundle(store.put(canonical_json(report)), refs[1], refs[2], 3, store)
    result = build_macro_bundle(*refs, 3, store)
    report = json.loads(store.read(result.report))
    report["components"]["USD_TRY"]["value"]["buying_per_unit"] = "999"
    with pytest.raises(ValueError):
        load_macro_bundle(store.put(canonical_json(report)), store)


@pytest.mark.parametrize("age", [0, -1, True])
def test_invalid_fx_age_is_rejected(tmp_path: Path, age: int) -> None:
    store, refs = fixture(tmp_path)
    with pytest.raises(ValueError):
        build_macro_bundle(*refs, age, store)


def test_declared_context_size_is_checked_before_read(tmp_path: Path) -> None:
    store, refs = fixture(tmp_path)
    huge = ArtifactRef(refs[0].key, refs[0].digest, 17 * 1024 * 1024)
    with pytest.raises(ValueError, match="size"):
        build_macro_bundle(huge, refs[1], refs[2], 3, store)


@pytest.mark.parametrize("kind", ["fx", "policy"])
@pytest.mark.parametrize("level", ["context", "index", "capture", "source_report"])
def test_nested_macro_artifact_limits_precede_body_reads(
    tmp_path: Path, kind: str, level: str
) -> None:
    store, refs = fixture(tmp_path)
    ref = refs[0 if kind == "fx" else 1]
    loader = load_macro_context if kind == "fx" else load_policy_context
    report = json.loads(store.read(ref))
    source_index_ref = ArtifactRef(**report["source_index"])
    source_index = json.loads(store.read(source_index_ref))
    manifest = source_index["manifests"][0]
    if level == "context":
        bad_ref = ArtifactRef(ref.key, ref.digest, 16 * 1024 * 1024 + 1)
        ref = bad_ref
    elif level == "index":
        bad_ref = ArtifactRef(source_index_ref.key, source_index_ref.digest, 8 * 1024 * 1024 + 1)
        report["source_index"] = asdict(bad_ref)
        ref = store.put(canonical_json(report))
    else:
        field = "capture" if level == "capture" else "report"
        original = ArtifactRef(**manifest[field])
        bad_ref = ArtifactRef(
            original.key, original.digest, (2 if level == "capture" else 16) * 1024 * 1024 + 1
        )
        manifest[field] = asdict(bad_ref)

    class Guard:
        def read(self, requested: ArtifactRef) -> bytes:
            if requested == bad_ref:
                raise AssertionError("oversized body read")
            return store.read(requested)

        def put(self, payload: bytes) -> ArtifactRef:
            raise AssertionError("source writes forbidden")

    with pytest.raises(ValueError, match="size"):
        if level in {"context", "index"}:
            loader(ref, Guard())
        elif kind == "fx":
            load_cbrt_fx(canonical_json(manifest), Guard())
        else:
            load_policy(canonical_json(manifest), Guard())
