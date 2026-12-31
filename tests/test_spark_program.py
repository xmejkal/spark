#!/usr/bin/env python3
"""Spark as one program with its own window (`servers/desktop`): the start that the platform packs, the tools of a window that begins with no project, and the
line that tells the page of a change. The window's part needs the whole platform-base package, and skips without it."""

import ast
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit
import test_mcp_server as mcp  # noqa: E402
from spark.records.child_python import child_python  # noqa: E402
from test_mcp_app import needs_platform  # noqa: E402

ROOT = mcp.ROOT
PROGRAM = ROOT / "servers" / "desktop" / "spark_program.py"
PACKED = json.loads((ROOT / "desktop.json").read_text())


def imported(path):
    """The first names of the modules that a file imports, in a function too."""
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            yield from (name.name.split(".")[0] for name in node.names)
        elif isinstance(node, ast.ImportFrom) and not node.level:
            yield node.module.split(".")[0]


class WhatIsPackedTest(unittest.TestCase):
    def test_the_program_has_the_platform_that_spark_s_copy_is_pinned_to(self):
        pin = json.loads((ROOT / "tools" / "platform_copy.json").read_text())["commit"]
        self.assertEqual(re.findall(r"platform-base(?:\[\w+\])? @ git\+https://github\.com/xmejkal/platform-base@(\w+)", (ROOT / "requirements.txt").read_text()), [pin])

    def test_the_packages_are_the_ones_of_the_chat_s_server(self):
        """esptool and mpremote stay out: `sys.executable` of a packed program is no Python that runs `-c`."""
        pins = lambda text: set(re.findall(r"^([\w-]+==[\d.]+)$", text, re.M))  # noqa: E731
        server = pins((ROOT / "servers" / "mcp" / "requirements.txt").read_text())
        self.assertEqual(pins((ROOT / "requirements.txt").read_text()), {pin for pin in server if not pin.startswith(("esptool", "mpremote"))})

    def test_each_packed_place_is_in_the_repository(self):
        self.assertEqual([place for place in PACKED["files"] if not (ROOT / place).exists()], [])

    @needs_platform
    def test_the_start_names_each_module_that_only_spark_s_files_import(self):
        """PyInstaller reads the start's imports alone: a module that it does not find there is missing in the program, and only when a person's click needs it."""
        ours = [path for top in ("scripts", "servers/mcp") for path in (ROOT / top).rglob("*.py")]
        own = {path.stem for path in ours} | {path.name for top in ("scripts", "servers/mcp") for path in (ROOT / top).iterdir() if path.is_dir()}
        wanted = {name for path in ours if "stand_in" not in path.parts for name in imported(path)} - own
        run = subprocess.run([str(mcp.VENV_PYTHON), "-c", "import sys; from platform_base.server import command; print(*{name.split('.')[0] for name in sys.modules})"],
                             capture_output=True, text=True, timeout=60, check=True)
        found = set(run.stdout.split()) | set(sys.builtin_module_names) | set(imported(PROGRAM)) | {"msvcrt"}  # msvcrt: Windows alone
        self.assertEqual(sorted(wanted - found), [])


class ChildPythonTest(unittest.TestCase):
    def test_a_packed_program_starts_itself_for_a_child(self):
        self.assertEqual(child_python(), [sys.executable, "-I", "-B"])
        self.assertEqual(child_python(packed=True), [sys.executable, "-m", "spark_program", "--python"])


@needs_platform
class TheStartAsAPythonTest(unittest.TestCase):
    def folders(self, shell):
        """`program_folders()` with a shell whose text is `shell`, on the PATH of a double-click."""
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder, "shell")
            file.write_text("#!/bin/sh\n" + shell)
            file.chmod(0o755)
            done = subprocess.run([str(mcp.VENV_PYTHON), "-c", "import sys; sys.path.insert(0, %r); import spark_program as start; start.SHELL_SECONDS = 1; print(start.program_folders())"
                                   % str(PROGRAM.parent)], env={"PATH": "/usr/bin", "HOME": "/h", "SHELL": str(file)}, capture_output=True, text=True, timeout=60)
        return done.stdout.strip().split(":")

    def test_the_window_finds_the_programs_of_the_person_s_terminal(self):
        rest = ["/usr/bin", "/opt/homebrew/bin", "/usr/local/bin", "/h/.bun/bin", "/h/.local/bin"]
        self.assertEqual(self.folders('echo welcome\nPATH=/h/node/bin:/bin\nshift\neval "$1"\n'), ["/h/node/bin", "/bin", *rest])
        self.assertEqual(self.folders("exec sleep 20\n"), rest)

    def ran(self, *words):
        return subprocess.run([str(mcp.VENV_PYTHON), str(PROGRAM), "--python", *words], input="typed", capture_output=True, text=True, timeout=60)

    def test_it_runs_a_file_and_a_text_as_python_does(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder, "child.py")
            file.write_text("import sys\nprint(__name__, sys.argv[1:], sys.stdin.read())\nsys.exit(3)\n")
            done = self.ran(str(file), "a", "b")
        self.assertEqual((done.stdout, done.returncode), ("__main__ ['a', 'b'] typed\n", 3), done.stderr)
        broken = self.ran("-c", "import no_such_module")
        self.assertEqual((broken.returncode, broken.stderr.splitlines()[-1]), (1, "ModuleNotFoundError: No module named 'no_such_module'"))
        self.assertEqual(self.ran("-c", "import sys; print(sys.argv, sys.stdin.read())", "a").stdout, "['-c', 'a'] typed\n")


