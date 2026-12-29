"""
The sheet lists what to change on the bench after a rebuild (P300, #366): `sheet.write()` keeps a wiring record
beside the sheet, compares it with the new steps, and says each difference in the sheet and on stderr.

    python3 -m unittest tests.test_breadboard_record
"""

import argparse
import contextlib
import datetime
import shutil
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import breadboard  # noqa: E402

from spark.breadboard import sheet  # noqa: E402
from spark.breadboard import planned_layout  # noqa: E402
from spark.breadboard import bench_changes  # noqa: E402
import check_spine  # noqa: E402
from spark.build import build_codes  # noqa: E402
from spark.build.stages import Stage  # noqa: E402
from fakes import run_build_board  # noqa: E402
from test_breadboard_keep import BUTTON_ONLY, FULL, LED_ONLY, build, change_requirements, new_project  # noqa: E402

SECTION = "### Changes since"
#: The times the tests give the sheets: a test sets `at` of a record, so the heading names a time the test knows.
TIME_A, TIME_B = "2026-03-04T10:32:00+01:00", "2026-03-05T11:47:00+01:00"
ACTED = "2099-01-01T00:00:00+01:00"  # P1745: the person deployed or checked after every sheet
HEADING = "### Changes since the sheet spark wrote on "
OLD_HEADING = "### Changes since the last build"
NO_TIME_HEADING = "### Changes since an earlier sheet spark wrote (spark did not note when)"
NOTE = "Use this list only if you wired "


def record(project):
    return json.loads((project / bench_changes.WiringLog.FILE_NAME).read_text())


def set_record(project, **keys):
    """A test setup: the record with these keys changed (the time of its sheet, for one)."""
    path = project / bench_changes.WiringLog.FILE_NAME
    path.write_text(json.dumps(dict(json.loads(path.read_text()), **keys)))


def said(at):
    """A time of a record as the heading says it: local, to the minute."""
    return datetime.datetime.fromisoformat(at).astimezone().strftime("%Y-%m-%d %H:%M")


def heading(project):
    """The line that heads the changes section, else None."""
    return next((line for line in (project / "breadboard.md").read_text().splitlines() if line.startswith(SECTION)), None)


def section(project):
    """The list lines of the sheet's changes section, else None."""
    text = (project / "breadboard.md").read_text()
    if SECTION not in text:
        return None
    return [line for line in text.split(SECTION, 1)[1].split("\n### ", 1)[0].splitlines() if line.startswith("- ")]


class FirstBuildTest(unittest.TestCase):
    def test_a_first_build_writes_a_record_and_no_changes_section(self):
        project = new_project(FULL)
        written = build(project)
        self.assertEqual(written.changes, [])
        self.assertIsNone(section(project))
        self.assertEqual(len(record(project)["steps"]), 10)  # P953: ground through the - rail, one jumper per end


