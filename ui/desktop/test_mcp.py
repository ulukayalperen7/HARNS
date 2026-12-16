"""MCP discovery and calls through the official SDK stdio client."""

import asyncio
import json
import os
import sys
import tempfile
import unittest
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from mcp import Client, StdioServerParameters

from harns.analytics.weekday import WeekdayConfig
from harns.application.acquisition import Acquisition, Attempt
from harns.application.snapshots import publish_acquisition
from harns.application.weekday_requests import WeekdayRequest
from harns.data.bist_calendar import bist_calendar
from harns.data.normalization import normalize
from harns.data.providers import Capture
from harns.domain.prices import PriceRequest
from harns.storage.artifacts import LocalArtifacts
from harns.storage.sqlite_research import SQLiteResearchStore

MEASUREMENT_TOOLS = {"get_measurement_catalog", "get_measurement_summaries"}
TOOLS = {
    "get_workspace",
    "get_disclosure_catalog",
    "get_research_context_catalog",
    "capture_prices",
    "quarantine_prices",
    "start_weekday",
    "start_technical",
    "start_catchup",
    "start_disclosure_reaction",
    "start_fx_stock",
    "start_lead_lag_event",
    "start_pair_correlation_regime",
    "review_scenario",
    "inspect_run",
    "measure_market_window",
    "replay_market_window",
    *MEASUREMENT_TOOLS,
    "preview_course_study",
    "run_backtest",
    "inspect_course_study",
    "explain_course_study",
    "get_speech_features",
    "get_news_events",
    "get_stock_history",
    "get_index_history",
    "calculate_indicators",
    "detect_reversal_events",
    "find_support_resistance",
    "test_weekday_pattern",
    "rank_sector_relative_strength",
    "get_fundamental_metrics",
    "calculate_fundamental_change",
    "get_macro_context",
    "check_data_quality",
    "build_evidence_bundle",
}


def weekday_request(
    workspace: Path,
    symbol: str = "SYN.IS",
    start: date = date(2026, 1, 2),
    end: date = date(2026, 1, 17),
) -> WeekdayRequest:
    calendar = bist_calendar()
    request = PriceRequest(uuid4(), start, end)
    sessions = calendar.sessions(request.start, request.end)
    rows = [
        {
            "label": f"{day}T00:00:00+03:00",
            "Open": price,
            "High": price,
            "Low": price,
            "Close": price,
            "Volume": 100,
        }
        for day, price in zip(sessions, (100, 90, 81, 72, 80, 90, 81, 72, 64, 60, 56), strict=True)
    ]
    capture = Capture(
        "fixture",
        "synthetic",
        "1",
        "fixture",
        symbol,
        request,
        datetime.combine(end + timedelta(days=1), datetime.min.time(), tzinfo=UTC),
        "TRY",
        calendar.timezone,
        json.dumps(rows).encode(),
        (),
    )
    acquisition = Acquisition(
        normalize(capture),
        capture,
        (),
        (Attempt("fixture", "selected", capture),),
        venue=calendar.venue,
        quote_asset="TRY",
    )
    repository = SQLiteResearchStore(workspace / "harns.sqlite")
    repository.migrate()
    snapshot = publish_acquisition(
        uuid4(),
        acquisition,
        LocalArtifacts(workspace / "artifacts"),
        repository,
    )
    config = WeekdayConfig(date(2026, 1, 5), date(2026, 1, 12), date(2026, 1, 16), Decimal(0))
    return WeekdayRequest(snapshot.snapshot_id, config, descriptive=True)


class MCPTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)

    async def test_market_window_uses_real_stdio_and_retains_replayable_result(self):
        source = weekday_request(Path(self.temporary.name))
        request = {
            "snapshot_id": str(source.snapshot_id),
            "start": "2026-01-05",
            "end": "2026-01-09",
            "descriptive": True,
            "measurement": "performance",
            "parameters": {},
        }
        async with self.connection() as client:
            invalid = await client.call_tool("measure_market_window", request | {"unexpected": 1})
            self.assertTrue(invalid.is_error)
            measurement = await client.call_tool("measure_market_window", request)
            self.assertFalse(measurement.is_error, measurement)
            data = measurement.structured_content["data"]
            self.assertEqual(data["measurements"]["price_return"], "0")
            replay = await client.call_tool(
                "replay_market_window", {"receipt_id": data["receipt_id"]}
            )
            self.assertFalse(replay.is_error, replay)
            self.assertEqual(replay.structured_content["data"], data)

    @asynccontextmanager
    async def connection(self, capabilities=frozenset({"write", "acquire", "network", "review"})):
        launcher = (
            "from pathlib import Path; from harns.interfaces.desktop_api import DesktopAPI; "
            "from mcp_server import run_server; import sys; "
            "run_server(DesktopAPI(Path(sys.argv[1])), frozenset(sys.argv[2:]))"
        )
        parameters = StdioServerParameters(
            command=sys.executable,
            args=["-c", launcher, self.temporary.name, *sorted(capabilities)],
            cwd=Path(__file__).resolve().parent,
            env=dict(os.environ),
        )
        async with Client(parameters) as client:
            yield client

    async def test_default_mcp_policy_denies_unadvertised_writes(self):
        request = weekday_request(Path(self.temporary.name))
        arguments = {"attempt_id": str(uuid4()), "request": request.to_dict()}
        async with self.connection(frozenset()) as client:
            listed = await client.list_tools()
            advertised = {tool.name for tool in listed.tools}
            self.assertIn("get_workspace", advertised)
            for name in ("start_weekday", "capture_prices", "review_scenario"):
                self.assertNotIn(name, advertised)
            before = await client.call_tool("get_workspace", {})
            denied = await client.call_tool("start_weekday", arguments)
            self.assertTrue(denied.is_error)
            self.assertIn("capability", denied.content[0].text)
            injected = await client.call_tool(
                "start_weekday", arguments | {"capabilities": ["write"]}
            )
            self.assertTrue(injected.is_error)
            self.assertEqual(before, await client.call_tool("get_workspace", {}))

    async def test_write_does_not_implicitly_grant_acquisition_or_review(self):
        async with self.connection(frozenset({"write"})) as client:
            listed = await client.list_tools()
            tools = {tool.name for tool in listed.tools}
            self.assertIn("start_weekday", tools)
            for name in ("capture_prices", "review_scenario"):
                self.assertNotIn(name, tools)
                refused = await client.call_tool(name, {})
                self.assertTrue(refused.is_error)
                self.assertIn("capability", refused.content[0].text)

    async def test_discovery_exposes_only_bounded_financial_operations(self):
        async with self.connection() as client:
            result = await client.list_tools()
            advertised = {tool.name for tool in result.tools}
            self.assertEqual(advertised, TOOLS)
            from mcp_server import MCP_CAPABILITIES, tool_names

            from harns.interfaces.desktop_api import DesktopAPI

            api = DesktopAPI(
                Path(self.temporary.name),
                mcp_command=("HARNS",),
                mcp_tools=tool_names(frozenset(MCP_CAPABILITIES)),
            )
            self.assertEqual(set(api.get_client_config()["data"]["tools"]), advertised)
            for tool in result.tools:
                self.assertFalse(tool.input_schema["additionalProperties"])
                if tool.name in MEASUREMENT_TOOLS | {
                    "get_disclosure_catalog",
                    "get_research_context_catalog",
                }:
                    self.assertTrue(tool.annotations.read_only_hint)
                    self.assertTrue(tool.annotations.idempotent_hint)

    async def test_course_state_cannot_skip_preview_or_claim_device_owner_review(self):
        async with self.connection() as client:
            study_id = str(uuid4())
            for tool in ("run_backtest", "explain_course_study", "inspect_course_study"):
                result = await client.call_tool(tool, {"study_id": study_id})
                self.assertTrue(result.is_error)
                self.assertEqual(
                    result.structured_content["error"]["code"], "course_study_rejected"
                )
            result = await client.call_tool("close_course_study", {"study_id": study_id})
            self.assertTrue(result.is_error)

    async def test_empty_workspace_returns_actual_core_records(self):
        async with self.connection() as client:
            result = await client.call_tool("get_workspace", {})
            self.assertFalse(result.is_error)
            self.assertTrue(result.structured_content["ok"])
            data = result.structured_content["data"]
            self.assertEqual(data["snapshots"], [])
            self.assertEqual(data["studies"], [])
            self.assertEqual(data["runs"], [])
            self.assertTrue(data["runtime"]["local"])
            disclosures = await client.call_tool("get_disclosure_catalog", {})
            self.assertFalse(disclosures.is_error)
            self.assertEqual(
                disclosures.structured_content["data"],
                {"bundles": [], "records": [], "truncated": False},
            )
            context = await client.call_tool("get_research_context_catalog", {})
            self.assertFalse(context.is_error)
            self.assertEqual(
                context.structured_content["data"],
                {
                    "macro_contexts": [],
                    "macro_bundles": [],
                    "context_selections": [],
                    "source_manifests": [],
                    "truncated": False,
                    "omitted": 0,
                    "next_offset": None,
                },
            )

    async def test_unknown_capabilities_and_extra_arguments_are_rejected(self):
        async with self.connection() as client:
            for name, arguments in [
                ("shell", {"command": "whoami"}),
                ("get_workspace", {"path": "/tmp"}),
                ("capture_prices", {"attempt_id": "invalid"}),
            ]:
                with self.subTest(name=name, arguments=arguments):
                    result = await client.call_tool(name, arguments)
                    self.assertTrue(result.is_error)

    async def test_invalid_identity_and_nested_request_do_not_write(self):
        async with self.connection() as client:
            invalid = await client.call_tool(
                "capture_prices",
                {
                    "attempt_id": "not-a-uuid",
                    "symbol": "THYAO.IS",
                    "start": "2026-01-01",
                    "end": "2026-02-01",
                },
            )
            self.assertTrue(invalid.is_error)
            self.assertEqual(invalid.structured_content["error"]["code"], "invalid_request")
            nested = await client.call_tool(
                "start_technical",
                {
                    "attempt_id": str(uuid4()),
                    "request": {"snapshot_id": str(uuid4()), "role": "approver"},
                },
            )
            self.assertTrue(nested.is_error)
            self.assertIsNone(nested.structured_content)
            records = await client.call_tool("get_workspace", {})
            self.assertEqual(records.structured_content["data"]["runs"], [])
            self.assertEqual(records.structured_content["data"]["snapshots"], [])

    async def test_measurement_tools_reject_extra_fields(self):
        async with self.connection() as client:
            run_id = str(uuid4())
            extra = await client.call_tool(
                "get_measurement_catalog", {"run_id": run_id, "approve": True}
            )
            self.assertTrue(extra.is_error)
            self.assertIsNone(extra.structured_content)
            nested = await client.call_tool(
                "get_measurement_summaries",
                {
                    "run_id": run_id,
                    "report_digest": "a" * 64,
                    "offset": 0,
                    "limit": 1,
                    "filters": {
                        "family": None,
                        "cohort": None,
                        "period": None,
                        "horizon": None,
                        "approve": True,
                    },
                },
            )
            self.assertTrue(nested.is_error)
            self.assertIsNone(nested.structured_content)

    async def test_catchup_is_explicit_bound_and_resumable_over_stdio(self):
        workspace = Path(self.temporary.name)
        sources = [
            str((await asyncio.to_thread(weekday_request, workspace, symbol)).snapshot_id)
            for symbol in ("BIMAS.IS", "MGROS.IS", "MAVI.IS")
        ]
        parameters = {
            "start": "2026-01-05",
            "as_of": "2026-01-16",
            "split": None,
            "lag_threshold": "0.05",
            "reference": "selected_group",
        }
        request = {
            "attempt_id": str(uuid4()),
            "request": {
                "snapshot_ids": sources,
                "parameters": parameters,
                "descriptive": True,
            },
        }
        async with self.connection() as client:
            invalid = {**request, "request": {**request["request"], "snapshot_ids": sources[:1]}}
            self.assertTrue((await client.call_tool("start_catchup", invalid)).is_error)
            first = await client.call_tool("start_catchup", request)
            self.assertFalse(first.is_error, first.content)
            data = first.structured_content["data"]
            self.assertNotIn("report_html", data)
            view = data["view"]
            self.assertEqual(view["run"]["assessment"], "INCONCLUSIVE")
            self.assertEqual(view["result"]["snapshot_ids"], sources)
            self.assertEqual(
                view["result"]["reference_definition"], "explicit_group_including_target"
            )
            retry = await client.call_tool("start_catchup", request)
            self.assertFalse(retry.is_error, retry.content)
            self.assertEqual(retry.structured_content["data"], data)
            changed = {**request, "request": {**request["request"], "descriptive": False}}
            self.assertTrue((await client.call_tool("start_catchup", changed)).is_error)
            records = await client.call_tool("get_workspace", {})
            self.assertEqual(len(records.structured_content["data"]["runs"]), 1)

    async def test_measurement_page_preserves_original_weekday_rows(self):
        request = await asyncio.to_thread(weekday_request, Path(self.temporary.name))
        async with self.connection() as client:
            study = await client.call_tool(
                "start_weekday",
                {
                    "attempt_id": str(uuid4()),
                    "request": request.to_dict(),
                },
            )
            self.assertFalse(study.is_error, study.content)
            run_id = study.structured_content["data"]["view"]["run"]["run_id"]
            original = study.structured_content["data"]["view"]["result"]["measurements"][
                "summaries"
            ]
            self.assertEqual([row["mean_return"] for row in original], ["0.25", "-0.125"])

            catalog = await client.call_tool("get_measurement_catalog", {"run_id": run_id})
            self.assertFalse(catalog.is_error, catalog.content)
            metadata = catalog.structured_content["data"]
            self.assertEqual(metadata["status"], "available")
            self.assertEqual(metadata["full_catalog_count"], 2)
            self.assertEqual(metadata["periods"], ["in_sample", "out_of_sample"])

            arguments = {
                "run_id": run_id,
                "report_digest": metadata["report_digest"],
                "offset": 0,
                "limit": 1,
                "filters": {"family": None, "cohort": None, "period": None, "horizon": None},
            }
            for index, row in enumerate(original):
                result = await client.call_tool("get_measurement_summaries", arguments)
                self.assertFalse(result.is_error, result.content)
                page = result.structured_content["data"]
                self.assertEqual(page["rows"], [{"index": index, "summary": row}])
                self.assertEqual(page["report_digest"], metadata["report_digest"])
                self.assertEqual(page["matched_count"], 2)
                self.assertEqual(page["next_offset"], 1 if index == 0 else None)
                arguments["offset"] = page["next_offset"]

            records = await client.call_tool("get_workspace", {})
            self.assertEqual(len(records.structured_content["data"]["runs"]), 1)


if __name__ == "__main__":
    unittest.main()
