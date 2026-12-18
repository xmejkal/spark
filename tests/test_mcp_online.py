"""P1752: spark's wiring of `--online`. The tunnel, the state file, the stop and the token commands are copies from platform-base
(`tools/platform_copy.json`) and are tested there; this file holds what spark adds."""

import os
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "servers" / "mcp"))

from spark_mcp.start_rules import online_state  # noqa: E402


class StateTest(unittest.TestCase):
    def test_the_default_path_is_in_the_store(self):
        with tempfile.TemporaryDirectory() as folder, unittest.mock.patch.dict(os.environ, {"SPARK_HOME": folder}):
            self.assertEqual(online_state().path, Path(folder) / "mcp-online.json")


class CommandPageTest(unittest.TestCase):
    """commands/online.md: the page of /spark:online lists only its two lines and says where the URL is."""

    def test_the_page_lists_only_serve_sh_online_and_online_stop_and_names_the_clipboard(self):
        text = (ROOT / "commands" / "online.md").read_text(encoding="utf-8")
        tools = [line for line in text.splitlines() if line.startswith("allowed-tools:")][0]
        self.assertEqual(tools.count("Bash("), 2)
        self.assertIn("servers/mcp/serve.sh --online*", tools)
        self.assertIn("servers/mcp/serve.sh --online-stop", tools)
        self.assertIn("on the person's clipboard", text)
        self.assertIn("Never read `mcp-online.json`", text)


if __name__ == "__main__":
    unittest.main()
