"""
P1485 (undo and redo of kept layout edits): edit-layout keeps a history in `.spark/layout-edits.json`, and `undo-layout-edit` and
`redo-layout-edit` (`layout.py undo`, `layout.py redo`) step through it, on a temp copy of button-light.

    python3 -m unittest tests.test_undo_layout_edit
"""
# story: story-move-parts-on-the-board

import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import layout  # noqa: E402
from spark import operation_catalogue  # noqa: E402
from spark.breadboard import sheet  # noqa: E402
from spark.records.spark_app import TABLE  # noqa: E402
from spark.layout.layout_edits import EditHistory  # noqa: E402
from spark.layout.undo_redo import RedoLayoutEdit, UndoLayoutEdit  # noqa: E402
from test_perfboard_kind import project_with_a_perfboard  # noqa: E402
from test_edit_layout import DATA, STEP_6, copied, text_of as text_view, pins, record, run_cli, shas  # noqa: E402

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
            self.assertEqual(TABLE.scripts[operation.name], "layout.py")
            self.assertEqual(operation.data_keys, ("scene", "edit", "changed", "tell", "written", "history", "preview", "fingerprint"))
        self.assertEqual((TABLE.verbs["undo-layout-edit"], TABLE.verbs["redo-layout-edit"]), ("undo", "redo"))
        self.assertEqual(EditHistory().counts("breadboard")["undo"], 0)


class TheHistoryIsKeptTest(unittest.TestCase):
    def test_a_kept_edit_is_one_to_undo_and_the_file_keeps_schema_1(self):
        project = copied()
        code, envelope = edit(project, *MOVE_A)
        self.assertEqual(code, 0)
        self.assertEqual(envelope["data"]["history"], {"last": "Last kept: LedRed5mm, pin A, in hole 19b.f, not turned", "redo_last": None, "undo": 1, "redo": 0})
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
        self.assertEqual(data["tell"], "The kept edit on breadboard is undone: LedRed5mm, pin A, in hole 19b.f, not turned.")
        self.assertEqual(data["history"], {"last": None, "redo_last": "Redo brings back: LedRed5mm, pin A, in hole 19b.f, not turned", "undo": 0, "redo": 1})
        self.assertEqual(record(project)["surfaces"]["breadboard"]["parts"], [])
        self.assertNotEqual(pins(data["scene"], "LedRed5mm")["A"], "19b.f")
        self.assertEqual(data["edit"]["part"], "LedRed5mm")
        self.assertIn("LedRed5mm", [one["id"] for one in data["changed"]["parts"]])
        self.assertEqual(undone["next"][0]["op"], "show-layout")
        code, redone = step("redo", project)
        self.assertEqual((code, redone["data"]["tell"]), (0, "The edit on breadboard is redone: LedRed5mm, pin A, in hole 19b.f, not turned."))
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
        self.assertEqual(redone["data"]["history"], {"last": "Last kept: LedRed5mm, pin A, in hole 19b.f, not turned", "redo_last": "Redo brings back: LedRed5mm, pin A, in hole 55b.f, not turned", "undo": 1, "redo": 1})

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
                         (0, "The kept edit on breadboard is undone: every part and join put back in spark's place."))
        self.assertEqual(record(project)["surfaces"]["breadboard"]["joins"][0]["holes"], ["20b.j", "32t.c"])
        code, envelope = step("undo", project)
        self.assertEqual(code, 0)
        self.assertNotIn("joins", record(project)["surfaces"]["breadboard"])
        self.assertEqual(envelope["data"]["history"], {"last": None, "redo_last": "Redo brings back: the join board D3 to TactileButton A in holes 20b.j, 32t.c", "undo": 0, "redo": 2})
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
        self.assertEqual(envelope["data"]["history"], {"last": None, "redo_last": None, "undo": 0, "redo": 0})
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
        self.assertEqual((code, envelope["data"]["history"]), (0, {"last": None, "redo_last": "Redo brings back: TactileButton, pin A, in hole k20, not turned", "undo": 0, "redo": 1}))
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


