"""Serialization and verified snapshot preparation for weekday research requests."""

from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest

from harns.analytics.weekday import WeekdayConfig
from harns.application.price_research import PriceResearchInput
from harns.application.snapshots import ArtifactRef
from harns.application.weekday_requests import WeekdayRequest, prepare_weekday
from harns.data.bist_calendar import bist_calendar
from tests.test_weekday_research import inputs

_MAX_SOURCE_BYTES = 16 * 1024 * 1024


def test_request_roundtrip_preserves_custom_decimal_and_accepts_future_split() -> None:
    # split (2026-02-01) exceeds as_of (2026-01-23): allowed by WeekdayConfig semantics.
    config = WeekdayConfig(date(2026, 1, 5), date(2026, 2, 1), date(2026, 1, 23), Decimal("12.5"))
    request = WeekdayRequest(uuid4(), config, descriptive=True)

    document = request.to_dict()
    assert set(document) == {"snapshot_id", "parameters", "descriptive"}
    assert document["snapshot_id"] == str(request.snapshot_id)
    assert document["descriptive"] is True
    assert document["parameters"] == {
        "start": "2026-01-05",
        "split": "2026-02-01",
        "as_of": "2026-01-23",
        "per_side_cost_bps": "12.5",
    }

    rebuilt = WeekdayRequest.from_dict(document)
    assert rebuilt == request


def test_request_defaults_to_strict_mode() -> None:
    config = WeekdayConfig(date(2026, 1, 5), date(2026, 1, 19), date(2026, 1, 23), Decimal(0))
    request = WeekdayRequest(uuid4(), config)
    assert request.descriptive is False
    assert WeekdayRequest.from_dict(request.to_dict()) == request


def test_from_dict_rejects_non_bool_descriptive() -> None:
    config = WeekdayConfig(date(2026, 1, 5), date(2026, 1, 19), date(2026, 1, 23), Decimal(0))
    document = WeekdayRequest(uuid4(), config).to_dict()
    document["descriptive"] = "yes"
    with pytest.raises(ValueError, match="mode"):
        WeekdayRequest.from_dict(document)


def test_from_dict_rejects_unknown_fields() -> None:
    config = WeekdayConfig(date(2026, 1, 5), date(2026, 1, 19), date(2026, 1, 23), Decimal(0))
    document = {**WeekdayRequest(uuid4(), config).to_dict(), "extra": 1}
    with pytest.raises(ValueError, match="schema"):
        WeekdayRequest.from_dict(document)


def test_from_dict_rejects_missing_fields() -> None:
    config = WeekdayConfig(date(2026, 1, 5), date(2026, 1, 19), date(2026, 1, 23), Decimal(0))
    document = WeekdayRequest(uuid4(), config).to_dict()
    document.pop("descriptive")
    with pytest.raises(ValueError, match="schema"):
        WeekdayRequest.from_dict(document)


def test_from_dict_rejects_date_objects_instead_of_iso_strings() -> None:
    config = WeekdayConfig(date(2026, 1, 5), date(2026, 1, 19), date(2026, 1, 23), Decimal(0))
    document = WeekdayRequest(uuid4(), config).to_dict()
    document["parameters"]["start"] = date(2026, 1, 5)
    with pytest.raises(ValueError, match="string"):
        WeekdayRequest.from_dict(document)


def test_from_dict_rejects_non_finite_decimal() -> None:
    config = WeekdayConfig(date(2026, 1, 5), date(2026, 1, 19), date(2026, 1, 23), Decimal(0))
    document = WeekdayRequest(uuid4(), config).to_dict()
    document["parameters"]["per_side_cost_bps"] = "Infinity"
    with pytest.raises(ValueError, match="finite decimal"):
        WeekdayRequest.from_dict(document)


def test_prepare_weekday_loads_verified_inputs_without_adding_runs(tmp_path: Path) -> None:
    artifacts, repository, manifest, config = inputs(tmp_path)
    request = WeekdayRequest(manifest.snapshot_id, config, descriptive=True)

    result = prepare_weekday(request, artifacts, repository, calendar=bist_calendar())

    assert isinstance(result, PriceResearchInput)
    assert result.snapshot.snapshot_id == manifest.snapshot_id
    assert not repository.runs


def test_prepare_weekday_blocks_rejected_prices_instead_of_raising(tmp_path: Path) -> None:
    artifacts, repository, manifest, config = inputs(tmp_path)
    repository.records[manifest.snapshot_id] = replace(manifest, prices=None, row_count=0)
    request = WeekdayRequest(manifest.snapshot_id, config, descriptive=True)

    result = prepare_weekday(request, artifacts, repository, calendar=bist_calendar())

    assert "rejected_price_snapshot" in result.blocked
    assert not repository.runs


def test_prepare_weekday_rejects_oversize_capture_before_read(tmp_path: Path) -> None:
    artifacts, repository, manifest, config = inputs(tmp_path)
    oversize = ArtifactRef("a" * 64, "a" * 64, _MAX_SOURCE_BYTES + 1)
    repository.records[manifest.snapshot_id] = replace(manifest, capture=oversize)
    request = WeekdayRequest(manifest.snapshot_id, config, descriptive=True)

    with pytest.raises(ValueError, match="size"):
        prepare_weekday(request, artifacts, repository, calendar=bist_calendar())
    assert not repository.runs


def test_prepare_weekday_rejects_tampered_capture_bytes(tmp_path: Path) -> None:
    artifacts, repository, manifest, config = inputs(tmp_path)
    (tmp_path / manifest.capture.key).write_bytes(b"tampered archived provider capture")
    request = WeekdayRequest(manifest.snapshot_id, config, descriptive=True)

    with pytest.raises(ValueError):
        prepare_weekday(request, artifacts, repository, calendar=bist_calendar())
    assert not repository.runs


def test_prepare_weekday_rejects_oversize_prices_before_read(tmp_path: Path) -> None:
    artifacts, repository, manifest, config = inputs(tmp_path)
    oversize = ArtifactRef("b" * 64, "b" * 64, _MAX_SOURCE_BYTES + 1)
    repository.records[manifest.snapshot_id] = replace(manifest, prices=oversize)
    request = WeekdayRequest(manifest.snapshot_id, config, descriptive=True)

    with pytest.raises(ValueError, match="size"):
        prepare_weekday(request, artifacts, repository, calendar=bist_calendar())
