"""
P1608 (#2285): two sessions that edit one layout record at once lose no edit without a word. Each of edit-layout, undo-layout-edit,
redo-layout-edit and add-surface keeps the record's text as `read_edits` read it, and `edit_layout.save` refuses a write when the
file is not that text any more (`layout_record_changed`), writing nothing. A write's `.part` is one of its own (`part_name.part_of`), so
a second writer never removes the first's. Real files and real runs: the interleaving is a `kind_for` that runs between an
Operation's read and its save.

    python3 -m unittest tests.test_layout_write_lock
"""

import contextlib
import fcntl
import io
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import layout  # noqa: E402
from spark.core.cli import HelpText, run_cli as core_run_cli  # noqa: E402
from spark.layout import add_surface, edit_layout, kind_for as kind_for_module, undo_redo  # noqa: E402
from spark.layout.layout_codes import CODES, LAYOUT_RECORD_CHANGED  # noqa: E402
from spark.layout.layout_edits import LayoutEdits, LayoutRecordError  # noqa: E402
from spark.layout.show_layout import read_edits  # noqa: E402
from test_edit_layout import copied, record, run_cli  # noqa: E402

LED = ["--part", "LedRed5mm", "--pin", "A", "--hole"]
MOVE_A, MOVE_B = LED + ["19b.f"], LED + ["55b.f"]


def text_of(project):
    return (project / ".spark" / "layout-edits.json").read_text()


def run_between(operation_for, argv, between):
    """(exit code, envelope) of `layout.py <argv> --json` where `between()` runs after the run's read and before its save."""
    def kind_for(name):
        between()
        return kind_for_module.kind_for(name)

    out = io.StringIO()
    with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}), contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        code = core_run_cli(HelpText("layout.py", tool="layout"), operation_for(kind_for), argv + ["--json"], outside_builder=layout.build_bare_outside_world)
    return code, json.loads(out.getvalue())


class TheSaveTest(unittest.TestCase):
    def test_two_interleaved_writes_one_is_kept_and_one_refused_with_nothing_written(self):
        project = copied()
        a_read, b_read = read_edits(project), read_edits(project)  # A reads, B reads
        edit_layout.save(project, a_read.with_surface("perf", "perfboard", "x"))  # A writes
        kept = text_of(project)
        with self.assertRaises(LayoutRecordError) as refused:  # B writes
            edit_layout.save(project, b_read.with_surface("other", "perfboard", "y"))
        self.assertEqual(refused.exception.code, LAYOUT_RECORD_CHANGED)
        self.assertEqual(text_of(project), kept)
        self.assertEqual(sorted(record(project)["surfaces"]), ["perf"])
        self.assertEqual(sorted(found.name for found in (project / ".spark").iterdir()), ["layout-edits.json", "layout-edits.lock"])  # the lock file stays

    def test_a_save_that_read_after_the_other_save_is_kept(self):
        project = copied()
        edit_layout.save(project, read_edits(project).with_surface("perf", "perfboard", "x"))
        edit_layout.save(project, read_edits(project).with_surface("other", "perfboard", "y"))
        self.assertEqual(sorted(record(project)["surfaces"]), ["other", "perf"])

    def test_a_record_that_was_no_file_when_read_and_is_one_now_is_refused(self):
        project = copied()
        mine = read_edits(project)
        edit_layout.save(project, read_edits(project).with_surface("perf", "perfboard", "x"))
        with self.assertRaises(LayoutRecordError):
            edit_layout.save(project, mine.with_surface("other", "perfboard", "y"))

    def test_a_record_that_was_never_read_is_written_as_before(self):
        project = copied()
        edit_layout.save(project, read_edits(project).with_surface("perf", "perfboard", "x"))
        edit_layout.save(project, LayoutEdits({}))
        self.assertEqual(record(project)["surfaces"], {})

    def test_the_code_is_in_the_area_s_codes_with_its_fix(self):
        self.assertIn(LAYOUT_RECORD_CHANGED, CODES)
        self.assertEqual(LAYOUT_RECORD_CHANGED.fix, "another session changed the layout since this run read it; run it again")

    def test_add_surface_and_undo_reach_the_one_save(self):
        self.assertIs(add_surface.save, edit_layout.save)
        self.assertIs(undo_redo.save, edit_layout.save)


class TheLockTest(unittest.TestCase):
    def test_two_saves_released_together_give_one_written_and_one_refused_every_time(self):
        for attempt in range(50):
            project = copied()
            if attempt % 2:
                edit_layout.save(project, read_edits(project).with_surface("first", "perfboard", "x"))
            reads, gate, answers = [read_edits(project), read_edits(project)], threading.Barrier(2), []

            def save_one(edits, surface):
                gate.wait()
                try:
                    edit_layout.save(project, edits.with_surface(surface, "perfboard", "y"))
                    answers.append("written")
                except LayoutRecordError as refused:
                    answers.append(refused.code)

            threads = [threading.Thread(target=save_one, args=(reads[0], "a")), threading.Thread(target=save_one, args=(reads[1], "b"))]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            self.assertEqual(sorted(answers), ["layout_record_changed", "written"], attempt)
            self.assertEqual(len([one for one in record(project)["surfaces"] if one in ("a", "b")]), 1)

    def test_a_run_that_holds_the_lock_blocks_the_other_save(self):
        project = copied()
        edits = read_edits(project)
        (project / ".spark").mkdir(exist_ok=True)
        done = threading.Event()
        with open(project / ".spark" / "layout-edits.lock", "a") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            thread = threading.Thread(target=lambda: (edit_layout.save(project, edits.with_surface("a", "perfboard", "x")), done.set()))
            thread.start()
            time.sleep(0.3)
            self.assertFalse(done.is_set())
            self.assertFalse((project / ".spark" / "layout-edits.json").exists())
        thread.join(10)
        self.assertTrue(done.is_set())
        self.assertEqual(sorted(record(project)["surfaces"]), ["a"])


class TheOperationsTest(unittest.TestCase):
    def test_edit_layout_that_lost_the_race_is_refused_and_writes_nothing(self):
        project = copied()
        run_cli(["edit", "--project", str(project), *MOVE_A])
        theirs = text_of(project).replace("19b.f", "20b.f")

        code, envelope = run_between(lambda kind_for: edit_layout.EditLayout(kind_for), ["--project", str(project), *MOVE_B],
                                     lambda: (project / ".spark" / "layout-edits.json").write_text(theirs))
        self.assertEqual((code, envelope["unchecked"][0]["code"]), (2, "layout_record_changed"))
        self.assertEqual(text_of(project), theirs)

    def test_undo_layout_edit_that_lost_the_race_is_refused_and_writes_nothing(self):
        project = copied()
        run_cli(["edit", "--project", str(project), *MOVE_A])
        theirs = text_of(project) + " "

        code, envelope = run_between(lambda kind_for: undo_redo.UndoLayoutEdit(kind_for), ["--project", str(project)],
                                     lambda: (project / ".spark" / "layout-edits.json").write_text(theirs))
        self.assertEqual((code, envelope["unchecked"][0]["code"]), (2, "layout_record_changed"))
        self.assertEqual(text_of(project), theirs)


