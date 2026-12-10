"""
Proof that `Brief.from_project` reads `.spark/project.json` on each call: the default for a missing file, a non-file, bad JSON or a non-object; an unreadable file raises OSError.

    python3 -m unittest tests.test_brief
"""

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

from spark.records.brief import Brief, has_brief  # noqa: E402


def brief_of(text):
    """The Brief of a project folder whose project.json holds this text (None: no file)."""
    folder = Path(tempfile.mkdtemp())
    if text is not None:
        (folder / ".spark").mkdir()
        (folder / ".spark" / "project.json").write_text(text)
    return Brief.from_project(folder)


class BriefTest(unittest.TestCase):
    def test_every_field_is_read(self):
        brief = brief_of('{"goal": "a bin that opens when waved at", "must": ["A", "B"], "prefer": ["Seeed"], "sellers": ["GME", "Hadex"]}')
        self.assertEqual(brief.goal, "a bin that opens when waved at")
        self.assertEqual(brief.must, ("A", "B"))
        self.assertEqual(brief.prefer, ("seeed",))
        self.assertEqual(brief.sellers, ("gme", "hadex"))

    def test_no_project_a_missing_file_and_bad_json_read_as_empty(self):
        for brief in (Brief.from_project(None), brief_of(None), brief_of("{not json"), brief_of("[1]")):
            self.assertEqual((brief.goal, brief.must, brief.prefer, brief.sellers), (None, (), None, None))

    def test_a_goal_that_is_not_a_text_reads_as_none(self):
        for text in ('{"goal": null}', '{"goal": 3}', '{"goal": ["a"]}', '{}'):
            self.assertIsNone(brief_of(text).goal, text)

    def test_a_file_that_gives_no_brief_has_a_problem_code_and_no_file_has_none(self):
        self.assertEqual([brief_of(text).problem for text in (None, '{"must": []}', '{}', "{not json", "[1]", '{"must": "A"}', '{"must": null}')],
                         [None, None, None, "bad-json", "not-object", "must-not-list", "must-not-list"])
        self.assertIsNone(Brief.from_project(None).problem)
        folder = Path(tempfile.mkdtemp())
        (folder / ".spark" / "project.json").mkdir(parents=True)
        self.assertIsNone(Brief.from_project(folder).problem)

    def test_read_gives_the_brief_and_why_it_cannot_be_read(self):
        """P1142: `Brief.read` is (the brief, None), (the empty brief, the problem word) or (the empty brief, the error's text)."""
        folder = Path(tempfile.mkdtemp())
        (folder / ".spark").mkdir()
        brief_file = folder / ".spark" / "project.json"
        brief_file.write_text('{"goal": "a lamp"}')
        self.assertEqual(Brief.read(folder), (Brief(goal="a lamp"), None))
        brief_file.write_text("{not json")
        self.assertEqual(Brief.read(folder), (Brief(problem="bad-json"), "bad-json"))
        if os.geteuid() != 0:  # root reads any file
            brief_file.chmod(0)
            try:
                brief, why = Brief.read(folder)
            finally:
                brief_file.chmod(0o600)
            self.assertEqual(brief, Brief())
            self.assertIn("Permission denied", why)

    def test_has_goal_is_true_for_a_text_with_a_character_other_than_white_space(self):
        """P1142: the idea's rule for a goal."""
        self.assertEqual([Brief(goal=goal).has_goal for goal in (None, "", "  ", "\n", "a lamp", " a lamp ")],
                         [False, False, False, False, True, True])

    def test_a_wrong_must_leaves_prefer_and_sellers_as_they_were_read(self):
        brief = brief_of('{"must": "A", "prefer": ["Seeed"], "sellers": ["GME"]}')
        self.assertEqual((brief.must, brief.prefer, brief.sellers), ((), ("seeed",), ("gme",)))

    def test_a_must_that_is_not_a_list_reads_as_empty(self):
        for text in ('{"must": "A"}', '{"must": 3}', '{"must": {"a": "b"}}', '{"must": null}'):
            self.assertEqual(brief_of(text).must, ())

    def test_a_non_string_inside_must_is_dropped(self):
        self.assertEqual(brief_of('{"must": ["A", 3, null, ["B"], "C"]}').must, ("A", "C"))

    def test_prefer_and_sellers_need_a_non_empty_list_of_strings(self):
        for text in ('{"prefer": []}', '{"prefer": "x"}', '{"prefer": ["x", 1]}', '{"sellers": [2]}'):
            brief = brief_of(text)
            self.assertEqual((brief.prefer, brief.sellers), (None, None))

    @unittest.skipIf(os.geteuid() == 0, "root reads any file")
    def test_an_unreadable_file_raises_oserror(self):
        folder = Path(tempfile.mkdtemp())
        (folder / ".spark").mkdir()
        path = folder / ".spark" / "project.json"
        path.write_text("{}")
        path.chmod(0)
        self.addCleanup(path.chmod, 0o600)
        with self.assertRaises(OSError):
            Brief.from_project(folder)

    def test_a_fifo_is_no_file_and_is_not_read(self):
        folder = Path(tempfile.mkdtemp())
        (folder / ".spark").mkdir()
        os.mkfifo(folder / ".spark" / "project.json")
        code = ("import sys; sys.path.insert(0, %r); from spark.records.brief import Brief; "
                "print(Brief.from_project(%r).must)" % (str(ROOT / "scripts"), str(folder)))
        try:
            done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=10)
        except subprocess.TimeoutExpired:
            self.fail("T1: reading a fifo blocked")
        self.assertEqual(done.stdout.strip(), "()")


class HasBriefTest(unittest.TestCase):
    """P1842: whether a project folder holds its brief, the one check of the `--web` gate."""

    def test_a_file_is_a_brief_and_nothing_else_is(self):
        folder = Path(tempfile.mkdtemp())
        self.assertFalse(has_brief(folder))
        (folder / ".spark" / "project.json").mkdir(parents=True)  # a directory of that name
        self.assertFalse(has_brief(folder))
        other = Path(tempfile.mkdtemp())
        (other / ".spark").mkdir()
        (other / ".spark" / "project.json").write_text("{}")
        self.assertTrue(has_brief(other))

    def test_a_spark_folder_that_is_a_link_holds_no_brief(self):
        real, folder = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        (real / "project.json").write_text("{}")
        (folder / ".spark").symlink_to(real)
        self.assertFalse(has_brief(folder))

    def test_a_project_json_that_is_a_link_is_no_brief(self):
        real, folder = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        (real / "x.json").write_text("{}")
        (folder / ".spark").mkdir()
        (folder / ".spark" / "project.json").symlink_to(real / "x.json")
        self.assertFalse(has_brief(folder))


if __name__ == "__main__":
    unittest.main()
