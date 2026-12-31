"""
P1724 (#2456): one write lock per project across processes. `ProjectWriteLock` is a flock on the project folder; the core run takes it for a
run that writes a project it names, so the CLI, stdio, `--http` and `--web` refuse a second writer with `write_running`. Real processes.

    python3 -m unittest tests.test_project_write_lock
"""

import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "servers" / "mcp"))

import breadboard  # noqa: E402
from platform_base.core.cli import DEFAULT_RUN, run_operation  # noqa: E402
from platform_base.core.codes import WRITE_RUNNING  # noqa: E402
from platform_base.core.operation import COMMON_ARGUMENTS, READS, WRITES, Operation  # noqa: E402
from platform_base.core.result import OperationResult  # noqa: E402
from spark.flow.now_follow_up import FlowFollowUp  # noqa: E402

GOLDEN = ROOT / "tests" / "data" / "breadboard" / "button-light-xiao"
HOLDER = ("import sys; from platform_base.core.project_lock import ProjectWriteLock as L; l = L(sys.argv[1]); assert l.take(); "
          "print('held', flush=True); sys.stdin.read()")


class Writer(Operation):
    """The fake writing Operation: it names its project and does nothing else."""

    name = "fake-writer"
    arguments = (COMMON_ARGUMENTS["project"],)
    effects = (WRITES,)
    ran = []

    def run(self, project, *, outside):
        self.ran.append(str(project))
        return OperationResult({}, [], [], [], [])

    def written_project(self, values):
        return Path(values["project"])


class Reader(Writer):
    name = "fake-reader"
    effects = (READS,)


def tree_of(folder):
    """Each file's bytes: the lock is the folder itself, so a refused run adds none."""
    return {path: path.read_bytes() for path in folder.rglob("*") if path.is_file()}


class Held(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.project = Path(self.temp.name) / "p"
        shutil.copytree(GOLDEN, self.project)
        Writer.ran, Reader.ran = [], []

    def child(self):
        """A process that holds the project's lock until the test ends."""
        proc = subprocess.Popen([sys.executable, "-c", HOLDER, str(self.project)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                                env={"PYTHONPATH": str(ROOT / "scripts")})
        self.addCleanup(proc.wait)
        self.addCleanup(proc.stdin.close)
        self.assertEqual(proc.stdout.readline().strip(), "held")
        return proc

    def run_of(self, operation):
        return run_operation(operation, {"project": str(self.project)}, None, lambda effects, reporter: None)


class TwoProcessesTest(Held):
    def build(self, *flags):
        return subprocess.run([sys.executable, str(ROOT / "scripts" / "check_spine.py"), str(self.project / "requirements.json"),
                               "--keep", str(self.project), *flags], capture_output=True, text=True, cwd=ROOT,
                              env=dict(os.environ, SPARK_HOME=self.temp.name + "/store"))

    def test_the_cli_refuses_a_build_while_another_process_writes_and_says_so_on_stderr(self):
        self.child()
        before = tree_of(self.project)
        json_run, plain_run = self.build("--json"), self.build()
        # check_spine's flat JSON line prints nothing for a result with no data; a refused run gets no follow-up (P1909), so the plain view prints nothing either
        self.assertEqual((json_run.returncode, json_run.stdout), (2, ""))
        self.assertEqual(plain_run.returncode, 2)
        self.assertNotIn("ok", plain_run.stdout.split())
        for run in (json_run, plain_run):
            self.assertIn("another run that is not read-only is still running on this project (write_running); fix: wait", run.stderr)
            self.assertIn("build-board: another run", run.stderr)
        self.assertEqual(tree_of(self.project), before)

    def test_the_web_slot_is_refused_across_processes(self):
        from spark_mcp import spark_calls as calls
        self.child()
        self.assertFalse(calls.WebPolicy(str(self.project)).slot.take())


class TheFollowUpHoldsTheLockTest(Held):
    """P1909: the follow-up of a run is inside the run's lock, and a refused run gets none."""

    def test_a_refused_run_leaves_page_html_as_it_was(self):
        page = self.project / "page.html"
        page.write_bytes(b"old page")
        self.child()
        with mock.patch.dict(os.environ, {"SPARK_HOME": self.temp.name + "/store"}):
            result = run_operation(Writer(), {"project": str(self.project)}, None, lambda effects, reporter: None,
                                   DEFAULT_RUN._replace(follow_up=FlowFollowUp()))
        self.assertEqual([finding.code for finding in result.findings], [WRITE_RUNNING])
        self.assertEqual(page.read_bytes(), b"old page")
        self.assertEqual(len(result.diagnostics), 1)
        self.assertFalse(result.notes)


class BreadboardHoldsTheLockOfTheSheetsFolderTest(Held):
    """P1909: breadboard.py holds the write lock of the sheet's folder."""

    def test_breadboard_py_is_refused_while_another_process_writes_the_sheets_folder(self):
        other = Path(self.temp.name) / "other"
        shutil.copytree(GOLDEN, other)
        self.child()
        before = (tree_of(self.project), tree_of(other))
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, {"SPARK_HOME": self.temp.name + "/store"}), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = breadboard.main([str(other / "requirements.json"), "--out", str(self.project / "breadboard.md")])
        self.assertEqual(code, 2, err.getvalue())
        self.assertIn("still running on this project", err.getvalue())
        self.assertIn("fix: wait", err.getvalue())
        self.assertEqual((tree_of(self.project), tree_of(other)), before)


if __name__ == "__main__":
    unittest.main()
