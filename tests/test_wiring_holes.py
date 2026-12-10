"""
P1267 (#1826): the wiring steps show their holes on every interface, and the page lists the parts to get. The holes
sentence is made once (`wiring_steps.with_holes`) and the sheet's step, the scene's step (`show-layout`, `--web`, the MCP
screen) and the page's step all say it.

    python3 -m unittest tests.test_wiring_holes
"""

import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.breadboard import sheet, wiring_steps  # noqa: E402
from spark.breadboard.breadboard_json_scene import BreadboardJsonScene  # noqa: E402
from spark.flow import page_sections  # noqa: E402
from spark.flow.write_flow_page import kept_wiring  # noqa: E402
import test_breadboard_keep as keep  # noqa: E402

DATA = ROOT / "tests" / "data" / "breadboard"
FIXTURES = ROOT / "screens" / "tests" / "fixtures"
SHEET_FILE = "breadboard.md"
HOLES = re.compile(r"^(\d+)\. (.*?)(?: Holes: (.*)\.)?$")


def sheet_steps(text):
    """{number: (words, holes or None)} of the sheet's "Steps" lines."""
    section = text.split("### Steps", 1)[1].split("###", 1)[0]
    return {int(m[1]): (m[2], m[3]) for m in map(HOLES.match, section.splitlines()) if m}


class TheSentenceTest(unittest.TestCase):
    def test_a_step_with_holes_ends_with_them_and_one_with_none_is_as_it_was(self):
        self.assertEqual(wiring_steps.with_holes("Put it in.", "e30, e32"), "Put it in. Holes: e30, e32.")
        self.assertEqual(wiring_steps.with_holes("Put it in.", None), "Put it in.")
        self.assertEqual(wiring_steps.with_holes("Put it in.", ""), "Put it in.")


class TheSceneTest(unittest.TestCase):
    """The scene's step holds `holes`, and its words end with them: the same sentence as the sheet's step."""

    def check(self, project, fixture):
        requirements = DATA / project / "requirements.json"
        with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}):
            read = sheet._read_build(requirements)
            planned = sheet._planned_alone(read)
            said = sheet_steps(sheet.sheet(requirements, read=read, planned=planned))
        scene = BreadboardJsonScene().render(planned.layout, read.steps)
        self.assertEqual({step["number"]: (step["words"], step["holes"]) for step in scene["steps"]},
                         {number: (words + (" Holes: %s." % holes if holes else ""), holes) for number, (words, holes) in said.items()})
        self.assertTrue(any(step["holes"] for step in scene["steps"]))
        self.assertIsNotNone(scene["steps"][0]["holes"], "step 1, the board, gets its holes too")
        pinned = json.loads((FIXTURES / fixture).read_text())["data"]["steps"]
        self.assertEqual([(step["number"], step["words"], step["holes"]) for step in pinned],
                         [(step["number"], step["words"], step["holes"]) for step in scene["steps"]],
                         "the screens' fixture is the scene of this sheet")

    def test_the_button_light_scene_says_the_holes_of_the_sheet(self):
        self.check("button-light", "button-light.scene.json")

    def test_the_xiao_fixture_says_the_holes_of_a_xiao_sheet(self):
        self.check("button-light-xiao", "button-light-xiao.scene.json")

    def test_a_plan_that_stopped_has_steps_with_no_holes_key(self):
        with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}):
            read = sheet._read_build(DATA / "button-light" / "requirements.json")
        scene = BreadboardJsonScene().render(None, read.steps)
        self.assertTrue(all("holes" not in step for step in scene["steps"]))


class ThePageTest(unittest.TestCase):
    """The page's steps say the holes of the sheet the project holds, with the person's moves, and plan nothing again."""

    def moved_project(self):
        """The XIAO project, built, with a person's move in breadboard.json, and its sheet written again (it keeps the move)."""
        project = keep.new_project(keep.FULL)
        keep.build(project)
        keep.edit(project, keep.move("TactileButton", dx=3 * keep.PITCH_PX))
        keep.build(project)
        return project

    def sheet_of(self, project):
        return sheet_steps((project / SHEET_FILE).read_text())

    def test_each_step_of_a_project_with_a_move_ends_with_the_holes_of_its_sheet_step(self):
        project = self.moved_project()
        said = self.sheet_of(project)
        fresh = sheet_steps(self.fresh_sheet())
        steps = kept_wiring(project).steps
        self.assertEqual(dict(steps), {number: words + (" Holes: %s." % holes if holes else "") for number, (words, holes) in said.items()})
        self.assertTrue(any(holes for _, holes in said.values()))
        self.assertNotEqual({n: h for n, (_, h) in said.items()}, {n: h for n, (_, h) in fresh.items()}, "the move changes a step's holes")

    def fresh_sheet(self):
        project = keep.new_project(keep.FULL)
        keep.build(project)
        return (project / SHEET_FILE).read_text()

    def test_a_sheet_of_other_words_or_no_sheet_gives_steps_with_no_holes_and_the_page_is_still_made(self):
        project = self.moved_project()
        written = (project / SHEET_FILE).read_text()
        (project / SHEET_FILE).write_text(written.replace("1. Put the board", "1. Set the board"))
        steps = dict(kept_wiring(project).steps)
        self.assertNotIn("Holes:", steps[1])
        self.assertIn("Holes:", steps[2])
        (project / SHEET_FILE).unlink()
        wiring = kept_wiring(project)
        self.assertTrue(wiring.steps and all("Holes:" not in words for _, words in wiring.steps))

    def test_the_parts_to_get_are_the_breadboard_then_each_part_of_the_sheet_s_table(self):
        project = self.moved_project()
        table = [[cell.strip() for cell in line.strip("|").split("|")] for line in (project / SHEET_FILE).read_text().partition("| --- |")[2].splitlines()[1:]
                 if line.startswith("|")]
        expected = ["a breadboard and jumper wires"] + ["%s × %s" % (row[0], row[1]) for row in table if row[0]]
        parts = kept_wiring(project).parts
        self.assertEqual(list(parts), expected)
        self.assertGreater(len(parts), 3)
        self.assertFalse(any("supply" in part for part in parts), "no supply row")
        text = page_sections.WiringHtmlSection().text(kept_wiring(project), False)
        self.assertLess(text.index("Get these before the first step"), text.index('<ol id="steps">'))
        for part in parts:
            self.assertIn("<li>%s</li>" % page_sections._text(part), text)


if __name__ == "__main__":
    unittest.main()
