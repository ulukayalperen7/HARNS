"""Strict technical requests retain the complete deterministic configuration."""

from copy import deepcopy
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest

from harns.analytics.technical_events import TechnicalEventConfig
from harns.application.technical_requests import TechnicalRequest, prepare_technical
from harns.data.bist_calendar import bist_calendar
from tests.test_weekday_research import inputs


def config() -> TechnicalEventConfig:
    return TechnicalEventConfig(date(2026, 1, 5), date(2026, 1, 15), date(2026, 1, 23))


def test_request_roundtrip_preserves_custom_nested_settings() -> None:
    base = config()
    custom = replace(
        base,
        indicators=replace(base.indicators, bb_multiplier=Decimal("2.75")),
        trend=replace(base.trend, pivot_right=4),
        horizons=(2, 7),
        high_volume_ratio=Decimal("1.75"),
        persistence=4,
    )
    request = TechnicalRequest(uuid4(), custom, True)
    document = request.to_dict()
    assert document["parameters"]["indicators"]["bb_multiplier"] == "2.75"
    assert document["parameters"]["horizons"] == [2, 7]
    assert TechnicalRequest.from_dict(document) == request
    assert TechnicalRequest(uuid4(), config()).descriptive is False


@pytest.mark.parametrize(
    "mutation",
    [
        "authority",
        "missing",
        "bool_period",
        "numeric_decimal",
        "unknown_nested",
        "mode",
        "unsorted",
        "nan",
    ],
)
def test_request_rejects_malformed_or_authority_bearing_fields(mutation: str) -> None:
    document = deepcopy(TechnicalRequest(uuid4(), config()).to_dict())
    if mutation == "authority":
        document["handlers"] = {}
    elif mutation == "missing":
        del document["parameters"]["trend"]["pivot_left"]
    elif mutation == "bool_period":
        document["parameters"]["indicators"]["bb_period"] = True
    elif mutation == "numeric_decimal":
        document["parameters"]["high_volume_ratio"] = 1.5
    elif mutation == "unknown_nested":
        document["parameters"]["trend"]["handler"] = "run"
    elif mutation == "mode":
        document["descriptive"] = 1
    elif mutation == "unsorted":
        document["parameters"]["horizons"] = [3, 1]
    else:
        document["parameters"]["indicators"]["bb_multiplier"] = "NaN"
    with pytest.raises(ValueError):
        TechnicalRequest.from_dict(document)


def test_prepare_rejects_corrupt_capture_without_publication(tmp_path: Path) -> None:
    store, research, snapshot, _ = inputs(tmp_path)
    (tmp_path / snapshot.capture.key).write_bytes(b"corrupt capture")
    with pytest.raises(ValueError):
        prepare_technical(
            TechnicalRequest(snapshot.snapshot_id, config(), True),
            store,
            research,
            calendar=bist_calendar(),
        )
    assert not research.runs


def test_prepare_adds_publisher_volume_gate_without_publication(tmp_path: Path) -> None:
    import json

    store, research, snapshot, _ = inputs(tmp_path)
    request = TechnicalRequest(snapshot.snapshot_id, config(), True)
    assert not prepare_technical(request, store, research, calendar=bist_calendar()).blocked
    details = json.loads(snapshot.details_json)
    details["volume_unit"] = "unknown"
    research.records[snapshot.snapshot_id] = replace(snapshot, details_json=json.dumps(details))
    result = prepare_technical(request, store, research, calendar=bist_calendar())
    assert "incompatible_volume_semantics" in result.blocked
    assert not research.runs
