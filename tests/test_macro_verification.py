"""Read-only FX replay rejects forged source-chain claims."""

import json
from dataclasses import asdict
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from harns.application.macro import import_cbrt_fx, load_cbrt_fx
from harns.application.snapshots import ArtifactRef, canonical_json
from harns.storage.artifacts import LocalArtifacts
from tests.test_cbrt import bulletin


def test_fx_replay_verification_performs_no_writes(tmp_path: Path) -> None:
    store = LocalArtifacts(tmp_path)
    imported = import_cbrt_fx(
        bulletin(), date(2026, 9, 10), datetime(2026, 11, 19, tzinfo=UTC), store
    )

    class ReadOnly:
        def read(self, ref: ArtifactRef) -> bytes:
            return store.read(ref)

        def put(self, payload: bytes) -> ArtifactRef:
            raise AssertionError("verification cannot write")

    result, dataset = load_cbrt_fx(canonical_json(imported.to_dict()), ReadOnly())
    assert result == imported and dataset.quotes[1].unit == 100


@pytest.mark.parametrize("case", ["report", "date", "eligible", "url", "missing", "extra"])
def test_forged_fx_import_cannot_enter_context(tmp_path: Path, case: str) -> None:
    store = LocalArtifacts(tmp_path)
    imported = import_cbrt_fx(
        bulletin(), date(2026, 9, 10), datetime(2026, 11, 19, tzinfo=UTC), store
    )
    manifest = imported.to_dict()
    if case == "report":
        packet = json.loads(store.read(imported.report))
        packet["dataset"]["quotes"][0]["forex_buying"] = "999"
        manifest["report"] = asdict(store.put(canonical_json(packet)))
    elif case == "date":
        manifest["observation_date"] = "2026-09-09"
    elif case == "eligible":
        manifest["point_in_time_eligible"] = True
    elif case == "url":
        manifest["source_url"] = "https://example.invalid/forged"
    elif case == "missing":
        (tmp_path / imported.capture.key).unlink()
    else:
        manifest["verified"] = True
    with pytest.raises(ValueError):
        load_cbrt_fx(canonical_json(manifest), store)
