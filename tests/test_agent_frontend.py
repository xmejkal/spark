"""
P1398 (#2004): the hook's test of spark's LangGraph agent in servers/agent/, on the system's Python 3.9 and the
standard library alone.

    python3 -m unittest tests.test_agent_frontend

It runs the agent's plain tests (servers/agent/tests/test_plain.py: the scrub, the tool list, the recording that fits
the schemas, the pending write, the mask with no raw path, the demo's place and its transcript), loaded from their file,
so they live in one place. Then it checks what only the repository shows: no file under scripts/ imports servers/, and
graph.py is the only module of the agent that imports LangGraph. The graph's own tests import LangGraph, so they run
only in the agent's venv, and the PR quotes that run: this one does not stand for it.
"""

import ast
import importlib.util
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
AGENT = ROOT / "servers" / "agent"
#: The agent's plain tests, and the name this module loads them by: `tests` is the repository's package here.
PLAIN = AGENT / "tests" / "test_plain.py"
PLAIN_NAME = "agent_test_plain"
#: The top names of the agent's code and its graph's library, which scripts/ never imports.
OUTSIDE_SCRIPTS = ("servers", "spark_agent", "langgraph")


def plain_tests():
    """The module of the agent's plain tests, loaded once from its file."""
    if PLAIN_NAME not in sys.modules:
        spec = importlib.util.spec_from_file_location(PLAIN_NAME, str(PLAIN))
        sys.modules[PLAIN_NAME] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[PLAIN_NAME])
    return sys.modules[PLAIN_NAME]


def imported(path):
    """The top names that one file imports, an import inside a function too."""
    names = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            names.add(node.module.split(".")[0])
    return names


def load_tests(loader, tests, pattern):
    """This module's tests, and the agent's plain tests from their file."""
    tests.addTests(loader.loadTestsFromModule(plain_tests()))
    return tests


class TheAgentStaysOutsideTheCoreTest(unittest.TestCase):
    """The agent is a frontend over the core: the core never reaches back into it, and only its graph knows LangGraph."""

    def test_no_file_under_scripts_imports_the_agent_or_langgraph(self):
        found = {str(path.relative_to(ROOT)): sorted(imported(path) & set(OUTSIDE_SCRIPTS))
                 for path in sorted((ROOT / "scripts").rglob("*.py"))}
        self.assertEqual({name: names for name, names in found.items() if names}, {})

    def test_graph_is_the_only_module_of_the_agent_that_imports_langgraph(self):
        modules = sorted((AGENT / "spark_agent").glob("*.py"))
        self.assertGreater(len(modules), 5)
        self.assertEqual([path.name for path in modules if "langgraph" in imported(path)], ["graph.py"])

    def test_the_hook_runs_the_agents_plain_tests_and_not_an_empty_load(self):
        names = [test.id() for test in unittest.defaultTestLoader.loadTestsFromModule(plain_tests())._tests for test in test._tests]
        self.assertGreater(len(names), 30)
        self.assertTrue(any(".ThePendingWriteTest." in name for name in names), names[:3])


if __name__ == "__main__":
    unittest.main()