class RebuildTest(unittest.TestCase):
    def test_a_rebuild_with_nothing_changed_says_so(self):
        project = new_project(FULL)
        build(project)
        written = build(project)
        self.assertEqual(written.changes, [])
        self.assertEqual(section(project), ["- Nothing to change on the bench."])

    def test_adding_the_led_lists_what_to_put_in_the_sheet_and_the_result(self):
        project = new_project(BUTTON_ONLY)
        build(project)
        change_requirements(project, FULL)
        written = build(project)
        lines = bench_changes.ChangeList().render(written.changes)
        self.assertEqual(lines[0], "Put LedRed5mm in the breadboard.")
        self.assertIn("Put R1 end 1 (in series with LedRed5mm A) in a free row.", lines)
        # P953: ground goes through the - rail, so board GND stays where it was and the LED's K joins the rail (it was
        # a rerouted board GND, from the button's B row to the LED's K row)
        self.assertEqual([one.code for one in written.changes], ["added"] * 5)
        self.assertEqual(lines[3], "Run a black jumper from the row of Kingbright L-7113ID 5 mm red LED K to the GND rail.")
        self.assertEqual(section(project), ["- " + line for line in lines])
        self.assertEqual(len(record(project)["steps"]), 10)  # P953: ground through the - rail, one jumper per end

    def test_the_section_comes_before_the_steps(self):
        project = new_project(BUTTON_ONLY)
        build(project)
        change_requirements(project, FULL)
        build(project)
        text = (project / "breadboard.md").read_text()
        self.assertLess(text.index(SECTION), text.index("### Steps"))

    def test_the_lines_name_the_colors_the_earlier_sheet_showed(self):
        project = new_project(FULL)
        build(project)
        change_requirements(project, BUTTON_ONLY)
        written = build(project)
        jumper = next(bench_changes.ChangeList().line(one) for one in written.changes
                      if one.code == "removed" and one.kind == "jumper")
        self.assertRegex(jumper, r"^Take out the (red|orange|gold|green|cyan|blue|purple|magenta) jumper from ")

    def test_the_command_prints_each_change_on_stderr(self):
        project = new_project(BUTTON_ONLY)
        build(project)
        change_requirements(project, FULL)
        errors = io.StringIO()
        with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}), contextlib.redirect_stderr(errors), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(breadboard.main([str(project / "requirements.json")]), breadboard.EXIT_OK)
        self.assertIn("change: Put LedRed5mm in the breadboard.", errors.getvalue())

    def test_a_record_that_cannot_be_read_is_said_and_written_again(self):
        project = new_project(FULL)
        build(project)
        (project / bench_changes.WiringLog.FILE_NAME).write_text("{not json")
        written = build(project)
        self.assertEqual(written.changes, [])
        self.assertRegex(" ".join(section(project)), r"cannot be compared.*cannot be read")
        self.assertEqual(len(record(project)["steps"]), 10)  # P953: ground through the - rail, one jumper per end


class DrawnJumpersTest(unittest.TestCase):
    def test_a_first_build_records_every_jumper_spark_drew(self):
        project = new_project(FULL)
        build(project)
        # P953: the ground jumpers go to the bottom - rail, one per end (they were 12t.a-17b.h and 17b.g-8b.j)
        self.assertEqual(record(project)["drawn_jumpers"],
                         [["12t.a", "bn.10"], ["14t.a", "6b.j"], ["17b.g", "bn.14"], ["24b.f", "4b.j"], ["8b.j", "bn.6"]])

    def test_a_jumper_the_person_moved_and_the_build_kept_is_not_recorded_as_spark_s(self):
        from test_breadboard_keep import edit
        project = new_project(FULL)
        build(project)
        edit(project, lambda drawn: drawn["connections"][1].__setitem__(1, "bb1:14t.b"))
        build(project)
        self.assertNotIn(["14t.b", "6b.j"], record(project)["drawn_jumpers"])
        self.assertEqual(len(record(project)["drawn_jumpers"]), 4)  # P953: 5 jumpers drawn, one of them the person's


