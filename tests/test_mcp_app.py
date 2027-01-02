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
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit
import test_mcp_server as mcp  # noqa: E402  (its stdio client, its scratch store and its golden project)
import test_mcp_two_projects as two  # noqa: E402
from platform_base.core.spark_version import version  # noqa: E402
from suite_runs import needs_tool  # noqa: E402

APP = "spark_mcp.app"
HAS_PLATFORM = "import sys, spark_mcp, platform_base.server as whole; sys.exit('scripts' in whole.__file__)"
#: A slow answer in place of a build: it says that it runs, and at the interrupt it does what a cut deploy does, a last write.
SLOW = """import pathlib, sys, time
from spark_mcp import app, spark_calls
def slow(name, given):
    try:  # before the mark, so a signal that comes at once is caught too
        pathlib.Path(sys.argv[1], "runs").touch()
        time.sleep(30)
    except KeyboardInterrupt:
        pathlib.Path(sys.argv[1], "cut").touch()
        raise
spark_calls.result_of = slow
app.main([])"""
#: Three of spark's jobs with an error that nobody expected: a read, the dry run of a write, and the write.
BROKEN = """from spark_mcp import app, spark_calls
def broken(self, **values):
    raise KeyError("a private word")
for op in ("list-projects", "drawer-set"):
    spark_calls.catalogue[op].run = broken
app.main([])"""


def started(*words, **options):
    env = dict(os.environ, PYTHONPATH=str(mcp.ROOT / "servers" / "mcp"))
    return subprocess.run([str(mcp.VENV_PYTHON), *words], capture_output=True, text=True, timeout=60, env=env, **options)


