"""Actual loopback tool calls publish controlled studies into a reopened SQLite workspace."""

import json
from pathlib import Path
from typing import Any
from uuid import UUID

from harns.interfaces.desktop_api import DesktopAPI
from tests.test_chat_studies import scope
from tests.test_desktop_api import weekday_payload
from tests.test_local_chat import request, response, tool
from tests.test_local_chat import server as server


def configured(tmp_path: Path) -> dict[str, Any]:
    saved = weekday_payload(tmp_path)["request"]
    return request(
        messages=[
            {
                "role": "user",
                "content": "Run my configured weekday study and explain its limitations.",
            }
        ],
        context={"snapshot_ids": [saved["snapshot_id"]], "run_ids": []},
        study=scope(saved),
    )


def test_actual_model_tool_roundtrip_creates_saved_study_and_reopens_report(
    tmp_path: Path, server: Any
) -> None:
    payload = configured(tmp_path)
    replies, requests = server
    replies.extend(
        [
            response(None, [tool("analyze_weekday")]),
            response("The descriptive study remains inconclusive."),
        ]
    )
    api = DesktopAPI(tmp_path)
    result = api.chat(payload)
    assert result["ok"], result
    output = result["data"]["tool_calls"][0]["result"]
    assert output["status"] == "RETAINED"
    assert output["evidence"]["result"]["mode"] == "descriptive_latest_vintage"
    assert output["evidence"]["summary_count"] > 0
    run_id = output["run"]["run_id"]
    assert result["data"]["cited_run_ids"] == [run_id]
    assert "report_html" not in json.dumps(output)
    reopened = DesktopAPI(tmp_path)
    assert (
        reopened.get_study_operation({"operation_id": output["operation"]["operation_id"]})["data"][
            "run"
        ]["run_id"]
        == run_id
    )
    assert reopened.inspect_run(run_id)["ok"]
    assert len(reopened.get_workspace()["data"]["runs"]) == 1
    schemas = requests[1]["tools"]
    assert {schema["function"]["name"] for schema in schemas} == {
        "get_workspace",
        "inspect_run",
        "get_capabilities",
        "get_measurement_catalog",
        "get_measurement_summaries",
        "measure_market_window",
        "analyze_weekday",
    }
    assert all("attempt_id" not in str(schema) for schema in schemas)


def test_selected_market_window_reaches_normal_conversation_tool_loop(
    tmp_path: Path,
    server: Any,
) -> None:
    payload = configured(tmp_path)
    selected = payload["context"]["snapshot_ids"][0]
    request = {
        "snapshot_id": selected,
        "start": payload["study"]["start"],
        "end": payload["study"]["as_of"],
        "descriptive": True,
        "measurement": "ohlcv",
        "parameters": {},
    }
    call = tool("measure_market_window", json.dumps(request))
    replies, requests = server
    replies.extend([response(None, [call]), response("Historical window is ready.")])
    local = DesktopAPI(tmp_path)
    result = local.chat(payload)
    assert result["ok"], result
    used = result["data"]["tool_calls"][0]
    assert used["arguments"] == request
    saved = used["result"]
    assert saved["request"] == request
    assert saved["receipt_id"] in result["data"]["message"]
    assert local.replay_market_window({"receipt_id": saved["receipt_id"]})["data"] == saved
    assert requests[2]["messages"][-1]["role"] == "tool"


def test_bad_sibling_call_prevents_any_financial_dispatch(tmp_path: Path, server: Any) -> None:
    payload = configured(tmp_path)
    server[0].append(
        response(None, [tool("analyze_weekday"), {**tool("approve_run"), "id": "bad_2"}])
    )
    api = DesktopAPI(tmp_path)
    assert not api.chat(payload)["ok"]
    assert api.list_study_operations({"offset": 0, "limit": 10})["data"]["operations"] == []
    assert api.get_workspace()["data"]["runs"] == []


def test_unchanged_action_repeated_under_different_call_ids_reuses_server_binding(
    tmp_path: Path, server: Any
) -> None:
    payload = configured(tmp_path)
    server[0].extend(
        [
            response(None, [tool("analyze_weekday")]),
            response(None, [{**tool("analyze_weekday"), "id": "other_call"}]),
            response("Retained."),
        ]
    )
    api = DesktopAPI(tmp_path)
    result = api.chat(payload)
    assert result["ok"], result
    calls = result["data"]["tool_calls"]
    assert calls[0]["result"]["operation"] == calls[1]["result"]["operation"]
    assert UUID(calls[0]["result"]["operation"]["submission_id"])
    assert len(api.get_workspace()["data"]["runs"]) == 1


def test_no_configured_scope_has_no_calculation_and_catalog_explains_prerequisites(
    tmp_path: Path, server: Any
) -> None:
    server[0].extend(
        [response(None, [tool("get_capabilities")]), response("Configure Analysis first.")]
    )
    api = DesktopAPI(tmp_path)
    result = api.chat(request())
    assert result["ok"], result
    catalog = result["data"]["tool_calls"][0]["result"]
    assert catalog["study"]["available"] is False
    assert catalog["study"]["prerequisites"]
    assert {item["name"] for item in catalog["tools"] if item["available"]} == {
        "get_workspace",
        "inspect_run",
        "get_capabilities",
        "get_measurement_catalog",
        "get_measurement_summaries",
    }
    assert api.get_workspace()["data"]["runs"] == []
