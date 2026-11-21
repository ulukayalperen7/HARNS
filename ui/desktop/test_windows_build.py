"""Check how the Windows build preserves subprocess streams for MCP and startup checks."""

import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location("desktop_build", Path(__file__).with_name("build.py"))
build = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(build)


class WindowsBuildTests(unittest.TestCase):
    def test_compiles_a_console_enabled_hybrid_executable(self):
        with (
            patch.object(build.sys, "platform", "win32"),
            patch.object(Path, "is_file", return_value=True),
            patch.object(build.subprocess, "call", return_value=0) as call,
        ):
            self.assertEqual(build.main(), 0)
        call.assert_called_once()
        command = call.call_args.args[0]
        self.assertIn("--console", command)
        self.assertNotIn("--windowed", command)
        self.assertEqual(command[command.index("--hide-console") + 1], "hide-early")
