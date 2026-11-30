"""MCP tool calls are logged with their arguments; identical repeats are flagged."""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "addons/pipecat_assist"))

from loguru import logger
from mcp.client.session_group import StreamableHttpParameters

from app import mcp_bridge
from app.mcp_bridge import RecordingMCPClient


class McpCallLoggingTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        mcp_bridge.clear_mcp_call_history()
        self.lines = []
        sink = logger.add(lambda message: self.lines.append(message.record), level="INFO")
        self.addCleanup(logger.remove, sink)
        session = SimpleNamespace(
            call_tool=AsyncMock(return_value=SimpleNamespace(isError=False, content=[SimpleNamespace(text="ok")]))
        )
        self.client = RecordingMCPClient(server_params=StreamableHttpParameters(url="http://mcp.invalid"))
        self.enterContext(patch.object(self.client, "_open_session", AsyncMock(return_value=session)))

    def logged(self, level):
        return [line["message"] for line in self.lines if line["level"].name == level]

    async def test_call_is_logged_with_its_arguments(self):
        await self.client.call_tool("wochenplan_lesen", {"datum": "2025-10-13"})
        self.assertTrue(any("wochenplan_lesen" in m and '"datum": "2025-10-13"' in m for m in self.logged("INFO")))
        self.assertEqual(self.logged("WARNING"), [])

    async def test_long_arguments_are_shortened(self):
        await self.client.call_tool("artikel_hinzufuegen", {"name": "x" * 1000})
        line = next(m for m in self.logged("INFO") if "artikel_hinzufuegen" in m)
        self.assertLess(len(line), 400)

    async def test_identical_repeat_is_flagged_but_other_arguments_are_not(self):
        await self.client.call_tool("vorrat_lesen", {"offset": 0})
        await self.client.call_tool("vorrat_lesen", {"offset": 50})
        self.assertEqual(self.logged("WARNING"), [])
        await self.client.call_tool("vorrat_lesen", {"offset": 50})
        warnings = self.logged("WARNING")
        self.assertEqual(len(warnings), 1)
        self.assertIn("vorrat_lesen", warnings[0])


if __name__ == "__main__":
    unittest.main()