class TheSeenGuardTest(unittest.TestCase):
    """P1629: undo and redo take --seen as edit-layout does, answer the fingerprint of the board and the strip of the step."""

    def setUp(self):
        self.project = copied()
        self.show = ["show", "--project", str(self.project), "--svg"]
        edit(self.project, *MOVE_A)

    def seen(self):
        return run_cli(self.show)[1]["data"]["fingerprint"]

    def test_the_current_seen_undoes_and_the_answer_carries_the_fingerprint_that_show_layout_gives_after_it(self):
        code, undone = step("undo", self.project, "--svg", "--seen", self.seen())
        self.assertEqual((code, undone["data"]["written"]), (0, True))
        self.assertEqual(undone["data"]["fingerprint"], self.seen())
        seen = undone["data"]["fingerprint"]
        code, redone = step("redo", self.project, "--svg", "--seen", seen)
        self.assertEqual((code, redone["data"]["written"]), (0, True))
        self.assertEqual(redone["data"]["fingerprint"], self.seen())
        self.assertNotEqual(redone["data"]["fingerprint"], seen)

    def test_a_written_undo_draws_its_jumpers_in_their_wire_colors_as_edit_layout_does(self):
        """P1697: the history step's preview carries each join's `color` (`SurfaceKind.join_colors`), or the App draws ink."""
        code, undone = step("undo", self.project, "--svg", "--seen", self.seen())
        joins = undone["data"]["preview"]["joins"]
        self.assertTrue(joins and all(join["color"] for join in joins), joins)

    def test_a_write_by_edit_layout_answers_the_fingerprint_that_an_undo_may_take_straight_away(self):
        code, kept = edit(self.project, *MOVE_B, "--svg")
        code, undone = step("undo", self.project, "--svg", "--seen", kept["data"]["fingerprint"])
        self.assertEqual((code, undone["data"]["written"]), (0, True))

    def test_a_seen_from_before_another_kept_edit_undoes_nothing(self):
        seen = self.seen()
        edit(self.project, *MOVE_B)
        before = shas(self.project)
        code, envelope = step("undo", self.project, "--svg", "--seen", seen)
        self.assertEqual((code, envelope["status"], envelope["data"], envelope["problems"][0]["code"]), (1, "problems", None, "scene_changed"))
        self.assertEqual(envelope["problems"][0]["sentence"], "Not undone. The layout changed since this view, so nothing was changed.")
        self.assertEqual(envelope["problems"][0]["fix"], "Look at the layout as it is now, then press again.")
        self.assertEqual(shas(self.project), before)
        code, envelope = step("redo", self.project, "--svg", "--seen", seen)
        self.assertEqual(envelope["problems"][0]["sentence"], "Not redone. The layout changed since this view, so nothing was changed.")

    def test_a_stale_seen_on_an_empty_history_is_scene_changed_not_nothing_to_undo(self):
        seen = self.seen()
        step("undo", self.project)
        code, envelope = step("undo", self.project, "--svg", "--seen", seen)
        self.assertEqual((code, envelope["problems"][0]["code"]), (1, "scene_changed"))
        self.assertEqual(step("undo", self.project, "--svg")[1]["problems"][0]["code"], "nothing_to_undo")

    def test_a_part_record_changed_between_the_view_and_the_undo_is_caught(self):
        seen = self.seen()
        needs = self.project / "requirements.json"
        needs.write_text(needs.read_text() + "\n")
        before = shas(self.project)
        code, envelope = step("undo", self.project, "--svg", "--seen", seen)
        self.assertEqual((code, envelope["problems"][0]["code"], shas(self.project)), (1, "scene_changed", before))

    def test_no_seen_steps_as_before_and_a_dry_run_answers_the_fingerprint_of_the_preview_with_no_preview(self):
        from spark.layout.scene_fingerprint import SceneFingerprint
        seen = self.seen()
        code, dry = step("undo", self.project, "--svg", "--dry-run")  # P1662: the view's, hashed with the step, so show-layout --seen cannot take it for the held board's
        self.assertEqual((code, dry["data"]["fingerprint"], dry["data"]["preview"]), (0, SceneFingerprint.previewed(seen, "undo-layout-edit"), None))
        self.assertEqual(step("undo", self.project, "--svg", "--seen", dry["data"]["fingerprint"])[0], 0)  # and the write takes it

    def test_the_nothing_and_the_refused_answers_carry_no_fingerprint_and_no_preview(self):
        step("undo", self.project)
        _, nothing = step("undo", self.project, "--svg")
        self.assertEqual((nothing["data"]["fingerprint"], nothing["data"]["preview"]), (None, None))

    def test_a_board_with_a_finding_gives_no_fingerprint_on_a_write_or_a_dry_run(self):
        from spark.breadboard.breadboard_kind import BreadboardSurfaceKind
        from platform_base.core.result import Finding

        class FindingKind(BreadboardSurfaceKind):
            def findings(self, plan):
                return [Finding.of("problems", None, "x", "x", "x")]

        run = lambda **values: UndoLayoutEdit(kind_for=lambda name: FindingKind()).run(  # noqa: E731
            outside=None, project=self.project, surface="breadboard", svg=True, **values)
        self.assertIsNone(run(dry_run=True).data["fingerprint"])
        answer = run()
        self.assertEqual((answer.data["written"], answer.data["fingerprint"]), (True, None))

    def test_a_dry_run_gives_a_fingerprint_when_the_plan_before_has_a_finding_and_the_plan_after_has_none(self):
        from spark.breadboard.breadboard_kind import BreadboardSurfaceKind
        from platform_base.core.result import Finding

        class BeforeOnly(BreadboardSurfaceKind):
            after = None  # the first plan asked is the plan after (why_not_standing asks it); any other plan is the plan before

            def findings(self, plan):
                self.after = self.after or plan
                return [] if plan is self.after else [Finding.of("problems", None, "x", "x", "x")]

        answer = UndoLayoutEdit(kind_for=lambda name: BeforeOnly()).run(outside=None, project=self.project, surface="breadboard", svg=True, dry_run=True)
        self.assertIsNotNone(answer.data["fingerprint"])

    def test_the_record_text_stands_for_the_file_in_the_fingerprint(self):
        from spark.layout.layout_edits import read_layout_edits
        from spark.layout.scene_fingerprint import SceneFingerprint
        from spark.layout.show_layout import View
        from spark.layout import kind_for as kind_for_module
        edits = read_layout_edits(self.project, None)
        ref = kind_for_module.surface_of(edits, "breadboard")
        kind = kind_for_module.kind_for(ref.kind)
        view = View("breadboard", svg=True)
        now = SceneFingerprint.of(self.project, kind, ref, view, {})
        self.assertEqual(SceneFingerprint.after_write(self.project, kind, ref, (view, {}), (edits.text(), [])), now)
        self.assertNotEqual(SceneFingerprint.after_write(self.project, kind, ref, (view, {}), (edits.text() + " ", [])), now)