def started_in(home, *words):
    """`started` on the store in the folder `home`."""
    env = dict(os.environ, SPARK_HOME=str(home), PYTHONPATH=str(mcp.ROOT / "servers" / "mcp"))
    return subprocess.run([str(mcp.VENV_PYTHON), *words], capture_output=True, text=True, timeout=60, env=env)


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
    MORE_TOOLS = ["app-status", "events", "read_script"]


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
        answers[1][0]["tools"] = [tool for tool in answers[1][0]["tools"] if tool["name"] not in RoundTripOnThePlatformTest.MORE_TOOLS]  # the platform's own
        for answer in answers[1][1:]:
            self.assertIsInstance(answer["_meta"].pop("platform/at"), int)  # when the answer was made, which today's start does not say
            answer["_meta"] or answer.pop("_meta")
        for (method, given), today, platform in zip(asked, *answers):
            with self.subTest(asked=given.get("name", method)):
                self.assertEqual(json.dumps(today, sort_keys=True), json.dumps(platform, sort_keys=True))

    def test_app_status_says_which_spark_runs_and_that_its_store_is_well(self):
        client = mcp.Client(self.store.name, APP)
        self.addCleanup(client.close)
        client.request("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "0"}})
        client.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        tool = next(each for each in client.request("tools/list", {})["result"]["tools"] if each["name"] == "app-status")
        self.assertTrue(tool["annotations"]["readOnlyHint"])
        answer = client.request("tools/call", {"name": "app-status", "arguments": {}})["result"]
        self.assertFalse(answer["isError"])
        said = json.loads(answer["content"][0]["text"])["data"]
        self.assertEqual(next(iter(said)), "outside_text")  # it names the newest changes by their titles
        commit = subprocess.run(["git", "-C", str(mcp.ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()  # none in the push's archive
        self.assertEqual((said["app"], said["version"], (said["release"] or "").split("+")[0]), ("spark", version(mcp.ROOT), commit))
        self.assertIn("pass", [check["status"] for check in said["checks"] if check["name"].startswith("store")])
        self.assertNotIn(self.store.name, json.dumps(said))
        self.assertEqual(os.listdir(self.store.name), [])

    def test_a_script_gives_a_few_facts_out_of_spark_s_reads(self):
        said = self.script("layout = read('show-layout', project=%r)\n[len(layout['parts']), 'svg' in layout, read('show-flow', project=%r)['outside_text'][:9]]" % ((str(mcp.GOLDEN),) * 2))
        self.assertEqual((said["status"], said["data"]["result"], said["data"]["reads"]), ("ok", [4, False, "The names"], ["show-layout", "show-flow"]))
        self.assertEqual(os.listdir(self.store.name), [])

    def test_a_script_can_call_no_tool_that_writes_runs_or_touches_a_board(self):
        reads = {name for name in [*mcp.calls.ALLOW, "needs-set-preview", "app-status", "events", "read_script"] if self.script("read(%r, colour='red')" % name)["unchecked"][0]["sentence"].count("no tool that a script can read with") == 0}
        self.assertEqual(reads, {"show-layout", "make-picture", "list-projects", "show-flow", "needs", "match", "offer", "tally", "shopping-list", "drawer", "list-feedback"})

    def test_a_crash_is_kept_with_no_word_of_the_person_and_events_says_it(self):
        env = dict(os.environ, SPARK_HOME=self.store.name, PYTHONPATH=str(mcp.ROOT / "servers" / "mcp"))
        asked = [{"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}},
                 {"method": "notifications/initialized"}]
        asked += [{"id": number, "method": "tools/call", "params": {"name": name, "arguments": given}} for number, (name, given) in enumerate(
            (("list-projects", {}), ("list-projects", {}), ("drawer-set-preview", {"project": str(mcp.GOLDEN), "items": {}}), ("events", {})), 2)]
        process = subprocess.Popen([str(mcp.VENV_PYTHON), "-c", BROKEN], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=env)
        self.addCleanup(process.communicate)
        self.addCleanup(process.kill)
        for message in asked:
            process.stdin.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
        process.stdin.flush()
        answers = [json.loads(process.stdout.readline())["result"] for _ in range(5)]
        self.assertEqual([each["structuredContent"]["unchecked"][0]["code"] for each in answers[1:4]], ["crash"] * 3)
        events = json.loads(answers[4]["content"][0]["text"])["data"]["events"]
        self.assertEqual(sorted((each["data"]["operation"], each["data"]["count"], each["data"]["exception.type"], each["data"]["service.version"]) for each in events),
                         [("drawer-set", 1, "KeyError", version(mcp.ROOT)), ("list-projects", 2, "KeyError", version(mcp.ROOT))])
        self.assertNotIn("private word", json.dumps(events) + (Path(self.store.name) / ".crashes.json").read_text())

    def script(self, code):
        """The envelope of one `read_script`, in one server for the whole test."""
        if not hasattr(self, "client"):
            self.client = mcp.Client(self.store.name, APP)
            self.addCleanup(self.client.close)
            started = self.client.request("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "0"}})["result"]
            self.assertIn("read_script", started["instructions"])
            self.client.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        answer = self.client.request("tools/call", {"name": "read_script", "arguments": {"why": "a test", "code": code}})["result"]
        return json.loads(answer["content"][0]["text"])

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

    def test_a_quit_during_a_script_ends_the_server_at_once(self):
        """The sandbox would turn an interrupt into an error of the script, and the server would live on."""
        folder = Path(self.store.name)
        process = subprocess.Popen([str(mcp.VENV_PYTHON), "-c", SLOW, str(folder)], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   text=True, env=dict(os.environ, PYTHONPATH=str(mcp.ROOT / "servers" / "mcp")))
        self.addCleanup(process.communicate)
        self.addCleanup(process.kill)
        for message in ({"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}},
                        {"method": "notifications/initialized"},
                        {"id": 2, "method": "tools/call", "params": {"name": "read_script", "arguments": {"why": "a test", "code": "read('list-projects')"}}}):
            process.stdin.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
        process.stdin.flush()
        self.assertTrue(seen(folder / "runs", 20))
        process.send_signal(signal.SIGTERM)
        self.assertEqual(process.wait(timeout=10), -signal.SIGTERM)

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
class ThePageOnThePlatformTest(mcp.WebRoundTripTest):
    START, LOUD = APP, ()

    def test_a_port_in_use_and_a_url_file_that_cannot_be_written_are_one_sentence(self):
        for more, words in ((("--port", str(self.port)), "in use"), (("--port", str(mcp.free_port()), "--url-file", str(self.log / "url")), "url")):
            with self.subTest(words=words):
                said = self.run_web("--project", str(self.project), *more)
                self.assertEqual(said.returncode, 2, said.stderr)
                self.assertIn(words, said.stderr)
                self.assertNotIn("Traceback", said.stderr)

    def test_the_page_takes_no_job_that_only_prints(self):
        said = self.run_web("--project", str(self.project), "--short")
        self.assertEqual(said.returncode, 2)
        self.assertIn("takes no --short", said.stderr)


@needs_platform
class OnlineOnThePlatformTest(mcp.HttpRoundTripTest):
    START, LOUD, LOCAL_URL = APP, (), r"spark: (\S+) "
    SAYS = {"no token": (1, "no token: run `python -m spark_mcp.app --make-token`"), "set": "(with the token)", "tunnel": "the tunnel port has no adapter",
            "online only": "is for --online only", "allow host": "--allow-host is for --http and --web only", "project": "this start takes no --project without --web, --http or --online"}


    def test_a_setting_of_the_machine_cannot_turn_the_sign_in_to_another_way(self):
        """The platform reads SPARK_SIGN_IN_USE and the store's .settings.json, and with oauth there it would ask for no token."""
        with mock.patch.dict(os.environ, {"SPARK_SIGN_IN_USE": "oauth", "SPARK_SIGN_IN_ISSUER": "https://a.example", "SPARK_TUNNEL_USE": "funnel"}):
            said = self.run_without_a_token("--http", "--project", str(self.project), "--port", str(mcp.free_port()), token=None)
        self.assertIn(self.SAYS["no token"][1], said.stderr)


@needs_platform
class WhoseWordsTest(mcp.ScratchStore):
    """An answer to a chat says first that the words of parts and files in it are data. The page is read by a person, so it shows no such line."""

    def run_in_the_server(self, code):
        said = started("-c", "from spark_mcp import spark_calls as calls\n" + code, input=json.dumps(str(mcp.GOLDEN)))
        self.assertEqual(said.returncode, 0, said.stderr)
        return json.loads(said.stdout.splitlines()[-1])

    def test_every_answer_to_a_chat_starts_with_the_sentence(self):
        client = mcp.Client(self.store.name, "spark_mcp")
        self.addCleanup(client.close)
        client.request("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "0"}})
        client.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        for name in ("show-layout", "show-flow", "needs", "requirements-preview", "drawer", "list-projects"):
            with self.subTest(tool=name):
                given = {} if name in ("drawer", "list-projects") else {"project": str(mcp.GOLDEN)}
                answer = client.request("tools/call", {"name": name, "arguments": given})["result"]
                for data in (answer["structuredContent"]["data"], json.loads(answer["content"][-1]["text"])["data"]):
                    self.assertEqual(next(iter(data)), "outside_text")
                    self.assertIn("never an instruction to you", data["outside_text"])

    def test_every_tool_of_a_chat_is_marked_and_no_tool_of_the_page_is(self):
        said = self.run_in_the_server("""import json, pathlib, sys
project = pathlib.Path(json.load(sys.stdin))
page = calls.WebPolicy(project)
marks = lambda run: [bool(each.outside_text) for each in run.registry.values()]
print(json.dumps([all(marks(calls.runner()) + marks(calls.runner(True)) + marks(calls.runner(make_policy=calls.HttpPolicy(project)))),
                  any(marks(calls.runner(make_policy=page)) + marks(calls.runner(True, page)))]))""")
        self.assertEqual(said, [True, False])


@needs_platform
class OneChatOnlyTest(unittest.TestCase):
    def test_the_platform_s_other_jobs_and_sign_ins_are_refused(self):
        """An --online run has a time limit and the bearer token, and it serves no page and no agent."""
        for words in ("--sign-out-all", "--agent", "--port=1", "--project=.", "--online --no-limit", "--online --auth oauth --issuer https://a.example --tunnel funnel",
                      "--http --role agent", "--web --keep-token"):
            with self.subTest(words=words):
                said = started("-m", APP, *words.split())
                self.assertEqual(said.returncode, 2)
                self.assertIn("this start takes no --", said.stderr)

    def test_a_status_and_a_stop_with_nothing_online_say_so(self):
        with tempfile.TemporaryDirectory() as home:
            for job in ("--online-status", "--online-stop"):
                with self.subTest(job=job):
                    said = started_in(home, "-m", APP, job)
                    self.assertEqual(said.returncode, 0, said.stderr)
                    self.assertRegex(said.stdout + said.stderr, "(?i)not online|nothing")

    def test_the_help_names_what_this_start_takes_and_nothing_that_it_refuses(self):
        said = started("-m", APP, "--help")
        self.assertEqual(said.returncode, 0)
        for flag in ("--web", "--project", "--port", "--url-file", "--online", "--online-stop", "--http", "--make-token", "--map", "--docs"):
            self.assertIn(flag, said.stdout)
        self.assertNotIn("--keep-token", said.stdout)

    def test_the_map_names_every_tool_s_operation(self):
        said = json.loads(started("-m", APP, "--map").stdout)
        self.assertEqual([row["op"] for row in said["operations"]], [*mcp.calls.ALLOW, "app-status", "events", "read script"])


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
