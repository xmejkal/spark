"""
The thin MCP server's tests (P1394, A1). Run from servers/mcp with the venv's python:
    /Users/petr/.local/share/spark/venvs/mcp/bin/python tests/test_tools.py -v
They live outside tests/, so spark's own suite never collects them. The round trip needs the SDK and skips without it.
"""

import asyncio
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from spark_mcp import calls  # noqa: E402
from spark.core.describe_operations import summary_of  # noqa: E402
from spark_mcp.tools import hints_of, tools_of  # noqa: E402

try:
    from mcp import Client, StdioServerParameters
except ImportError:  # pragma: no cover  the SDK is only in the venv
    Client = None

#: The hints table: effects (as an Operation declares them) to the three hints.
HINTS = (
    (("reads",), {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False}),
    (("reads", "writes"), {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False}),
    (("reads", "deletes"), {"readOnlyHint": False, "destructiveHint": True, "openWorldHint": False}),
    (("reads", "writes", "deletes"), {"readOnlyHint": False, "destructiveHint": True, "openWorldHint": False}),
    (("reads", "fetches"), {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": True}),
    (("reads", "runs"), {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False}),
    (("reads", "asks"), {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False}),
)


class HintsTest(unittest.TestCase):
    def test_the_hints_table(self):
        for effects, hints in HINTS:
            with self.subTest(effects=effects):
                self.assertEqual(hints_of(effects), hints)


class AllowListTest(unittest.TestCase):
    def test_each_listed_name_is_in_the_catalogue_reads_alone_and_has_no_privacy_for(self):
        from spark import operation_catalogue
        for name in calls.ALLOW:
            with self.subTest(name=name):
                self.assertIn(name, operation_catalogue.CATALOGUE)
                operation = operation_catalogue.CATALOGUE[name]
                self.assertEqual(set(operation.effects), {"reads"})
                self.assertIsNone(operation.privacy_for)

    def test_the_allow_list_is_exactly_list_boards_and_needs(self):
        self.assertEqual(calls.ALLOW, ("list-boards", "needs"))


class ToolsTest(unittest.TestCase):
    def test_the_tools_match_the_allow_lists_slice_of_the_registry(self):
        from spark import operation_catalogue
        tools = calls.listed()
        self.assertEqual([tool["name"] for tool in tools], list(calls.ALLOW))
        for tool in tools:
            operation = operation_catalogue.CATALOGUE[tool["name"]]
            self.assertEqual(tool["inputSchema"], operation().input_schema())
            self.assertEqual(tool["annotations"], hints_of(operation.effects))
            self.assertEqual(tool["description"], summary_of(operation))
            self.assertEqual(set(tool), {"name", "description", "inputSchema", "annotations"})

    def test_tools_of_maps_a_row_to_a_plain_dict(self):
        class Fake:
            effects = ("reads", "fetches")

            def input_schema(self):
                return {"type": "object", "properties": {}}
        row = {"op": "fake", "summary": "One sentence."}
        self.assertEqual(tools_of([row], {"fake": Fake}), [{"name": "fake", "description": "One sentence.", "inputSchema": {"type": "object", "properties": {}},
                                                           "annotations": hints_of(Fake.effects)}])

    def test_tools_py_imports_no_sdk(self):
        text = (HERE / "spark_mcp" / "tools.py").read_text()
        self.assertNotIn("import mcp", text)
        self.assertNotIn("from mcp", text)


class CallTest(unittest.TestCase):
    def test_a_name_off_the_list_is_could_not_run(self):
        text, is_error = calls.call("deploy", {})
        self.assertTrue(is_error)
        self.assertEqual(json.loads(text)["status"], "could-not-run")

    def test_an_unknown_argument_is_could_not_run(self):
        text, is_error = calls.call("list-boards", {"nope": 1})
        self.assertTrue(is_error)

    def test_a_run_that_is_ok_is_not_an_error(self):
        text, is_error = calls.call("list-boards", {})
        self.assertFalse(is_error)
        self.assertEqual(json.loads(text)["status"], "ok")


@unittest.skipIf(Client is None, "the mcp SDK is not installed here")
class RoundTripTest(unittest.TestCase):
    def test_initialize_list_and_call_over_stdio(self):
        async def go():
            params = StdioServerParameters(command=sys.executable, args=["-m", "spark_mcp"], cwd=str(HERE))
            async with Client(params) as client:
                listed = await client.list_tools()
                called = await client.call_tool("list-boards", {})
                return listed, called
        listed, called = asyncio.run(go())
        self.assertEqual([tool.name for tool in listed.tools], list(calls.ALLOW))
        self.assertTrue(listed.tools[0].annotations.read_only_hint)
        self.assertIs(listed.tools[0].annotations.destructive_hint, False)
        self.assertEqual(len(called.content), 1)
        self.assertEqual(called.content[0].type, "text")
        self.assertFalse(called.is_error)
        envelope = json.loads(called.content[0].text)
        self.assertEqual((envelope["op"], envelope["status"]), ("list-boards", "ok"))
        self.assertIn("boards", envelope["data"])


if __name__ == "__main__":
    unittest.main()
