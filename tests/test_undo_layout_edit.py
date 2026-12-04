"""
P1485 (undo and redo of kept layout edits): edit-layout keeps a history in `.spark/layout-edits.json`, and `undo-layout-edit` and
`redo-layout-edit` (`layout.py undo`, `layout.py redo`) step through it, on a temp copy of button-light.

    python3 -m unittest tests.test_undo_layout_edit
"""

import hashlib
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from test_edit_layout import STEP_6, copied, pins, record, run_cli, shas  # noqa: E402

LED = ["--part", "LedRed5mm", "--pin", "A", "--hole"]
MOVE_A, MOVE_B = LED + ["19b.f"], LED + ["55b.f"]
JOIN_6 = ["--join", *STEP_6, "--holes", "20b.j", "32t.c"]


def edit(project, *argv):
    return run_cli(["edit", "--project", str(project), *argv])


def text_of(project):
    return (project / ".spark" / "layout-edits.json").read_text()


class TheHistoryIsKeptTest(unittest.TestCase):
    def test_a_kept_edit_is_one_to_undo_and_the_file_keeps_schema_1(self):
        project = copied()
        code, envelope = edit(project, *MOVE_A)
        self.assertEqual(code, 0)
        self.assertEqual(envelope["data"]["history"], {"last": "Last kept: LedRed5mm, pin A, in hole 19b.f, not turned", "undo": 1, "redo": 0})
        self.assertEqual(record(project)["schema"], 1)
        self.assertEqual(record(project)["history"]["breadboard"]["past"],
                         [{"label": {"part": "LedRed5mm", "pin": "A", "hole": "19b.f", "turn": 0}, "state": {"parts": []}}])

    def test_two_kept_edits_are_two_rows_and_a_join_edit_is_one_too(self):
        project = copied()
        edit(project, *MOVE_A)
        edit(project, *MOVE_B)
        code, envelope = edit(project, *JOIN_6)
        self.assertEqual((code, envelope["data"]["history"]["undo"]), (0, 3))
        past = record(project)["history"]["breadboard"]["past"]
        self.assertEqual(past[1]["state"]["parts"][0]["hole"], "19b.f")
        self.assertEqual(past[2]["state"]["parts"][0]["hole"], "55b.f")
        self.assertNotIn("joins", past[2]["state"])
        self.assertEqual(past[2]["label"]["join"], STEP_6)

    def test_clear_is_one_row_that_holds_what_it_cleared(self):
        project = copied()
        edit(project, *MOVE_A)
        code, envelope = edit(project, "--clear")
        self.assertEqual((code, envelope["data"]["history"]["undo"]), (0, 2))
        self.assertEqual(record(project)["history"]["breadboard"]["past"][1]["state"]["parts"][0]["hole"], "19b.f")
        self.assertEqual(record(project)["history"]["breadboard"]["past"][1]["label"], {"clear": True})

    def test_a_clear_that_changes_nothing_and_the_same_move_again_are_no_row(self):
        project = copied()
        edit(project, "--clear")
        self.assertFalse((project / ".spark" / "layout-edits.json").exists() and "history" in record(project))
        edit(project, *MOVE_A)
        code, envelope = edit(project, *MOVE_A)
        self.assertEqual((code, envelope["data"]["history"]["undo"]), (0, 1))

    def test_a_dry_run_and_a_refused_edit_write_nothing(self):
        project = copied()
        edit(project, *MOVE_A)
        before = shas(project)
        code, envelope = edit(project, *MOVE_B, "--dry-run")
        self.assertEqual((code, envelope["data"]["history"]["undo"]), (0, 1))
        code, envelope = edit(project, *LED, "99z.z")
        self.assertEqual((code, envelope["data"]["history"]["undo"]), (1, 1))
        self.assertEqual(shas(project), before)

    def test_adding_a_surface_keeps_the_history(self):
        from spark.layout.layout_edits import read_layout_edits
        project = copied()
        edit(project, *MOVE_A)
        held = read_layout_edits(project, None)
        self.assertEqual(held.with_surface("perfboard", "perfboard", "dfrobot-fit0193").history, held.history)
        self.assertEqual(held.history.counts("breadboard")["undo"], 1)
        self.assertEqual(hashlib.sha256(text_of(project).encode()).hexdigest(), hashlib.sha256(held.text().encode()).hexdigest())
        self.assertIn("history", json.loads(held.with_surface("perfboard", "perfboard", "x").text()))

    def test_show_layout_carries_the_history_block(self):
        project = copied()
        _, shown = run_cli(["show", "--project", str(project)])
        self.assertEqual(shown["data"]["history"], {"last": None, "undo": 0, "redo": 0})
        edit(project, *MOVE_A)
        _, shown = run_cli(["show", "--project", str(project)])
        self.assertEqual(shown["data"]["history"]["undo"], 1)
        self.assertEqual(pins(shown["data"], "LedRed5mm")["A"], "19b.f")


if __name__ == "__main__":
    unittest.main()
