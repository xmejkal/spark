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

import layout  # noqa: E402
from spark import operation_catalogue  # noqa: E402
from spark.core import renderers  # noqa: E402
from spark.layout.layout_edits import EditHistory  # noqa: E402
from spark.layout.undo_redo import RedoLayoutEdit, UndoLayoutEdit  # noqa: E402
from test_perfboard_kind import project_with_a_perfboard  # noqa: E402
from test_edit_layout import STEP_6, copied, pins, record, run_cli, shas  # noqa: E402

LED = ["--part", "LedRed5mm", "--pin", "A", "--hole"]
MOVE_A, MOVE_B = LED + ["19b.f"], LED + ["55b.f"]
JOIN_6 = ["--join", *STEP_6, "--holes", "20b.j", "32t.c"]


def edit(project, *argv):
    return run_cli(["edit", "--project", str(project), *argv])


def text_of(project):
    return (project / ".spark" / "layout-edits.json").read_text()


class TheOperationsAreWiredTest(unittest.TestCase):
    def test_each_is_in_the_catalogue_and_has_its_verb_and_its_script(self):
        self.assertEqual((layout.VERBS["undo"], layout.VERBS["redo"]), (UndoLayoutEdit, RedoLayoutEdit))
        for operation in (UndoLayoutEdit, RedoLayoutEdit):
            self.assertIs(operation_catalogue.CATALOGUE[operation.name], operation)
            self.assertEqual(renderers.OP_SCRIPTS[operation.name], "layout.py")
            self.assertEqual(operation.data_keys, ("scene", "edit", "changed", "tell", "written", "history"))
        self.assertEqual((renderers.OP_VERBS["undo-layout-edit"], renderers.OP_VERBS["redo-layout-edit"]), ("undo", "redo"))
        self.assertEqual(EditHistory().counts("breadboard")["undo"], 0)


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


def step(verb, project, *argv):
    return run_cli([verb, "--project", str(project), *argv])


