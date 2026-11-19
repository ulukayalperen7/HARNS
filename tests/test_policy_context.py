"""Authored effective-state selection and retained policy source verification."""

import json
from dataclasses import asdict
from datetime import UTC, date, datetime, time
from pathlib import Path

import pytest

from harns.application.policy import PolicySource, import_policy, load_policy
from harns.application.policy_context import (
    PolicyContextConfig,
    build_policy_context,
    load_policy_context,
)
from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.storage.artifacts import LocalArtifacts
from tests.test_inflation_import import DishonestArtifacts
from tests.test_policy import cbrt, fed


def sources(store: ArtifactStore) -> bytes:
    timestamp = datetime(2026, 11, 19, tzinfo=UTC)
    repo = import_policy(
        cbrt(
            "<tr><td>29.12.2023</td><td>-</td><td>10</td></tr>"
            "<tr><td>04.01.2024</td><td>-</td><td>11</td></tr>"
            "<tr><td>06.01.2024</td><td>-</td><td>12</td></tr>"
        ),
        PolicySource.CBRT,
        timestamp,
        store,
    )
    target = import_policy(fed(), PolicySource.FED, timestamp, store)
    return canonical_json({"schema_version": "1", "manifests": [target.to_dict(), repo.to_dict()]})


def test_policy_replay_is_read_only_and_rejects_forged_report(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    manifest = json.loads(sources(store))["manifests"][0]

    class ReadOnly:
        def read(self, ref: ArtifactRef) -> bytes:
            return store.read(ref)

        def put(self, payload: bytes) -> ArtifactRef:
            raise AssertionError("verification must not write")

    imported, history = load_policy(canonical_json(manifest), ReadOnly())
    assert imported.row_count == len(history.rates) == 1
    report = json.loads(store.read(imported.report))
    report["history"]["rates"][0]["lower_percent"] = "999"
    manifest["report"] = asdict(store.put(canonical_json(report)))
    with pytest.raises(ValueError):
        load_policy(canonical_json(manifest), ReadOnly())


def test_strict_policy_context_contains_no_levels(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    result = build_policy_context(
        sources(store),
        PolicyContextConfig(date(2024, 1, 1), datetime(2024, 1, 5, tzinfo=UTC)),
        store,
    )
    report = json.loads(store.read(result.report))
    assert report["series"] == {}
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    assert result.selected_count == 0 and result.excluded_count == 4
    assert "lower_percent" not in store.read(result.report).decode()


def test_policy_context_keeps_seed_changes_and_excludes_future(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    result = build_policy_context(
        sources(store),
        PolicyContextConfig(date(2024, 1, 1), datetime(2024, 1, 5, tzinfo=UTC), time(9)),
        store,
        descriptive=True,
    )
    report = json.loads(store.read(result.report))
    repo = report["series"]["cbrt_one_week_repo"]
    assert repo["seed"]["effective_date"] == "2023-12-29"
    assert [row["effective_date"] for row in repo["changes"]] == ["2024-01-04"]
    assert repo["active"]["lower_percent"] == "11"
    assert repo["active"]["assumed_effective_at"] == "2024-01-04T06:00:00+00:00"
    assert (
        report["series"]["fed_target_range"]["active"]["assumed_effective_at"]
        == "2024-01-03T14:00:00+00:00"
    )
    assert result.selected_count == 3 and result.excluded_count == 1
    assert report["excluded_sources"][0]["reason"] == "assumed_effective_after_cutoff"
    assert report["point_in_time_eligible"] is False
    assert report["source_index"]
    assert report["analytical_state"] == "INVESTIGATE"


def test_policy_context_uses_source_zone_for_intraday_cutoff(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    result = build_policy_context(
        sources(store),
        PolicyContextConfig(date(2024, 1, 1), datetime(2024, 1, 3, 13, tzinfo=UTC), time(9)),
        store,
        descriptive=True,
    )
    report = json.loads(store.read(result.report))
    assert "fed_target_range" not in report["series"]
    assert report["series"]["cbrt_one_week_repo"]["active"]["lower_percent"] == "10"


def test_policy_duplicate_vintages_are_not_selected_automatically(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    index = json.loads(sources(store))
    index["manifests"].append(index["manifests"][0])
    with pytest.raises(ValueError):
        build_policy_context(
            canonical_json(index),
            PolicyContextConfig(date(2024, 1, 1), datetime(2024, 1, 5, tzinfo=UTC)),
            store,
        )


@pytest.mark.parametrize("descriptive,clock", [(False, time(9)), (True, None)])
def test_policy_clock_requires_explicit_descriptive_mode(
    tmp_path: Path, descriptive: bool, clock: time | None
) -> None:
    store = LocalArtifacts(tmp_path)
    with pytest.raises(ValueError):
        build_policy_context(
            sources(store),
            PolicyContextConfig(date(2024, 1, 1), datetime(2024, 1, 5, tzinfo=UTC), clock),
            store,
            descriptive=descriptive,
        )


def test_policy_context_replay_rejects_forged_active_state(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    result = build_policy_context(
        sources(store),
        PolicyContextConfig(date(2024, 1, 1), datetime(2024, 1, 5, tzinfo=UTC), time(9)),
        store,
        descriptive=True,
    )
    report = load_policy_context(result.report, store)
    report["series"]["cbrt_one_week_repo"]["active"]["lower_percent"] = "999"
    forged = store.put(canonical_json(report))
    with pytest.raises(ValueError):
        load_policy_context(forged, store)


@pytest.mark.parametrize("day,clock", [("March 10", time(2, 30)), ("November 3", time(1, 30))])
def test_policy_context_rejects_nonexistent_or_ambiguous_source_clock(
    tmp_path: Path, day: str, clock: time
) -> None:
    store = LocalArtifacts(tmp_path)
    imported = import_policy(
        fed(rows=f"<tr><td>{day}</td><td>0</td><td>20</td><td>1.25-1.50</td></tr>"),
        PolicySource.FED,
        datetime(2026, 1, 1, tzinfo=UTC),
        store,
    )
    index = canonical_json({"schema_version": "1", "manifests": [imported.to_dict()]})
    with pytest.raises(ValueError):
        build_policy_context(
            index,
            PolicyContextConfig(date(2024, 1, 1), datetime(2024, 12, 1, tzinfo=UTC), clock),
            store,
            descriptive=True,
        )


@pytest.mark.parametrize(
    "field,value",
    [
        ("row_count", True),
        ("source", []),
        ("source_url", "https://example.invalid"),
        ("point_in_time_eligible", True),
    ],
)
def test_policy_manifest_forgery_is_rejected(tmp_path: Path, field: str, value: object) -> None:
    store = LocalArtifacts(tmp_path)
    manifest = json.loads(sources(store))["manifests"][0]
    manifest[field] = value
    with pytest.raises(ValueError):
        load_policy(canonical_json(manifest), store)


@pytest.mark.parametrize("fail_on", [1, 2])
@pytest.mark.parametrize("fault", ["key", "digest", "size", "readback"])
def test_policy_context_verifies_index_and_report_publication(fail_on: int, fault: str) -> None:
    store = DishonestArtifacts(999, fault)
    index = sources(store)
    store.count = 0
    store.fail_on = fail_on
    with pytest.raises(ValueError, match="integrity"):
        build_policy_context(
            index, PolicyContextConfig(date(2024, 1, 1), datetime(2024, 1, 5, tzinfo=UTC)), store
        )
