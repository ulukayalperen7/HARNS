"""Read exact report rows through the desktop bridge and the loopback model transport."""

import json
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest

from harns.application.retained_measurements import (
    CATALOG_TOOL,
    MAX_PAGE_BYTES,
    SUMMARIES_TOOL,
)
from harns.application.technical_requests import TechnicalRequest
from harns.interfaces import desktop_api
from harns.interfaces.desktop_api import DesktopAPI
from tests.test_desktop_api import weekday_payload
from tests.test_local_chat import request, response, tool
from tests.test_local_chat import server as server
from tests.test_technical_requests import config as technical_config


def _parameters(report: dict[str, Any], **filters: object) -> dict[str, Any]:
    return {
        "run_id": report["run"]["run_id"],
        "report_digest": report["source_run"]["report"]["digest"],
        "filters": dict.fromkeys(("family", "cohort", "period", "horizon")) | filters,
        "offset": 0,
        "limit": 20,
    }


def test_technical_catalog_and_pages_preserve_exact_source_rows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    weekday = weekday_payload(tmp_path)
    api = DesktopAPI(tmp_path)
    technical = TechnicalRequest(UUID(weekday["request"]["snapshot_id"]), technical_config(), True)
    inspected = api.start_technical({"attempt_id": str(uuid4()), "request": technical.to_dict()})
    assert inspected["ok"], inspected
    report = inspected["data"]["view"]
    rows = report["result"]["measurements"]["summaries"]
    params = _parameters(report)
    before = api.get_workspace(), set((tmp_path / "artifacts").iterdir())

    def no_render(*args: object, **kwargs: object) -> str:
        raise AssertionError("measurement lookup must not render report HTML")

    monkeypatch.setattr(desktop_api, "render_scenario_report", no_render)
    catalog = api.get_measurement_catalog({"run_id": params["run_id"]})
    assert catalog["ok"], catalog
    data = catalog["data"]
    assert data["full_catalog_count"] == len(rows) == 552
    assert data["report_digest"] == params["report_digest"]
    assert data["snapshot_ids"] == report["source_run"]["snapshot_ids"]
    assert data["horizons"] == [1, 3, 5, 10]
    cohorts = next(
        item["cohorts"] for item in data["families"] if item["family"] == "bollinger_lower_touch"
    )
    assert len(cohorts) == 4

    collected = []
    while params["offset"] is not None:
        page = api.get_measurement_summaries(params)
        assert page["ok"], page
        assert len(json.dumps(page).encode()) <= MAX_PAGE_BYTES
        assert page["data"]["matched_count"] == len(rows)
        collected.extend(page["data"]["rows"])
        params["offset"] = page["data"]["next_offset"]
    assert collected == [{"index": index, "summary": row} for index, row in enumerate(rows)]

    selection = _parameters(
        report,
        family="bollinger_lower_touch",
        cohort="bearish_supertrend_below_cloud",
        period="out_of_sample",
        horizon=5,
    )
    page = api.get_measurement_summaries(selection)["data"]
    assert page["returned_count"] == 1
    assert page["rows"][0]["index"] >= 12
    assert page["rows"][0]["summary"] == rows[page["rows"][0]["index"]]
    assert not api.get_measurement_summaries(selection | {"report_digest": "0" * 64})["ok"]
    assert not api.get_measurement_summaries(selection | {"limit": 21})["ok"]
    assert not api.get_measurement_summaries(selection | {"offset": True})["ok"]
    assert not api.get_measurement_summaries(
        selection | {"filters": selection["filters"] | {"horizon": 7}}
    )["ok"]
    assert before == (api.get_workspace(), set((tmp_path / "artifacts").iterdir()))

    digest = params["report_digest"]
    (tmp_path / "artifacts" / digest).write_bytes(b"corrupt")
    assert not api.get_measurement_catalog({"run_id": params["run_id"]})["ok"]


def test_local_chat_delivers_exact_weekday_period_to_the_model(tmp_path: Path, server: Any) -> None:
    payload = weekday_payload(tmp_path)
    api = DesktopAPI(tmp_path)
    report = api.start_weekday(payload)["data"]["view"]
    params = _parameters(report, period="out_of_sample")
    run_id = params["run_id"]
    replies, requests = server
    replies.extend(
        [
            response(None, [tool(CATALOG_TOOL, json.dumps({"run_id": run_id}))]),
            response(None, [{**tool(SUMMARIES_TOOL, json.dumps(params)), "id": "call_2"}]),
            response("This is the out-of-sample result."),
        ]
    )
    answer = api.chat(request(context={"run_ids": [run_id], "snapshot_ids": []}))
    assert answer["ok"], answer
    assert answer["data"]["cited_run_ids"] == [run_id]
    assert answer["data"]["unverified"] is True
    assert answer["data"]["tool_calls"][0]["result"]["periods"] == ["in_sample", "out_of_sample"]
    received = json.loads(requests[-1]["messages"][-1]["content"])
    assert received["rows"] == [
        {"index": 1, "summary": report["result"]["measurements"]["summaries"][1]}
    ]
    assert received["full_catalog_count"] == 2
    assert received["report_digest"] == params["report_digest"]
    assert not api.get_measurement_summaries(_parameters(report, horizon=5))["ok"]

    payload["request"]["descriptive"] = False
    payload["attempt_id"] = str(uuid4())
    blocked = api.start_weekday(payload)["data"]["view"]
    selection = api.get_measurement_summaries(_parameters(blocked))["data"]
    assert selection["status"] == "blocked" and selection["rows"] == []
    assert selection["blocked_reasons"]