class WriteOrderTest(unittest.TestCase):
    def test_the_record_is_written_right_after_the_sheet_so_a_failed_drawing_leaves_them_agreeing(self):
        project = new_project(BUTTON_ONLY)
        build(project)
        change_requirements(project, FULL)
        (project / "breadboard.svg").unlink()
        (project / "breadboard.svg").mkdir()  # the picture cannot be written over a folder; it is said, not raised (P1725)
        self.assertEqual([each.path.name for each in build(project).not_written], ["breadboard.svg"])
        self.assertEqual(len(record(project)["steps"]), 10)  # P953: ground through the - rail, one jumper per end
        self.assertIn("LedRed5mm", (project / "breadboard.md").read_text())

    def moved_project(self):
        """A built project whose breadboard.json holds a move of the person's, and the text of that file."""
        from test_breadboard_keep import edit
        project = new_project(FULL)
        build(project)
        edit(project, lambda drawn: drawn["connections"][1].__setitem__(1, "bb1:14t.b"))
        return project

    def test_a_drawing_the_file_system_refuses_removes_only_itself_and_the_new_breadboard_json_keeps_the_moves(self):
        from spark.build import kept_files
        project = self.moved_project()
        # relies on breadboard.json being written before breadboard.svg, the order of DRAWING_RENDERERS
        (project / "breadboard.svg.part").mkdir()  # replace_file cannot stage the picture over a folder
        written = build(project)
        self.assertEqual([path.name for path, _ in written.drawings], ["breadboard.json"])
        self.assertEqual([(each.path.name, each.code, each.subject) for each in written.not_written],
                         [("breadboard.svg", "file_unusable", None)])
        self.assertIn("bb1:14t.b", (project / "breadboard.json").read_text())
        self.assertFalse((project / "breadboard.svg").exists())
        entry = kept_files.not_written_entry(written.not_written[0])
        self.assertEqual((entry["did"], entry["expected"]), ("not written", False))

    def test_a_design_that_cannot_be_drawn_keeps_a_breadboard_json_with_the_moves(self):
        from test_breadboard_keep import DATA
        project = self.moved_project()
        change_requirements(project, DATA / "motor")  # a module no record draws: the drawings are not written
        written = build(project)
        self.assertEqual(sorted(each.path.name for each in written.not_written), ["breadboard.json", "breadboard.svg"])
        self.assertIn("bb1:14t.b", (project / "breadboard.json").read_text())
        self.assertFalse((project / "breadboard.svg").exists())

    def test_a_breadboard_json_the_file_system_refuses_keeps_the_earlier_one_with_the_moves(self):
        project = self.moved_project()
        (project / "breadboard.json.part").mkdir()
        written = build(project)
        self.assertIn("bb1:14t.b", (project / "breadboard.json").read_text())
        self.assertEqual([(each.path.name, each.code) for each in written.not_written], [("breadboard.json", "file_unusable")])

    def test_a_folder_at_a_drawing_does_not_turn_the_written_sheet_into_not_written(self):
        project = new_project(FULL)
        build(project)
        (project / "breadboard.svg").unlink()
        (project / "breadboard.svg").mkdir()
        written = build(project)
        self.assertEqual(written.sheet, project / "breadboard.md")
        self.assertEqual([each.path.name for each in written.not_written], ["breadboard.svg"])

    def test_a_scene_maker_that_fails_keeps_a_breadboard_json_with_the_moves(self):
        class Failing:
            def make(self, layout):
                raise RuntimeError("boom")
        project = self.moved_project()
        paths = [(project / each.FILE_NAME, each) for each in sheet.DRAWING_RENDERERS]
        with self.assertRaises(RuntimeError):
            sheet._texts(paths, paths, argparse.Namespace(layout=None), Failing())
        self.assertIn("bb1:14t.b", (project / "breadboard.json").read_text())
        self.assertFalse((project / "breadboard.svg").exists())

    def test_a_sheet_the_file_system_refuses_leaves_the_earlier_sheet_whole(self):
        project = new_project(FULL)
        build(project)
        earlier = (project / "breadboard.md").read_text()
        (project / "breadboard.md.part").mkdir()
        with self.assertRaises(OSError):
            build(project)
        self.assertEqual((project / "breadboard.md").read_text(), earlier)

    def test_a_renderer_that_fails_leaves_the_earlier_sheet_and_record_alone(self):
        project = new_project(BUTTON_ONLY)
        build(project)
        change_requirements(project, FULL)
        earlier = (project / bench_changes.WiringLog.FILE_NAME).read_text()
        with mock.patch.object(sheet.DRAWING_RENDERERS[1], "text", side_effect=RuntimeError("boom")):
            with self.assertRaises(RuntimeError):
                build(project)
        self.assertEqual((project / bench_changes.WiringLog.FILE_NAME).read_text(), earlier)

    def test_a_circuit_that_cannot_be_drawn_still_keeps_a_record_without_colors(self):
        project = new_project(LED_ONLY)
        with mock.patch.object(planned_layout, "plan_layout", side_effect=sheet.drawing.NotDrawnError("no room", code=sheet.drawing.NO_HOLE_LEFT)):
            build(project)
        self.assertTrue(all(step["color"] is None for step in record(project)["steps"]))


