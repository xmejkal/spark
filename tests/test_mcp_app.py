#!/usr/bin/env python3
"""spark's server on the platform's `serve_app` (`python -m spark_mcp.app`) gives a chat what `python -m spark_mcp` gives: the same tools, the
same answers and the same end at a quit. It needs the whole platform-base package in the server's environment, and skips without it."""

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit
import test_mcp_server as mcp  # noqa: E402  (its stdio client, its scratch store and its golden project)
import test_mcp_two_projects as two  # noqa: E402
from suite_runs import needs_tool  # noqa: E402

APP = "spark_mcp.app"
HAS_PLATFORM = "import sys, spark_mcp, platform_base.server as whole; sys.exit('scripts' in whole.__file__)"
#: A slow answer in place of a build: it says that it runs, and at the interrupt it does what a cut deploy does, a last write.
SLOW = """import pathlib, sys, time
from spark_mcp import app, spark_calls
def slow(name, given):
    pathlib.Path(sys.argv[1], "runs").touch()
    try:
        time.sleep(30)
    except KeyboardInterrupt:
        pathlib.Path(sys.argv[1], "cut").touch()
        raise
spark_calls.result_of = slow
app.main([])"""


def started(*words, **options):
    env = dict(os.environ, PYTHONPATH=str(mcp.ROOT / "servers" / "mcp"))
    return subprocess.run([str(mcp.VENV_PYTHON), *words], capture_output=True, text=True, timeout=60, env=env, **options)


def seen(path, seconds):
    """Whether the file is there within that time."""
    end = time.monotonic() + seconds
    while not path.exists() and time.monotonic() < end:
        time.sleep(0.05)
    return path.exists()


WHOLE = mcp.VENV_PYTHON.exists() and started("-c", HAS_PLATFORM).returncode == 0
needs_platform = needs_tool(WHOLE, "the whole platform-base package", "servers/mcp/setup.sh with a platform-base checkout beside this one")


@needs_platform
class RoundTripOnThePlatformTest(mcp.RoundTripTest):
    #: The platform also asks the chat for no border around a card.
    START, APP_META = APP, {"ui": {"permissions": {"clipboardWrite": {}}, "prefersBorder": False}}


@needs_platform
class TwoProjectsOnThePlatformTest(two.TwoProjectsOnOneServerTest):
    START = APP


@needs_platform
class BothStartsTest(mcp.ScratchStore):
    def test_both_starts_list_the_same_tools_and_give_the_same_answers(self):
        layout = {"project": str(mcp.GOLDEN)}
        asked = [("tools/list", {})] + [("tools/call", {"name": name, "arguments": given}) for name, given in (
            ("show-layout", layout), ("show-flow", layout), ("needs", layout), ("drawer", {}), ("list-projects", {}), ("show-flow", {"project": "nowhere"}),
            ("show-flow", dict(layout, colour="red")), ("deploy", layout))]
        answers = []
        for start in ("spark_mcp", APP):
            client = mcp.Client(self.store.name, start)
            self.addCleanup(client.close)
            client.request("initialize", {"protocolVersion": "2025-06-18", "capabilities": {"elicitation": {}}, "clientInfo": {"name": "test", "version": "0"}})
            client.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
            answers.append([client.request(method, given)["result"] for method, given in asked])
        for (method, given), today, platform in zip(asked, *answers):
            with self.subTest(asked=given.get("name", method)):
                self.assertEqual(json.dumps(today, sort_keys=True), json.dumps(platform, sort_keys=True))

    def test_a_quit_after_a_call_ends_the_server_at_once(self):
        client = mcp.Client(self.store.name, APP)
        self.addCleanup(client.close)
        client.request("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "0"}})
        client.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        client.request("tools/call", {"name": "list-projects", "arguments": {}})
        client.process.send_signal(signal.SIGTERM)
        self.assertEqual(client.process.wait(timeout=10), -signal.SIGTERM)

    def test_calls_that_come_together_run_in_the_order_they_came(self):
        folder = Path(self.store.name).resolve() / "p"
        shutil.copytree(mcp.GOLDEN, folder)
        client = mcp.Client(self.store.name, APP)
        self.addCleanup(client.close)
        client.request("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "0"}})
        client.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        sent = range(100, 130)
        for number in sent:
            client.send({"jsonrpc": "2.0", "id": number, "method": "tools/call", "params": {"name": "show-flow", "arguments": {"project": str(folder)}}})
        self.assertEqual([json.loads(client.process.stdout.readline())["id"] for _ in sent], list(sent))

    def test_a_quit_during_a_call_interrupts_the_call(self):
        """P1661: Claude Desktop's quit is a SIGTERM. A deploy that it cuts writes "flash not finished", so it must reach the call."""
        folder = Path(self.store.name)
        process = subprocess.Popen([str(mcp.VENV_PYTHON), "-c", SLOW, str(folder)], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   text=True, env=dict(os.environ, PYTHONPATH=str(mcp.ROOT / "servers" / "mcp")))
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        self.addCleanup(process.stdin.close)
        for message in ({"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}},
                        {"method": "notifications/initialized"}, {"id": 2, "method": "tools/call", "params": {"name": "list-projects", "arguments": {}}}):
            process.stdin.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
        process.stdin.flush()
        self.assertTrue(seen(folder / "runs", 20))
        process.send_signal(signal.SIGTERM)
        self.assertTrue(seen(folder / "cut", 10))
        process.stdin.close()  # the chat app is gone: a thread that still reads stdin holds the process until then, as in the other start
        self.assertEqual(process.wait(timeout=10), 0)


@needs_platform
class OneChatOnlyTest(unittest.TestCase):
    def test_the_jobs_of_the_other_start_are_refused_with_its_name(self):
        for job in ("--web", "--http", "--online", "--online-stop", "--online-status", "--make-token", "--sign-out-all", "--agent", "--port=1"):
            with self.subTest(job=job):
                said = started("-m", APP, job)
                self.assertEqual(said.returncode, 2)
                self.assertIn("python -m spark_mcp", said.stderr)

    def test_the_map_names_every_tool_s_operation(self):
        said = json.loads(started("-m", APP, "--map").stdout)
        self.assertEqual([row["op"] for row in said["operations"]], list(mcp.calls.ALLOW))


class WithoutThePackageTest(unittest.TestCase):
    @mcp.needs_mcp_venv
    def test_the_start_says_what_to_install(self):
        with tempfile.TemporaryDirectory() as other:
            hidden = Path(other) / "platform_base"  # found first, so the installed package is not the one that an import reaches
            hidden.mkdir()
            (hidden / "__init__.py").write_text("")
            env = dict(os.environ, PYTHONPATH=os.pathsep.join([other, str(mcp.ROOT / "servers" / "mcp")]))
            said = subprocess.run([str(mcp.VENV_PYTHON), "-m", APP], capture_output=True, text=True, timeout=60, env=env)
        self.assertEqual(said.returncode, 1)
        self.assertIn("servers/mcp/setup.sh", said.stderr)
        self.assertNotIn("Traceback", said.stderr)


if __name__ == "__main__":
    unittest.main()
