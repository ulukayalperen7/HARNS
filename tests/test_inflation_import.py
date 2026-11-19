"""CPI retention and integrity tests against authored synthetic source bytes."""

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from decimal import localcontext
from hashlib import sha256
from pathlib import Path

import pytest

from harns.application.inflation import import_cbrt_cpi
from harns.application.snapshots import ArtifactRef
from harns.storage.artifacts import LocalArtifacts
from tests.test_inflation import cpi


def test_import_retains_source_changes_and_unverified_month_semantics(tmp_path: Path) -> None:
    artifacts = LocalArtifacts(tmp_path)
    timestamp = datetime(2026, 11, 19, 12, tzinfo=timezone(timedelta(hours=3)))
    result = import_cbrt_cpi(cpi(), timestamp, artifacts)
    assert artifacts.read(result.capture) == cpi()
    document = json.loads(artifacts.read(result.report))
    assert document["schema_version"] == "1"
    assert document["publisher"] == "CBRT"
    assert document["statistical_origin"] == "TURKSTAT"
    assert document["retrieved_at"] == "2026-11-19T09:00:00+00:00"
    assert document["published_at"] is None
    assert document["known_at"] is None
    assert document["point_in_time_eligible"] is False
    assert document["value_unit"] == "percent_change"
    assert document["date_semantics"] == "first_day_identifies_observation_month_only"
    assert document["base_label_mismatch"] is True
    assert "source_base_label_mismatch" in document["warnings"]
    assert document["history"]["observations"][0] == {
        "observation_month": "2024-02-01",
        "year_to_year_percent": "9.13",
        "month_to_month_percent": "-0.42",
    }
    assert result.row_count == 1
    assert result.to_dict()["point_in_time_eligible"] is False
    assert import_cbrt_cpi(cpi(), timestamp.astimezone(UTC), artifacts) == result


def test_report_is_decimal_context_independent(tmp_path: Path) -> None:
    artifacts = LocalArtifacts(tmp_path)
    timestamp = datetime(2026, 11, 19, tzinfo=UTC)
    payload = cpi().replace(b"9.13", b"0.00000000001234567890123456789")
    baseline = import_cbrt_cpi(payload, timestamp, artifacts)
    with localcontext() as context:
        context.capitals = 0
        context.prec = 2
        assert import_cbrt_cpi(payload, timestamp, artifacts) == baseline


def test_invalid_input_writes_nothing(tmp_path: Path) -> None:
    artifacts = LocalArtifacts(tmp_path)
    with pytest.raises(ValueError):
        import_cbrt_cpi(b"<script>shell</script>", datetime.now(UTC), artifacts)
    with pytest.raises(ValueError):
        import_cbrt_cpi(cpi(), datetime(2026, 11, 19), artifacts)
    assert list(tmp_path.iterdir()) == []


class DishonestArtifacts:
    """Exercise untrusted storage-port responses rather than filesystem behavior."""

    def __init__(self, fail_on: int, fault: str) -> None:
        self.fail_on = fail_on
        self.fault = fault
        self.objects: dict[str, bytes] = {}
        self.count = 0

    def put(self, payload: bytes) -> ArtifactRef:
        self.count += 1
        digest = sha256(payload).hexdigest()
        ref = ArtifactRef(digest, digest, len(payload))
        self.objects[digest] = payload
        if self.count == self.fail_on:
            if self.fault == "key":
                ref = replace(ref, key="f" * 64)
            elif self.fault == "digest":
                ref = replace(ref, digest="f" * 64)
            elif self.fault == "size":
                ref = replace(ref, size=ref.size + 1)
            else:
                self.objects[digest] = b"corrupt"
        return ref

    def read(self, ref: ArtifactRef) -> bytes:
        return self.objects[ref.digest]


@pytest.mark.parametrize("fail_on", [1, 2])
@pytest.mark.parametrize("fault", ["key", "digest", "size", "readback"])
def test_rejects_untrustworthy_artifact_port(fail_on: int, fault: str) -> None:
    with pytest.raises(ValueError, match="integrity"):
        import_cbrt_cpi(cpi(), datetime.now(UTC), DishonestArtifacts(fail_on, fault))
