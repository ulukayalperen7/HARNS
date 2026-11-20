"""MCP discovery and calls through the official SDK stdio client."""

import os
from contextlib import asynccontextmanager
from pathlib import Path
import sys
import tempfile
import unittest
from uuid import uuid4

from mcp import Client, StdioServerParameters


TOOLS = {"get_workspace", "capture_prices", "quarantine_prices", "start_weekday", "start_technical", "review_scenario", "inspect_run"}


class MCPTests(unittest.IsolatedAsyncioTestCase):
    @asynccontextmanager
    async def connection(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        launcher = (
            "from pathlib import Path; from harns.interfaces.desktop_api import DesktopAPI; "
            "from mcp_server import run_server; import sys; run_server(DesktopAPI(Path(sys.argv[1])))"
        )
        parameters = StdioServerParameters(command=sys.executable,
            args=["-c", launcher, self.temporary.name],
            cwd=Path(__file__).resolve().parent, env=dict(os.environ))
        async with Client(parameters) as client:
            yield client

    async def test_discovery_exposes_only_bounded_financial_operations(self):
        async with self.connection() as client:
            result = await client.list_tools()
            self.assertEqual({tool.name for tool in result.tools}, TOOLS)
            for tool in result.tools:
                self.assertFalse(tool.input_schema["additionalProperties"])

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

    async def test_unknown_capabilities_and_extra_arguments_are_rejected(self):
        async with self.connection() as client:
            for name, arguments in [("shell", {"command": "whoami"}),
                                    ("get_workspace", {"path": "/tmp"}),
                                    ("capture_prices", {"attempt_id": "invalid"})]:
                with self.subTest(name=name, arguments=arguments):
                    result = await client.call_tool(name, arguments)
                    self.assertTrue(result.is_error)

    async def test_invalid_identity_and_nested_request_do_not_write(self):
        async with self.connection() as client:
            invalid = await client.call_tool("capture_prices", {
                "attempt_id": "not-a-uuid", "symbol": "THYAO.IS", "start": "2026-01-01", "end": "2026-02-01"})
            self.assertTrue(invalid.is_error)
            self.assertEqual(invalid.structured_content["error"]["code"], "invalid_request")
            nested = await client.call_tool("start_technical", {
                "attempt_id": str(uuid4()), "request": {"snapshot_id": str(uuid4()), "role": "approver"}})
            self.assertTrue(nested.is_error)
            self.assertIsNone(nested.structured_content)
            records = await client.call_tool("get_workspace", {})
            self.assertEqual(records.structured_content["data"]["runs"], [])
            self.assertEqual(records.structured_content["data"]["snapshots"], [])


if __name__ == "__main__":
    unittest.main()
