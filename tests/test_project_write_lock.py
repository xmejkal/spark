"""
P1724 (#2456): one write lock per project across processes. `ProjectWriteLock` is a flock on the project folder; the core run takes it for a
run that writes a project it names, so the CLI, stdio, `--http` and `--web` refuse a second writer with `write_running`. Real processes.

    python3 -m unittest tests.test_project_write_lock
"""

import contextlib
import errno
import io
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "servers" / "mcp"))

import breadboard  # noqa: E402
from spark.core.cli import DEFAULT_RUN, run_operation  # noqa: E402
from spark.core.codes import WRITE_RUNNING  # noqa: E402
from spark.core.follow_up import FollowUp  # noqa: E402
from spark.core.operation import COMMON_ARGUMENTS, READS, WRITES, Operation  # noqa: E402
from spark.core import project_lock  # noqa: E402
from spark.core.project_lock import ProjectWriteLock  # noqa: E402
from spark.core.result import OperationResult  # noqa: E402
from spark.flow.now_follow_up import FlowFollowUp  # noqa: E402

GOLDEN = ROOT / "tests" / "data" / "breadboard" / "button-light-xiao"
HOLDER = ("import sys; from spark.core.project_lock import ProjectWriteLock as L; l = L(sys.argv[1]); assert l.take(); "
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


class Unsure(Writer):
    """An Operation whose `effects_of` raises."""

    name = "fake-unsure"

    def effects_of(self, values):
        raise RuntimeError("no effects")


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
    def test_a_second_process_is_refused_until_the_first_ends(self):
        proc = self.child()
        self.assertFalse(ProjectWriteLock(self.project).take())
        proc.stdin.close()
        proc.wait()
        lock = ProjectWriteLock(self.project)
        self.assertTrue(lock.take())
        lock.release()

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
        from spark_mcp import calls
        self.child()
        self.assertFalse(calls.WebPolicy(str(self.project)).slot.take())


class CoreRunTest(Held):
    def test_a_writing_run_in_the_holding_thread_passes_through_and_keeps_the_lock(self):
        lock = ProjectWriteLock(self.project)
        self.assertTrue(lock.take())
        self.addCleanup(lock.release)
        self.run_of(Writer())
        self.assertEqual(Writer.ran, [str(self.project)])
        taken = []
        thread = threading.Thread(target=lambda: taken.append(ProjectWriteLock(self.project).take()))
        thread.start()
        thread.join()
        self.assertEqual(taken, [False])

    def test_a_writing_run_that_took_the_lock_gives_it_back(self):
        self.run_of(Writer())
        lock = ProjectWriteLock(self.project)
        self.assertTrue(lock.take())
        lock.release()

    def test_a_writing_run_is_refused_write_running_while_another_process_holds_it(self):
        self.child()
        result = self.run_of(Writer())
        self.assertEqual(([finding.code for finding in result.findings], Writer.ran), ([WRITE_RUNNING], []))

    def test_an_effects_of_that_raises_is_the_runs_crash_and_takes_no_lock(self):
        result = self.run_of(Unsure())
        self.assertEqual(([finding.code for finding in result.findings], Writer.ran), (["crash"], []))

    def test_a_read_runs_while_another_process_holds_it(self):
        self.child()
        self.run_of(Reader())
        self.assertEqual(Reader.ran, [str(self.project)])

    def test_a_project_with_no_spark_folder_is_held_and_gets_none(self):
        self.assertFalse((self.project / ".spark").exists())
        lock = ProjectWriteLock(self.project)
        self.assertTrue(lock.take())
        self.addCleanup(lock.release)
        taken = []
        thread = threading.Thread(target=lambda: taken.append(ProjectWriteLock(self.project).take()))
        thread.start()
        thread.join()
        self.assertEqual((taken, (self.project / ".spark").exists()), ([False], False))

    def test_a_child_holds_a_project_with_no_spark_folder(self):
        self.child()
        self.assertFalse(ProjectWriteLock(self.project).take())

    def test_a_missing_project_runs_and_makes_no_folder(self):
        gone = Path(self.temp.name) / "new"
        run_operation(Writer(), {"project": str(gone)}, None, lambda effects, reporter: None)
        self.assertEqual((Writer.ran, gone.exists()), ([str(gone)], False))


class LockProbe(FollowUp):
    """A fake Strategy: its refresh asks, from another thread, whether the project's lock can be taken (P1909)."""

    refreshes = "page.html"

    def __init__(self, project):
        self.project, self.taken = project, []

    def refresh(self, project, result):
        def ask():
            lock = ProjectWriteLock(self.project)
            self.taken.append(lock.take())
            lock.release()
        thread = threading.Thread(target=ask)
        thread.start()
        thread.join()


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

    def test_the_follow_up_of_a_writing_run_runs_while_it_holds_the_lock(self):
        probe = LockProbe(self.project)
        run_operation(Writer(), {"project": str(self.project)}, None, lambda effects, reporter: None,
                      DEFAULT_RUN._replace(follow_up=probe))
        self.assertEqual(probe.taken, [False])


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


class PermissionDeniedTest(Held):
    """P1802: a project folder the system will not open is the refusal `permission_denied`, never a PermissionError out of the run."""

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root opens any folder")
    def test_take_refuses_permission_denied_and_a_writing_run_answers_it(self):
        from spark.core.errors import SparkError
        self.project.chmod(0)
        self.addCleanup(self.project.chmod, 0o755)
        with self.assertRaises(SparkError) as caught:
            ProjectWriteLock(self.project).take()
        self.assertEqual(caught.exception.code, "permission_denied")
        result = self.run_of(Writer())
        self.assertEqual(([finding.code for finding in result.findings], Writer.ran), (["permission_denied"], []))
        self.assertTrue(result.diagnostics and "permission_denied" in result.diagnostics[0])

    def test_an_eperm_from_taking_the_lock_is_a_crash_in_the_envelope_with_its_traceback_on_stderr_is_P1829(self):
        error = PermissionError(errno.EPERM, "Operation not permitted", str(self.project))
        def refuse(*_, **__):
            raise error

        self.addCleanup(setattr, project_lock, "locked_file", project_lock.locked_file)
        project_lock.locked_file = refuse
        result = self.run_of(Writer())
        self.assertEqual(([finding.code for finding in result.findings], Writer.ran), (["crash"], []))
        self.assertTrue(any("Traceback (most recent call last)" in line for line in result.diagnostics), result.diagnostics)


if __name__ == "__main__":
    unittest.main()
