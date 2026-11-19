"""Synthetic FX capture publication and conservative time semantics."""

import json
from dataclasses import asdict
from datetime import UTC, date, datetime, timedelta, timezone
from decimal import localcontext
from pathlib import Path

import pytest

from harns.application.macro import import_cbrt_fx
from harns.storage.artifacts import LocalArtifacts
from tests.test_cbrt import bulletin


def test_import_preserves_bytes_links_and_unknown_source_availability(tmp_path: Path) -> None:
    artifacts = LocalArtifacts(tmp_path)
    at = datetime(2026, 9, 11, 12, tzinfo=timezone(timedelta(hours=3)))
    result = import_cbrt_fx(bulletin(), date(2026, 9, 10), at, artifacts)
    assert artifacts.read(result.capture) == bulletin()
    document = json.loads(artifacts.read(result.report))
    assert document["capture"] == asdict(result.capture)
    assert document["retrieved_at"] == "2026-09-11T09:00:00+00:00"
    assert document["source_url"] == "https://www.tcmb.gov.tr/kurlar/202609/10092026.xml"
    assert document["known_at"] is document["published_at"] is None
    assert document["point_in_time_eligible"] is False
    assert "indicative_not_executable" in document["warnings"]
    assert "vintage_unverified" in document["warnings"]
    assert document["dataset"]["quotes"][0]["forex_buying"] == "2.1000"
    assert str(tmp_path) not in json.dumps(result.to_dict())


def test_same_source_and_instant_are_deterministic_across_decimal_context(tmp_path: Path) -> None:
    artifacts = LocalArtifacts(tmp_path)
    at = datetime(2026, 9, 11, tzinfo=UTC)
    payload = bulletin().replace(b"2.1000", b"0.00000001")
    result = import_cbrt_fx(payload, date(2026, 9, 10), at, artifacts)
    with localcontext() as context:
        context.prec = 1
        context.capitals = 0
        assert import_cbrt_fx(payload, date(2026, 9, 10), at, artifacts) == result
    document = json.loads(artifacts.read(result.report))
    assert document["dataset"]["quotes"][0]["forex_buying"] == "1E-8"


def test_invalid_input_publishes_nothing(tmp_path: Path) -> None:
    artifacts = LocalArtifacts(tmp_path)
    with pytest.raises(ValueError):
        import_cbrt_fx(b"broken", date(2026, 9, 10), datetime(2026, 9, 11, tzinfo=UTC), artifacts)
    with pytest.raises(ValueError):
        import_cbrt_fx(bulletin(), date(2026, 9, 10), datetime(2026, 9, 11), artifacts)
    assert list(tmp_path.iterdir()) == []


def test_observation_cannot_postdate_declared_retrieval_in_source_timezone(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        import_cbrt_fx(
            bulletin(),
            date(2026, 9, 10),
            datetime(2026, 9, 8, tzinfo=UTC),
            LocalArtifacts(tmp_path),
        )
    assert list(tmp_path.iterdir()) == []