class TheStripTest(unittest.TestCase):
    """P1629: a written undo or redo answers the strip and the marks of the step, as edit-layout's write does."""

    def test_the_undo_strip_names_the_part_and_pin_and_the_part_is_moved_never_put_back(self):
        project = copied()
        edit(project, *MOVE_A)
        _, undone = step("undo", project, "--svg")
        preview = undone["data"]["preview"]
        self.assertEqual(preview["words"], "Undone. LedRed5mm, pin A, is back where it was before.")
        self.assertTrue(preview["written"])
        self.assertEqual([one["tag"] for one in preview["parts"] if one["id"] == "LedRed5mm"], ["moved"])
        _, redone = step("redo", project, "--svg")
        self.assertEqual(redone["data"]["preview"]["words"], "Redone. This move is the layout again.")

    def test_an_undone_clear_tags_the_parts_it_moves_away_from_spark_s_place_as_moved(self):
        project = copied()
        edit(project, *MOVE_A)
        edit(project, "--clear")
        _, undone = step("undo", project, "--svg")
        self.assertEqual(undone["data"]["preview"]["words"], "Undone. The layout is back where it was before.")
        tags = {one["tag"] for one in undone["data"]["preview"]["parts"]}
        self.assertNotIn("put back", tags)
        self.assertIn("moved", tags)

    def test_an_undone_join_names_the_join(self):
        project = copied()
        edit(project, *JOIN_6)
        _, undone = step("undo", project, "--svg")
        self.assertTrue(undone["data"]["preview"]["words"].startswith("Undone. The join "))

    def test_no_picture_asked_gives_no_preview(self):
        project = copied()
        edit(project, *MOVE_A)
        self.assertIsNone(step("undo", project)[1]["data"]["preview"])