class BaseTest(unittest.TestCase):
    """The list counts from the last sheet spark wrote for another design, and the heading says when that was (P875)."""

    def built(self, *designs):
        """A project built once for each design in turn; the record of each sheet is given a time the test knows."""
        project = new_project(designs[0])
        for number, design in enumerate(designs):
            if number:
                change_requirements(project, design)
            build(project)
            set_record(project, at=(TIME_A, TIME_B)[number % 2])
        return project

    def test_a_changed_design_built_twice_still_lists_the_changes_and_the_time_of_the_sheet_it_counts_from(self):
        project = self.built(BUTTON_ONLY)
        change_requirements(project, FULL)
        first = build(project)
        first_lines = section(project)
        set_record(project, at=TIME_B)
        again = build(project)
        self.assertEqual(section(project), first_lines)
        self.assertEqual(again.changes, first.changes)
        self.assertEqual(heading(project), HEADING + said(TIME_A))

    def test_a_third_design_with_no_action_lists_the_changes_from_the_first_design_s_sheet_too(self):
        """P1745: no deploy and no check came after the list, so its base stays."""
        project = self.built(BUTTON_ONLY, FULL)
        change_requirements(project, LED_ONLY)
        build(project)
        self.assertEqual(heading(project), HEADING + said(TIME_A))

    def test_a_third_design_lists_the_changes_from_the_second_design_s_sheet_only(self):
        project = self.built(BUTTON_ONLY, FULL)
        change_requirements(project, LED_ONLY)
        build(project, acted_at=ACTED)
        self.assertEqual(heading(project), HEADING + said(TIME_B))
        self.assertTrue(section(project))
        self.assertNotIn("- Put LedRed5mm in the breadboard.", section(project))

    def test_going_back_to_the_first_design_counts_from_the_second_design_s_sheet(self):
        project = self.built(BUTTON_ONLY, FULL)
        change_requirements(project, BUTTON_ONLY)
        written = build(project, acted_at=ACTED)
        self.assertEqual(heading(project), HEADING + said(TIME_B))
        self.assertIn("Take out LedRed5mm.", bench_changes.ChangeList().render(written.changes))

    def test_the_section_says_since_the_sheet_spark_wrote_on_a_time_and_never_the_bench(self):
        project = self.built(BUTTON_ONLY)
        change_requirements(project, FULL)
        build(project)
        text = (project / "breadboard.md").read_text()
        part = text[text.index(SECTION):text.index("### Steps")]
        self.assertTrue(part.startswith(HEADING + said(TIME_A) + "\n"))
        self.assertNotIn("bench", part)
        self.assertIn(NOTE + "the sheet from " + said(TIME_A) + ". If you did not, follow the steps below", part)
        self.assertLess(part.index(NOTE), part.index("\n- "))

    def test_a_first_design_built_twice_keeps_the_first_design_heading(self):
        project = self.built(FULL)
        build(project)
        self.assertEqual(heading(project), OLD_HEADING)
        self.assertNotIn(NOTE, (project / "breadboard.md").read_text())

    def test_a_record_from_before_the_base_lists_the_changes_and_says_no_time(self):
        project = new_project(BUTTON_ONLY)
        build(project)
        old = {key: value for key, value in record(project).items() if key not in ("at", "base")}
        (project / bench_changes.WiringLog.FILE_NAME).write_text(json.dumps(old))
        change_requirements(project, FULL)
        written = build(project)
        self.assertEqual(heading(project), NO_TIME_HEADING)
        self.assertEqual(section(project), ["- " + line for line in bench_changes.ChangeList().render(written.changes)])
        self.assertTrue(written.changes)
        self.assertIsNone(written.since)
        self.assertIn(NOTE + "that earlier sheet. If you did not", (project / "breadboard.md").read_text())
        self.assertIsNone(record(project)["base"]["at"])
        self.assertTrue(record(project)["at"])

    def test_a_broken_base_is_said_and_no_list_is_made(self):
        project = self.built(BUTTON_ONLY)
        set_record(project, base={"steps": "none", "at": None})
        written = build(project)
        self.assertEqual(written.changes, [])
        self.assertRegex(" ".join(section(project)), r"cannot be compared.*cannot be read")
        self.assertIsNone(record(project)["base"])

    def test_a_time_that_cannot_be_said_in_the_local_zone_is_a_record_that_cannot_be_compared(self):
        for at in ("9999-12-31T23:59:59+00:00", "0001-01-01T00:00:00"):
            with self.subTest(at=at):
                project = self.built(BUTTON_ONLY)
                set_record(project, at=at)
                change_requirements(project, FULL)
                written = build(project)
                self.assertEqual(written.changes, [])
                self.assertRegex(" ".join(section(project)), r"cannot be compared.*cannot be read")

    def test_a_base_whose_time_is_garbage_is_a_base_that_cannot_be_read(self):
        project = self.built(BUTTON_ONLY)
        set_record(project, base={"steps": record(project)["steps"], "at": "garbage"})
        build(project)
        self.assertRegex(" ".join(section(project)), r"cannot be compared.*cannot be read")
        self.assertIsNone(record(project)["base"])

    def test_a_record_that_is_a_link_is_replaced_and_the_file_it_pointed_to_is_not_written(self):
        project = self.built(BUTTON_ONLY)
        outside = Path(tempfile.mkdtemp()) / "outside.json"
        outside.write_text((project / bench_changes.WiringLog.FILE_NAME).read_text())
        (project / bench_changes.WiringLog.FILE_NAME).unlink()
        (project / bench_changes.WiringLog.FILE_NAME).symlink_to(outside)
        before = outside.read_text()
        change_requirements(project, FULL)
        build(project)
        self.assertEqual(outside.read_text(), before)
        self.assertFalse((project / bench_changes.WiringLog.FILE_NAME).is_symlink())
        self.assertTrue(record(project)["base"])

    def test_a_leftover_stage_file_stops_the_sheet_and_is_left_as_it_was(self):
        project = self.built(BUTTON_ONLY)
        change_requirements(project, FULL)
        earlier = ((project / "breadboard.md").read_text(), (project / bench_changes.WiringLog.FILE_NAME).read_text())
        leftover = project / (bench_changes.WiringLog.FILE_NAME + ".new")
        leftover.write_text("mine")
        with self.assertRaises(OSError) as stopped:
            build(project)
        self.assertIn("wiring-record.json.new is in the way: delete it if it is not yours", str(stopped.exception))
        self.assertEqual(leftover.read_text(), "mine")
        self.assertEqual(((project / "breadboard.md").read_text(), (project / bench_changes.WiringLog.FILE_NAME).read_text()), earlier)

    def test_a_link_at_the_stage_name_is_not_written_through(self):
        project = self.built(BUTTON_ONLY)
        change_requirements(project, FULL)
        outside = Path(tempfile.mkdtemp()) / "outside.txt"
        outside.write_text("outside")
        (project / (bench_changes.WiringLog.FILE_NAME + ".new")).symlink_to(outside)
        with self.assertRaises(OSError):
            build(project)
        self.assertEqual(outside.read_text(), "outside")
        self.assertTrue((project / (bench_changes.WiringLog.FILE_NAME + ".new")).is_symlink())

    def test_a_sheet_that_cannot_be_written_leaves_the_record_and_no_stage(self):
        project = self.built(BUTTON_ONLY)
        change_requirements(project, FULL)
        earlier = (project / bench_changes.WiringLog.FILE_NAME).read_text()
        (project / "breadboard.md").unlink()
        (project / "breadboard.md").mkdir()  # the sheet cannot be written over a folder
        with self.assertRaises(OSError):
            build(project)
        self.assertEqual((project / bench_changes.WiringLog.FILE_NAME).read_text(), earlier)
        self.assertEqual(sorted(one.name for one in project.glob("*.new")), [])


