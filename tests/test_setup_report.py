"""P1326 #1904: the setup report names the MicroPython build that the project's board names, never the S3 default.

The list is the real data/tools.json; a test makes the XIAO build missing or present through the project's own
.spark/tools.json (a `path` entry whose `exe` is a missing name or a real file), so no module constant is patched.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.records import setup_report  # noqa: E402

S3 = "micropython-esp32s3"
XIAO = "micropython-xiao-esp32c6"


def project_of(board, tools=None, requirements=None):
    """A temporary project: requirements.json naming `board` (or the text `requirements`), a tools list when given."""
    project = Path(tempfile.mkdtemp())
    if requirements is not None:
        (project / "requirements.json").write_text(requirements)
    elif board:
        (project / "requirements.json").write_text(json.dumps({"board": board}))
    if tools is not None:
        (project / ".spark").mkdir()
        (project / ".spark" / "tools.json").write_text(json.dumps(tools))
    return project


def absent(name):
    """A tools list entry for `name` that is not on this machine, whatever the person has downloaded."""
    return {name: {"kind": "path", "exe": "p1326-no-such-program"}}


def present(name):
    """A tools list entry for `name` that is here: a real file stands in for the download."""
    return {name: {"kind": "path", "exe": sys.executable}}


def rows_of(project, label="firmware-image"):
    nowhere = Path(tempfile.mkdtemp()) / "none.json"
    return [(state, text) for state, name, text in setup_report.status(project, nowhere) if name == label]


def names_to_install(project):
    return setup_report.to_install(project, Path(tempfile.mkdtemp()) / "none.json")


class SetupBoardImageTest(unittest.TestCase):

    def test_a_c6_project_s_row_and_install_list_name_the_c6_build(self):
        project = project_of("xiao-esp32-c6", absent(XIAO))
        (state, text), = rows_of(project)
        self.assertEqual(state, "missing")
        self.assertIn(XIAO, text)
        self.assertNotIn(S3, text)
        self.assertIn(XIAO, names_to_install(project))
        self.assertNotIn(S3, names_to_install(project))

    def test_the_c6_row_is_ok_once_its_build_is_here(self):
        (state, text), = rows_of(project_of("xiao-esp32-c6", present(XIAO)))
        self.assertEqual(state, "ok")
        self.assertIn(XIAO, text)
        self.assertNotIn(S3, text)

    def test_a_board_whose_build_no_entry_holds_is_a_missing_row_with_the_build_s_name(self):
        project = project_of("xiao-esp32-c6", {XIAO: {"micropython_port": "ELSEWHERE"}})
        (state, text), = rows_of(project)
        self.assertEqual(state, "missing")
        self.assertIn("SEEED_XIAO_ESP32C6", text)
        self.assertNotIn(S3, text)
        self.assertNotIn(S3, names_to_install(project))
        self.assertNotIn(XIAO, names_to_install(project))

    def test_a_project_with_no_board_keeps_the_default_build(self):
        (state, text), = rows_of(project_of(None))
        self.assertIn(S3, text)
        self.assertIn(S3, rows_of(None)[0][1])

    def test_an_s3_board_keeps_the_role_s_own_row_text(self):
        # the S3 is the role's default: its row reads as it did, "firmware-image (micropython-esp32s3)"
        (state, text), = rows_of(project_of("firebeetle2-esp32s3", absent(S3)))
        self.assertTrue(text.startswith("firmware-image (micropython-esp32s3) is not installed"), text)

    def test_a_c6_project_with_the_s3_turned_off_names_the_c6_build_not_the_s3(self):
        project = project_of("xiao-esp32-c6", {S3: {"on": False}, **absent(XIAO)})
        (state, text), = rows_of(project)
        self.assertEqual(state, "missing")
        self.assertIn(XIAO, text)
        self.assertNotIn(S3, text)
        self.assertIn(XIAO, names_to_install(project))

    def test_a_c6_project_with_the_c6_build_turned_off_is_an_off_row_naming_it(self):
        project = project_of("xiao-esp32-c6", {XIAO: {"on": False}})
        (state, text), = rows_of(project)
        self.assertEqual(state, "off")
        self.assertIn(XIAO, text)
        self.assertNotIn(S3, text)
        self.assertNotIn(XIAO, names_to_install(project))

    def test_a_requirements_file_that_cannot_be_read_is_a_missing_row_with_its_sentence(self):
        project = project_of(None, requirements="{not json")
        (state, text), = rows_of(project)
        self.assertEqual(state, "missing")
        self.assertIn("cannot be read, so its board's MicroPython build is not known", text)
        self.assertNotIn(S3, names_to_install(project))


class SetupBoardImageCliTest(unittest.TestCase):
    """The card's words: a C6 project's report names the C6 image. A child process, an empty store, the real list."""

    def status_of(self, project):
        env = dict(os.environ, SPARK_HOME=tempfile.mkdtemp())
        return subprocess.run([sys.executable, str(ROOT / "scripts" / "tools.py"), "--status", "--project", str(project)],
                              capture_output=True, text=True, env=env, timeout=120)

    def test_the_real_list_names_the_c6_build_in_the_row_and_the_install_line(self):
        done = self.status_of(project_of("xiao-esp32-c6"))
        row = [line for line in done.stdout.splitlines() if "firmware-image" in line]
        self.assertEqual(len(row), 1, done.stdout)
        self.assertIn(XIAO, row[0])
        self.assertNotIn(S3, done.stdout)
        self.assertEqual(done.returncode, 2)

    def test_a_requirements_file_that_cannot_be_read_exits_2_with_no_traceback(self):
        done = self.status_of(project_of(None, requirements="{not json"))
        self.assertEqual(done.returncode, 2)
        self.assertNotIn("Traceback", done.stderr)
        self.assertIn("cannot be read, so its board's MicroPython build is not known", done.stdout)


if __name__ == "__main__":
    unittest.main()