class TheUndoAndRedoTest(unittest.TestCase):
    def test_an_undo_puts_the_surface_back_and_a_redo_puts_it_forward_again(self):
        project = copied()
        edit(project, *MOVE_A)
        code, undone = step("undo", project)
        data = undone["data"]
        self.assertEqual((code, data["written"]), (0, True))
        self.assertEqual(data["tell"], "I undid the kept edit on breadboard: LedRed5mm, pin A, in hole 19b.f, not turned.")
        self.assertEqual(data["history"], {"last": None, "undo": 0, "redo": 1})
        self.assertEqual(record(project)["surfaces"]["breadboard"]["parts"], [])
        self.assertNotEqual(pins(data["scene"], "LedRed5mm")["A"], "19b.f")
        self.assertEqual(data["edit"]["part"], "LedRed5mm")
        self.assertIn("LedRed5mm", [one["id"] for one in data["changed"]["parts"]])
        self.assertEqual(undone["next"][0]["op"], "show-layout")
        code, redone = step("redo", project)
        self.assertEqual((code, redone["data"]["tell"]), (0, "I redid the edit on breadboard: LedRed5mm, pin A, in hole 19b.f, not turned."))
        self.assertEqual(redone["data"]["history"]["undo"], 1)
        self.assertEqual(redone["data"]["history"]["redo"], 0)
        self.assertEqual(pins(redone["data"]["scene"], "LedRed5mm")["A"], "19b.f")
        self.assertEqual(record(project)["surfaces"]["breadboard"]["parts"][0]["hole"], "19b.f")

    def test_an_undo_takes_the_newest_edit_first(self):
        project = copied()
        edit(project, *MOVE_A)
        edit(project, *MOVE_B)
        _, undone = step("undo", project)
        self.assertEqual(record(project)["surfaces"]["breadboard"]["parts"][0]["hole"], "19b.f")
        self.assertEqual(undone["data"]["history"]["last"], "Last kept: LedRed5mm, pin A, in hole 19b.f, not turned")
        step("undo", project)
        self.assertEqual(record(project)["surfaces"]["breadboard"]["parts"], [])
        _, redone = step("redo", project)
        self.assertEqual(record(project)["surfaces"]["breadboard"]["parts"][0]["hole"], "19b.f")
        self.assertEqual(redone["data"]["history"], {"last": "Last kept: LedRed5mm, pin A, in hole 19b.f, not turned", "undo": 1, "redo": 1})

    def test_a_new_kept_edit_after_an_undo_drops_the_redo(self):
        project = copied()
        edit(project, *MOVE_A)
        step("undo", project)
        edit(project, *MOVE_B)
        code, envelope = step("redo", project)
        self.assertEqual((code, envelope["problems"][0]["code"]), (1, "nothing_to_redo"))
        self.assertEqual(record(project)["history"]["breadboard"].get("future"), None)

    def test_a_clear_is_undone_whole_and_a_join_edit_is_undone_too(self):
        project = copied()
        edit(project, *JOIN_6)
        edit(project, "--clear")
        self.assertNotIn("joins", record(project)["surfaces"]["breadboard"])
        code, envelope = step("undo", project)
        self.assertEqual((code, envelope["data"]["tell"]),
                         (0, "I undid the kept edit on breadboard: every part and join put back in spark's place."))
        self.assertEqual(record(project)["surfaces"]["breadboard"]["joins"][0]["holes"], ["20b.j", "32t.c"])
        code, envelope = step("undo", project)
        self.assertEqual(code, 0)
        self.assertNotIn("joins", record(project)["surfaces"]["breadboard"])
        self.assertEqual(envelope["data"]["history"], {"last": None, "undo": 0, "redo": 2})
        step("redo", project)
        self.assertEqual(record(project)["surfaces"]["breadboard"]["joins"][0]["holes"], ["20b.j", "32t.c"])

    def test_a_clear_of_parts_is_undone_and_brings_them_back(self):
        project = copied()
        edit(project, *MOVE_A)
        edit(project, *MOVE_B)
        edit(project, "--clear")
        step("undo", project)
        self.assertEqual([one["hole"] for one in record(project)["surfaces"]["breadboard"]["parts"]], ["55b.f"])

    def test_a_dry_run_reads_only_and_its_next_is_the_same_step_with_no_dry_run(self):
        project = copied()
        edit(project, *MOVE_A)
        before = shas(project)
        code, envelope = step("undo", project, "--dry-run")
        self.assertEqual((code, envelope["data"]["written"]), (0, False))
        self.assertEqual(envelope["data"]["tell"], "Undo the kept edit on breadboard: LedRed5mm, pin A, in hole 19b.f, not turned.")
        self.assertEqual(envelope["data"]["history"]["undo"], 1)
        self.assertEqual(shas(project), before)
        next_step = envelope["next"][0]
        self.assertEqual((next_step["op"], next_step["needs_yes"]), ("undo-layout-edit", False))
        self.assertNotIn("--dry-run", next_step["argv"])
        code, envelope = step("redo", project, "--dry-run")
        self.assertEqual((code, envelope["problems"][0]["code"]), (1, "nothing_to_redo"))
        self.assertEqual(shas(project), before)

    def test_nothing_to_undo_is_a_problem_that_still_says_the_history(self):
        project = copied()
        before = shas(project)
        code, envelope = step("undo", project)
        self.assertEqual((code, envelope["status"], envelope["problems"][0]["code"]), (1, "problems", "nothing_to_undo"))
        self.assertEqual(envelope["data"]["history"], {"last": None, "undo": 0, "redo": 0})
        self.assertEqual((envelope["data"]["written"], envelope["data"]["tell"]), (False, None))
        self.assertEqual(shas(project), before)
        self.assertNotIn("%(", envelope["problems"][0]["fix"])
        code, envelope = step("redo", project)
        self.assertEqual((code, envelope["problems"][0]["code"]), (1, "nothing_to_redo"))

    def test_each_surface_keeps_its_own_history(self):
        project = project_with_a_perfboard()
        edit(project, *MOVE_A)
        code, envelope = edit(project, "--surface", "perfboard", "--part", "TactileButton", "--pin", "A", "--hole", "k20")
        self.assertEqual((code, envelope["data"]["history"]["undo"]), (0, 1))
        code, envelope = step("undo", project, "--surface", "perfboard")
        self.assertEqual((code, envelope["data"]["history"]), (0, {"last": None, "undo": 0, "redo": 1}))
        held = record(project)
        self.assertEqual(held["surfaces"]["perfboard"]["parts"], [])
        self.assertEqual(held["surfaces"]["breadboard"]["parts"][0]["hole"], "19b.f")
        self.assertEqual(len(held["history"]["breadboard"]["past"]), 1)
        self.assertNotIn("future", held["history"]["breadboard"])
        code, envelope = step("redo", project)
        self.assertEqual((code, envelope["problems"][0]["code"]), (1, "nothing_to_redo"))

    def test_an_unknown_surface_could_not_run(self):
        project = copied()
        edit(project, *MOVE_A)
        code, envelope = step("undo", project, "--surface", "nowhere")
        self.assertEqual((code, envelope["unchecked"][0]["code"]), (2, "unknown_surface"))
        code, _ = step("undo", project, "--svg")
        self.assertEqual(code, 0)

    def test_a_row_that_no_longer_places_is_refused_and_the_history_stays(self):
        project = copied()
        edit(project, *MOVE_A)
        held = record(project)
        held["history"]["breadboard"]["past"][0]["state"]["parts"] = [{"part": "LedRed5mm", "pin": "A", "hole": "99z.z", "turn": 0}]
        (project / ".spark" / "layout-edits.json").write_text(json.dumps(held))
        before = shas(project)
        code, envelope = step("undo", project)
        self.assertEqual((code, envelope["problems"][0]["code"], envelope["data"]["written"]), (1, "hole_unknown", False))
        self.assertEqual(envelope["data"]["history"]["undo"], 1)
        self.assertEqual(shas(project), before)
        code, envelope = step("undo", project, "--dry-run")
        self.assertEqual((code, envelope["problems"][0]["code"]), (1, "hole_unknown"))

    def test_the_text_view_ends_with_the_next_step_and_a_bad_argument_is_an_error(self):
        project = copied()
        edit(project, *MOVE_A)
        from test_edit_layout import text_of as layout_text
        lines = [line.strip() for line in layout_text(["undo", "--project", str(project), "--dry-run"]).splitlines() if line.strip()]
        self.assertIn("layout.py undo", lines[-1])
        self.assertNotIn("--dry-run", lines[-1])
        self.assertEqual(step("undo", project, "--part", "X")[0], 2)


if __name__ == "__main__":
    unittest.main()