@needs_platform
class WindowTest(unittest.TestCase):
    """The program as the window starts it, on a scratch store with one project."""

    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.project = Path(home.name).resolve() / "lamp"
        shutil.copytree(ROOT / "tests" / "data" / "breadboard" / "button-light", self.project)
        self.store = Path(home.name) / "store"
        self.store.mkdir()
        (self.store / "projects.json").write_text(json.dumps({"lamp": str(self.project), "gone": str(self.project / "gone")}))
        self.server = subprocess.Popen([str(mcp.VENV_PYTHON), str(PROGRAM), "--web", "--window"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                                       env=dict(os.environ, SPARK_HOME=str(self.store)))
        self.addCleanup(self.stop)
        self.address, self.token = self.server.stdout.readline().strip().split("/#")

    def stop(self):
        self.server.stdin.close()  # the window closed
        try:
            self.server.wait(10)
        except subprocess.TimeoutExpired:
            self.server.send_signal(signal.SIGKILL)
            self.server.wait()
        self.server.stdout.close()

    def opened(self, message, **headers):
        return urllib.request.urlopen(urllib.request.Request(self.address + "/mcp", json.dumps(dict(message, jsonrpc="2.0", id=1)).encode(), {
            "Authorization": "Bearer " + self.token, "Content-Type": "application/json", "Accept": "application/json, text/event-stream", **headers}), timeout=20)

    def ask(self, method, **params):
        with self.opened({"method": method, "params": params}) as answer:
            text = answer.read().decode()
        return json.loads(text[text.index("{"):])["result"]

    def call(self, name, /, **given):
        return self.ask("tools/call", name=name, arguments=given)["structuredContent"]

    def names(self):
        return {tool["name"] for tool in self.ask("tools/list")["tools"]}

    def test_it_starts_on_the_list_and_a_picked_project_brings_its_own_tools(self):
        self.assertEqual(self.names(), {"list-projects", "open-project"})
        self.assertEqual([row["name"] for row in self.call("list-projects")["data"]["projects"]], ["lamp"])
        self.assertEqual(self.call("open-project", name="lamp")["data"], {"opened": "lamp"})
        self.assertLessEqual({"show-flow", "build-board", "show-layout", "open-project"}, self.names())
        self.assertTrue(self.call("show-flow")["data"]["phases"])
        self.call("open-project")
        self.assertEqual(self.names(), {"list-projects", "open-project"})

    def test_a_project_that_is_not_listed_or_gone_is_not_opened(self):
        for name in ("other", "gone", str(self.project)):
            with self.subTest(name=name):
                said = self.call("open-project", name=name)
                self.assertEqual((said["status"], said["data"]["opened"]), ("could-not-run", None))
                self.assertIn("no project of the list has the name %r" % name, json.dumps(said["unchecked"], ensure_ascii=False))
        self.assertEqual(self.names(), {"list-projects", "open-project"})

    def test_the_page_hears_when_a_file_of_the_project_changes(self):
        self.call("open-project", name="lamp")
        with self.opened({"method": "events/stream", "params": {"name": "app.changed", "cursor": None, "_meta": {
                "io.modelcontextprotocol/protocolVersion": "2026-07-28", "io.modelcontextprotocol/clientCapabilities": {"extensions": {"io.modelcontextprotocol/events": {}}}}}},
                **{"MCP-Protocol-Version": "2026-07-28", "Mcp-Method": "events/stream", "Mcp-Name": "app.changed"}) as line:
            told = (json.loads(row[6:]) for row in line if row.startswith(b"data: "))
            self.assertEqual(next(told)["method"], "notifications/events/active")
            (self.project / "from-outside.txt").write_text("a chat wrote this")
            self.assertEqual(next(told)["method"], "notifications/events/event")
            (self.store / "drawer").mkdir()  # what the person owns shows on the home too
            self.assertEqual(next(told)["method"], "notifications/events/event")

    def test_a_read_of_the_home_changes_no_file_so_the_page_does_not_ask_for_ever(self):
        self.call("open-project", name="lamp")
        seen = lambda: {path: path.stat().st_mtime_ns for path in self.project.rglob("*")}  # noqa: E731
        before = seen()
        self.call("show-flow")
        self.assertEqual(seen(), before)


if __name__ == "__main__":
    unittest.main()
