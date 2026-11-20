"""Native study requests stay inside the actual retained source interval."""

from dataclasses import replace
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest

from harns.application.technical_requests import TechnicalRequest
from harns.interfaces.desktop_api import DesktopAPI
from harns.storage.sqlite_research import SQLiteResearchStore
from tests.test_desktop_api import weekday_payload
from tests.test_technical_requests import config as technical_config


def request(tmp_path: Path, kind: str) -> dict[str, Any]:
    payload = weekday_payload(tmp_path)
    if kind == "technical":
        payload["request"] = TechnicalRequest(
            UUID(payload["request"]["snapshot_id"]), technical_config(), True
        ).to_dict()
        payload["request"]["parameters"].update(
            start="2026-01-05", split="2026-01-19", as_of="2026-01-23"
        )
    return payload


@pytest.mark.parametrize("kind", ["weekday", "technical"])
@pytest.mark.parametrize("changed", [{"start": "2026-01-01"}, {"as_of": "2026-01-24"}])
def test_outside_source_dates_fail_before_any_run(
    tmp_path: Path, kind: str, changed: dict[str, str]
) -> None:
    payload = request(tmp_path, kind)
    payload["request"]["parameters"].update(changed)
    api = DesktopAPI(tmp_path)
    operation = api.start_weekday if kind == "weekday" else api.start_technical
    result = operation(payload)
    assert result["ok"] is False and result["error"]["code"] == "invalid_request"
    assert api.get_workspace()["data"]["runs"] == []
    assert api.get_workspace()["data"]["studies"] == []


@pytest.mark.parametrize("kind", ["weekday", "technical"])
def test_rejected_snapshot_is_not_a_calculation_input(tmp_path: Path, kind: str) -> None:
    payload = request(tmp_path, kind)
    store = SQLiteResearchStore(tmp_path / "harns.sqlite")
    original = store.get_snapshot(UUID(payload["request"]["snapshot_id"]))
    rejected = replace(original, snapshot_id=uuid4(), attempt_id=uuid4(), prices=None, row_count=0)
    store.publish(rejected)
    payload["request"]["snapshot_id"] = str(rejected.snapshot_id)
    api = DesktopAPI(tmp_path)
    operation = api.start_weekday if kind == "weekday" else api.start_technical
    result = operation(payload)
    assert result["ok"] is False and result["error"]["code"] == "invalid_request"
    assert api.get_workspace()["data"]["runs"] == []