class CheckSpineTest(unittest.TestCase):
    """`check_spine --keep` carries each change as a kept entry, and --json carries the entry's fields."""

    def keep(self, project, variant, stages=None, as_json=True):
        work = Path(tempfile.mkdtemp())
        (work / "dist" / "board").mkdir(parents=True)
        shutil.copy(variant / "dist" / "board" / "circuit.json", work / "dist" / "board" / "circuit.json")
        args = argparse.Namespace(json=as_json, keep=project, requirements=str(project / "requirements.json"))
        stages = stages or [Stage("build", check_spine.OK, "fine")]
        with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}), contextlib.redirect_stdout(
                io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            run_build_board(stages, args, work)
        return (json.loads(out.getvalue())["kept"] if as_json else None), err.getvalue()

    def rebuilt(self):
        project = new_project(BUTTON_ONLY)
        build(project)
        change_requirements(project, FULL)
        return project

    def test_each_change_is_a_kept_entry_with_its_fields(self):
        project = self.rebuilt()
        kept, said = self.keep(project, FULL)
        changed = [entry for entry in kept if entry["did"] == "changed"]
        self.assertEqual([entry["code"] for entry in changed], ["added"] * 5)  # P953: board GND stays on the - rail
        self.assertEqual(changed[0], {"file": str(project / "breadboard.md"), "did": "changed", "code": "added",
                                      "subject": "LedRed5mm", "color": None,
                                      "why": "Put LedRed5mm in the breadboard."})
        self.assertEqual(changed[2]["color"], "green")
        self.assertIn("  changed: Put LedRed5mm in the breadboard.", said)

    def test_json_keeps_every_field_of_a_kept_entry_but_the_line(self):
        project = new_project(FULL)
        build(project)
        from test_breadboard_keep import edit, move
        edit(project, move("LedRed5mm", dy=-500))
        kept, _ = self.keep(project, FULL)
        named = next(entry for entry in kept if entry["did"] == "move not kept")
        self.assertEqual((named["subject"], named["code"]), ("LedRed5mm", "pin-off-holes"))
        self.assertNotIn("line", named)

    def test_a_build_that_did_not_finish_keeps_the_record(self):
        project = self.rebuilt()
        earlier, sheet = (project / bench_changes.WiringLog.FILE_NAME).read_text(), (project / "breadboard.md").read_text()
        self.keep(project, FULL, [Stage("build", check_spine.PROBLEMS, "1 error", build_codes.DESIGN_NOT_BUILT)])
        self.assertEqual((project / "breadboard.md").read_text(), sheet)  # P1093: was "removed"; the earlier sheet stays (D6)
        self.assertEqual((project / bench_changes.WiringLog.FILE_NAME).read_text(), earlier)

    def test_a_build_that_did_not_finish_keeps_the_list_for_the_next_build(self):
        project = self.rebuilt()
        first, _ = self.keep(project, FULL)
        self.keep(project, FULL, [Stage("build", check_spine.PROBLEMS, "1 error", build_codes.DESIGN_NOT_BUILT)])
        again, _ = self.keep(project, FULL)
        changed = [entry for entry in again if entry["did"] == "changed"]
        self.assertEqual([entry["code"] for entry in changed], ["added"] * 5)  # P953: board GND stays on the - rail
        self.assertEqual(changed, [entry for entry in first if entry["did"] == "changed"])

    def test_the_sheet_s_entry_names_the_time_of_the_sheet_it_counts_from(self):
        project = new_project(BUTTON_ONLY)
        build(project)
        set_record(project, at=TIME_A)
        change_requirements(project, FULL)
        kept, _ = self.keep(project, FULL)
        sheet_entry = next(entry for entry in kept if entry["did"] == "wrote" and entry["file"].endswith("breadboard.md"))
        self.assertEqual(sheet_entry["since"], TIME_A)
        self.assertEqual(sheet_entry["since"], record(project)["base"]["at"])


if __name__ == "__main__":
    unittest.main()