class TheUndrawnJumperIsSaidTest(unittest.TestCase):
    """P1680: an undo or a redo that lands on a plan with an undrawn jumper (join_no_way) says it as edit-layout does (P1662), on a dry run and on a write."""

    def setUp(self):
        from spark.layout.edit_layout import save
        from spark.layout.layout_edits import LayoutEdits, PartEdit
        self.project = copied("button-light-xiao")
        save(self.project, LayoutEdits({}).with_part("breadboard", "breadboard", PartEdit("LedRed5mm", "A", "12b.j", 0)))
        code, kept = edit(self.project, "--part", "TactileButton", "--pin", "A", "--hole", "20t.e", "--svg")
        self.assertEqual((code, kept["data"]["written"]), (0, True))
        self.said = "The plan still holds a problem: the jumper of step 8"

    def test_the_undo_and_the_redo_say_the_undrawn_jumper_on_a_dry_run_and_on_a_write(self):
        for verb in ("undo", "redo"):
            for argv in (["--dry-run"], []):
                code, answer = step(verb, self.project, "--svg", *argv)
                self.assertEqual((code, answer["status"]), (0, "ok"), (verb, argv))
                self.assertIn(self.said, answer["data"]["tell"], (verb, argv))
                self.assertIn("LedRed5mm K to GND rail", answer["data"]["tell"], (verb, argv))
                self.assertIsNone(answer["data"]["fingerprint"], (verb, argv))
                if not argv:
                    self.assertEqual([one["tag"] for one in answer["data"]["preview"]["joins"]].count("not drawn"), 1, verb)
            self.assertIn("join_no_way", [one["code"] for one in run_cli(["show", "--project", str(self.project), "--svg"])[1]["problems"]])

    def test_a_step_to_a_plan_with_no_problem_keeps_the_plain_tell_though_the_plan_before_has_one(self):
        from spark.breadboard.breadboard_kind import BreadboardSurfaceKind
        from platform_base.core.result import Finding

        class BeforeOnly(BreadboardSurfaceKind):
            after = None  # the first plan asked is the plan after (why_not_standing asks it); any other plan is the plan before

            def findings(self, plan):
                self.after = self.after or plan
                return [] if plan is self.after else [Finding.of("problems", None, "x", "x", "x")]

        answer = UndoLayoutEdit(kind_for=lambda name: BeforeOnly()).run(outside=None, project=self.project, surface="breadboard", svg=True, dry_run=True)
        self.assertNotIn("still holds", answer.data["tell"])


if __name__ == "__main__":
    unittest.main()


class TheSheetFreshnessOfAWriteTest(unittest.TestCase):
    """P1857: a written answer reads the sheet with the rule of show-layout and the flow (`SurfaceKind.stale`): a note and the build while a
    kept sheet differs from the layout, neither when it is current."""

    def sheet_project(self):
        project = Path(tempfile.mkdtemp()) / "button-light-xiao"
        shutil.copytree(DATA / "button-light-xiao", project)
        self.addCleanup(shutil.rmtree, project.parent, True)
        (project / "breadboard.md").write_text("# the sheet\n")
        with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}):
            sheet.record_built_from(project / "requirements.json", project / "dist" / "board" / "built-from.json")
        return project

    def test_a_keep_on_a_current_sheet_notes_it_stale_and_the_undo_that_brings_it_back_says_so_no_more(self):
        project = self.sheet_project()
        code, kept = edit(project, *LED, "19t.e")
        self.assertEqual(code, 0)
        self.assertEqual([note["code"] for note in kept["notes"]], ["sheet_stale"])
        self.assertIn("sentence_on_page", kept["notes"][0])
        self.assertEqual([one["op"] for one in kept["next"]], ["show-layout", "build-board"])
        shown = text_view(["undo", "--project", str(project)])  # the text view's first line is the headline
        self.assertNotIn("the next build draws the sheet", shown)
        self.assertNotIn("sheet", shown.splitlines()[0])
        code, redone = step("redo", project)
        self.assertEqual([note["code"] for note in redone["notes"]], ["sheet_stale"])
        self.assertEqual([one["op"] for one in redone["next"]], ["show-layout", "build-board"])
        code, undone = step("undo", project)
        self.assertEqual((undone.get("notes") or [], [one["op"] for one in undone["next"]]), ([], ["show-layout"]))
