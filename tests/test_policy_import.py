"""Immutable offline policy import contracts using synthetic captures."""

import json
from datetime import UTC, datetime, timedelta, timezone
from decimal import localcontext
from pathlib import Path

import pytest

from harns.application.policy import PolicySource, import_policy
from harns.storage.artifacts import LocalArtifacts
from tests.test_inflation_import import DishonestArtifacts
from tests.test_policy import cbrt, fed


@pytest.mark.parametrize("source,payload", [(PolicySource.CBRT, cbrt()), (PolicySource.FED, fed())])
def test_import_retains_bytes_and_unverified_source_times(
    tmp_path: Path, source: PolicySource, payload: bytes
) -> None:
    artifacts = LocalArtifacts(tmp_path)
    retrieved = datetime(2023, 1, 1, 3, tzinfo=timezone(timedelta(hours=3)))
    result = import_policy(payload, source, retrieved, artifacts)
    assert artifacts.read(result.capture) == payload
    report = json.loads(artifacts.read(result.report))
    assert report["schema_version"] == "1"
    assert report["retrieved_at"] == "2023-01-01T00:00:00+00:00"
    assert report["published_at"] is None
    assert report["known_at"] is None
    assert report["point_in_time_eligible"] is False
    assert report["rate_unit"] == "annual_percent"
    assert report["change_unit"] == "basis_points"
    assert report["parser_scope"]
    assert report["source_url"].startswith("https://")
    assert report["history"]["rates"][0]["lower_percent"] in {"12.75", "1.25"}
    assert result.to_dict()["point_in_time_eligible"] is False
    assert import_policy(payload, source, retrieved.astimezone(UTC), artifacts) == result


def test_import_is_independent_of_decimal_context(tmp_path: Path) -> None:
    artifacts = LocalArtifacts(tmp_path)
    timestamp = datetime(2026, 1, 1, tzinfo=UTC)
    payload = cbrt().replace(b"12.75", b"0.00000000001234567890123456789")
    baseline = import_policy(payload, PolicySource.CBRT, timestamp, artifacts)
    with localcontext() as context:
        context.prec = 2
        context.capitals = 0
        assert import_policy(payload, PolicySource.CBRT, timestamp, artifacts) == baseline


def test_invalid_import_writes_no_artifacts(tmp_path: Path) -> None:
    artifacts = LocalArtifacts(tmp_path)
    with pytest.raises(ValueError):
        import_policy(b"<script>shell</script>", PolicySource.FED, datetime.now(UTC), artifacts)
    with pytest.raises(ValueError):
        import_policy(fed(), PolicySource.FED, datetime(2026, 1, 1), artifacts)
    with pytest.raises(ValueError):
        import_policy(fed(), "fed", datetime.now(UTC), artifacts)  # type: ignore[arg-type]
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("fail_on", [1, 2])
@pytest.mark.parametrize("fault", ["key", "digest", "size", "readback"])
def test_policy_rejects_untrustworthy_artifact_port(fail_on: int, fault: str) -> None:
    with pytest.raises(ValueError, match="integrity"):
        import_policy(
            cbrt(), PolicySource.CBRT, datetime.now(UTC), DishonestArtifacts(fail_on, fault)
        )
