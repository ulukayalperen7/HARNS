"""Explicit CPI availability is independent of month labels and download time."""

import json
from dataclasses import asdict, replace
from datetime import UTC, date, datetime
from decimal import localcontext
from pathlib import Path

import pytest

from harns.application.inflation import import_cbrt_cpi, load_cbrt_cpi
from harns.application.inflation_context import (
    InflationContextConfig,
    build_inflation_context,
    load_inflation_context,
)
from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.storage.artifacts import LocalArtifacts
from tests.test_inflation import cpi
from tests.test_inflation_import import DishonestArtifacts


def index(store: ArtifactStore, availability: str | None = "2024-03-04T10:00:00+03:00") -> bytes:
    imported = import_cbrt_cpi(cpi(), datetime(2026, 11, 19, tzinfo=UTC), store)
    return canonical_json(
        {
            "schema_version": "1",
            "manifest": imported.to_dict(),
            "availability": [
                {"observation_month": "2024-02-01", "assumed_available_at": availability}
            ],
        }
    )


def config() -> InflationContextConfig:
    return InflationContextConfig(date(2024, 1, 1), datetime(2024, 3, 4, 7, tzinfo=UTC), 30)


def test_explicit_availability_and_read_only_replay(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    publication = build_inflation_context(index(store), config(), store, descriptive=True)

    class ReadOnly:
        def read(self, ref: ArtifactRef) -> bytes:
            return store.read(ref)

        def put(self, payload: bytes) -> ArtifactRef:
            raise AssertionError("source writes forbidden")

    report = load_inflation_context(publication.report, ReadOnly())
    assert report["active"]["observation_month"] == "2024-02-01"
    assert report["active"]["year_to_year_percent"] == "9.13"
    assert report["active"]["month_to_month_percent"] == "-0.42"
    assert report["active"]["assumed_available_at"] == "2024-03-04T07:00:00+00:00"
    assert report["point_in_time_eligible"] is False
    assert report["base_label_mismatch"] is True
    assert publication.selected_count == 1 and publication.excluded_count == 0


def test_strict_context_contains_no_numeric_cpi_values(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    result = build_inflation_context(index(store), config(), store)
    report = json.loads(store.read(result.report))
    assert report["active"] is None and report["observations"] == []
    assert report["analytical_state"] == "ANALYSIS_UNSAFE"
    assert "year_to_year_percent" not in store.read(result.report).decode()


@pytest.mark.parametrize(
    "availability,reason",
    [
        (None, "availability_unknown"),
        ("2024-03-04T10:00:01+03:00", "assumed_availability_after_cutoff"),
        ("2024-02-29T23:59:59+03:00", "observation_month_not_complete_at_assumed_availability"),
    ],
)
def test_unknown_future_or_incomplete_availability_excludes_values(
    tmp_path: Path, availability: str | None, reason: str
) -> None:
    store = LocalArtifacts(tmp_path)
    result = build_inflation_context(index(store, availability), config(), store, descriptive=True)
    report = json.loads(store.read(result.report))
    assert report["active"] is None
    assert report["excluded"][0]["reason"] == reason


def test_absent_binding_and_pre_window_observation_are_explicit(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    payload = json.loads(index(store))
    payload["availability"] = []
    result = build_inflation_context(canonical_json(payload), config(), store, descriptive=True)
    assert json.loads(store.read(result.report))["excluded"][0]["reason"] == "availability_unknown"
    result = build_inflation_context(
        index(store), replace(config(), start_month=date(2024, 3, 1)), store, descriptive=True
    )
    assert (
        json.loads(store.read(result.report))["excluded"][0]["reason"]
        == "observation_before_window"
    )


def test_staleness_uses_month_end_and_keeps_observed_evidence(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    result = build_inflation_context(
        index(store), replace(config(), max_age_days=3), store, descriptive=True
    )
    report = json.loads(store.read(result.report))
    assert report["active"] is None and report["blocked_reasons"] == [
        "latest_available_observation_stale"
    ]
    assert len(report["observations"]) == 1


@pytest.mark.parametrize(
    "field,value",
    [
        ("row_count", True),
        ("base_label_mismatch", False),
        ("source_url", "https://example.org"),
        ("point_in_time_eligible", True),
    ],
)
def test_import_manifest_metadata_forgery_is_rejected(
    tmp_path: Path, field: str, value: object
) -> None:
    store = LocalArtifacts(tmp_path)
    manifest = json.loads(index(store))["manifest"]
    manifest[field] = value
    with pytest.raises(ValueError):
        load_cbrt_cpi(canonical_json(manifest), store)


def test_import_and_context_value_forgery_are_rejected(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    payload = json.loads(index(store))
    manifest = payload["manifest"]
    source = json.loads(store.read(ArtifactRef(**manifest["report"])))
    source["history"]["observations"][0]["year_to_year_percent"] = "999"
    manifest["report"] = asdict(store.put(canonical_json(source)))
    with pytest.raises(ValueError):
        build_inflation_context(canonical_json(payload), config(), store, descriptive=True)
    result = build_inflation_context(index(store), config(), store, descriptive=True)
    report = json.loads(store.read(result.report))
    report["active"]["year_to_year_percent"] = "999"
    with pytest.raises(ValueError):
        load_inflation_context(store.put(canonical_json(report)), store)


@pytest.mark.parametrize("case", ["duplicate", "unknown_month", "naive", "extra", "oversized"])
def test_invalid_availability_index_is_rejected(tmp_path: Path, case: str) -> None:
    store = LocalArtifacts(tmp_path)
    payload = json.loads(index(store))
    if case == "duplicate":
        payload["availability"] *= 2
    elif case == "unknown_month":
        payload["availability"][0]["observation_month"] = "2024-01-01"
    elif case == "naive":
        payload["availability"][0]["assumed_available_at"] = "2024-03-04T10:00:00"
    elif case == "extra":
        payload["extra"] = 1
    else:
        with pytest.raises(ValueError):
            build_inflation_context(b" " * (8 * 1024 * 1024 + 1), config(), store)
        return
    with pytest.raises(ValueError):
        build_inflation_context(canonical_json(payload), config(), store, descriptive=True)


@pytest.mark.parametrize(
    "field,value",
    [
        ("start_month", date(2024, 1, 2)),
        ("as_of", datetime(2024, 1, 1)),
        ("max_age_days", True),
        ("max_age_days", 0),
    ],
)
def test_invalid_configuration_is_rejected(field: str, value: object) -> None:
    with pytest.raises(ValueError):
        replace(config(), **{field: value})  # type: ignore[arg-type]


def test_latest_month_selection_ignores_future_values_and_binding_order(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)

    def evaluate(future: str, reverse: bool) -> dict[str, object]:
        imported = import_cbrt_cpi(
            cpi(
                f"<tr><td>03-2024</td><td>{future}</td><td>1</td></tr>"
                "<tr><td>02-2024</td><td>9.13</td><td>-0.42</td></tr>"
                "<tr><td>01-2024</td><td>8</td><td>1</td></tr>"
            ),
            datetime(2026, 11, 19, tzinfo=UTC),
            store,
        )
        availability = [
            {"observation_month": month, "assumed_available_at": at}
            for month, at in (
                ("2024-01-01", "2024-02-05T10:00:00+03:00"),
                ("2024-02-01", "2024-03-04T10:00:00+03:00"),
                ("2024-03-01", "2024-04-03T10:00:00+03:00"),
            )
        ]
        if reverse:
            availability.reverse()
        payload = canonical_json(
            {"schema_version": "1", "manifest": imported.to_dict(), "availability": availability}
        )
        result = build_inflation_context(payload, config(), store, descriptive=True)
        report: dict[str, object] = json.loads(store.read(result.report))
        return report

    before, after = evaluate("10", False), evaluate("999", True)
    assert before["active"] == after["active"]
    assert before["observations"] == after["observations"]


def test_context_serialization_is_independent_of_caller_decimal_capitals(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    payload = index(store)
    expected = build_inflation_context(payload, config(), store, descriptive=True)
    with localcontext() as context:
        context.prec, context.capitals = 2, 0
        assert build_inflation_context(payload, config(), store, descriptive=True) == expected


@pytest.mark.parametrize("fail_on", [1, 2])
@pytest.mark.parametrize("fault", ["key", "digest", "size", "readback"])
def test_context_publication_verifies_index_and_report(fail_on: int, fault: str) -> None:
    store = DishonestArtifacts(999, fault)
    payload = index(store)
    store.count, store.fail_on = 0, fail_on
    with pytest.raises(ValueError, match="integrity"):
        build_inflation_context(payload, config(), store, descriptive=True)


@pytest.mark.parametrize(
    "timestamp",
    ["9999-12-31T23:59:59-23:59", "0001-01-01T00:00:00+23:59", "9999-12-31T23:59:59+00:00"],
)
def test_cutoff_timezone_overflow_is_a_controlled_error(timestamp: str) -> None:
    with pytest.raises(ValueError, match="supported date range"):
        replace(config(), as_of=datetime.fromisoformat(timestamp))
