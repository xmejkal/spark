"""
P1267 (#1826): the wiring steps show their holes on every interface, and the page lists the parts to get. The holes
sentence is made once (`wiring_steps.with_holes`) and the sheet's step, the scene's step (`show-layout`, `--web`, the MCP
screen) and the page's step all say it.

    python3 -m unittest tests.test_wiring_holes
"""

import html
import json
import os
import re
import subprocess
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
from spark.flow import page_sections, write_flow_page  # noqa: E402
from spark.core import privacy  # noqa: E402
from spark.flow.flow_page import FlowPage  # noqa: E402
from spark.flow.write_flow_page import kept_pictures, kept_wiring, write_kept_page, write_page  # noqa: E402
import test_breadboard_keep as keep  # noqa: E402

DATA = ROOT / "tests" / "data" / "breadboard"
FIXTURES = ROOT / "screens" / "tests" / "fixtures"
SHEET_FILE = "breadboard.md"
HOLES = re.compile(r"^(\d+)\. (.*?)(?: Holes: (.*)\.)?$")
#: The jumper of a step's holes: "from j14 to f47", alone or after "e30, then ".
JUMPER = re.compile(r"(?:^|, then )from (.+?) to (.+)$")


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
        # P1267 PR 2: `from` and `to` are the two holes of the step's "from X to Y", null for a step with no jumper
        held = {number: JUMPER.search(holes or "") for number, (_, holes) in said.items()}
        self.assertEqual({step["number"]: (step["from"], step["to"]) for step in scene["steps"]},
                         {number: found.groups() if found else (None, None) for number, found in held.items()})
        self.assertTrue(any(held.values()))
        pinned = json.loads((FIXTURES / fixture).read_text())["data"]["steps"]
        self.assertEqual([(step["number"], step["words"], step["holes"], step["from"], step["to"]) for step in pinned],
                         [(step["number"], step["words"], step["holes"], step["from"], step["to"]) for step in scene["steps"]],
                         "the screens' fixture is the scene of this sheet")

    def test_the_button_light_scene_says_the_holes_of_the_sheet(self):
        self.check("button-light", "button-light.scene.json")

    def test_the_xiao_fixture_says_the_holes_of_a_xiao_sheet(self):
        self.check("button-light-xiao", "button-light-xiao.scene.json")

    def test_a_plan_that_stopped_has_steps_with_no_holes_key(self):
        with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}):
            read = sheet._read_build(DATA / "button-light" / "requirements.json")
        scene = BreadboardJsonScene().render(None, read.steps)
        self.assertTrue(all("holes" not in step and "from" not in step and "to" not in step for step in scene["steps"]))


class ThePageTest(unittest.TestCase):
    """The page's steps say the holes of the plan that the sheet, show-layout, `--web` and the MCP server use (`planned_layout.plan_in`), with the person's moves."""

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
        self.assertEqual({step.number: step.words for step in steps}, {number: words + (" Holes: %s." % holes if holes else "") for number, (words, holes) in said.items()})
        self.assertTrue(any(holes for _, holes in said.values()))
        self.assertNotEqual({n: h for n, (_, h) in said.items()}, {n: h for n, (_, h) in fresh.items()}, "the move changes a step's holes")

    def test_a_jumper_step_of_the_page_holds_the_from_and_to_of_the_sheet_s_holes(self):
        project = self.moved_project()
        said = self.sheet_of(project)
        wiring = kept_wiring(project)
        html_text = page_sections.WiringHtmlSection().text(wiring, False)
        jumpers = 0
        for step in wiring.steps:
            held = JUMPER.search(said[step.number][1] or "")
            self.assertEqual((step.from_hole, step.to_hole), held.groups() if held else (None, None))
            item = html_text.split('<li id="step-%d"' % step.number)[1].split("</li>")[0]
            if held:
                self.assertIn('<dl class="from-to"><div><dt>From</dt><dd>%s</dd></div><div><dt>To</dt><dd>%s</dd></div></dl>' % tuple(map(html.escape, held.groups())), item)
            else:
                self.assertNotIn("from-to", item)
            jumpers += bool(held)
        self.assertGreater(jumpers, 0)

    def test_a_masked_page_keeps_the_steps_and_the_page_still_renders_them(self):
        wiring = kept_wiring(self.moved_project())
        page = FlowPage("t", [], None, [], (), wiring)
        mask = privacy.Privacy.of(Path("/nowhere/project"), Path("/nowhere/store"), Path("/nowhere/home"), ("a-secret",))
        masked = write_flow_page.masked_page(page, mask, mask)
        self.assertEqual(masked.wiring.steps, wiring.steps)  # a plain tuple equals the PageStep
        self.assertIn('<dl class="from-to">', page_sections.WiringHtmlSection().text(masked.wiring, False))

    def test_the_from_to_boxes_are_two_bordered_boxes_side_by_side_shown_on_the_target_only(self):
        """P1267 PR 2, the Chrome look: a grid of the label over the hole, two columns, borders from the page's own line color."""
        style = page_sections.WiringHtmlSection.STYLE
        self.assertIn("#steps>li:target .from-to{display:grid;grid-template-columns:1fr 1fr", style)
        self.assertIn(".from-to div{padding:8px 12px;border:1px solid var(--line);border-radius:var(--radius-frame)}", style)
        self.assertIn("color:var(--muted)", style.split(".from-to dt{", 1)[1].split("}", 1)[0])
        self.assertIn("#steps>li .nav,#steps>li .from-to{display:none}", style)

    def fresh_sheet(self):
        project = keep.new_project(keep.FULL)
        keep.build(project)
        return (project / SHEET_FILE).read_text()

    def test_right_after_a_build_the_page_says_the_holes_of_the_sheet(self):
        project = keep.new_project(keep.FULL)
        keep.build(project)
        said = self.sheet_of(project)
        self.assertEqual({step.number: step.words for step in kept_wiring(project).steps}, {n: words + (" Holes: %s." % holes if holes else "") for n, (words, holes) in said.items()})

    def test_after_a_move_with_no_rebuild_the_page_says_the_holes_show_layout_says(self):
        """The sheet is stale then, and the page follows the plan the interfaces use, not the sheet's file."""
        project = keep.new_project(keep.FULL)
        keep.build(project)
        keep.edit(project, keep.move("TactileButton", dx=3 * keep.PITCH_PX))
        with tempfile.TemporaryDirectory() as store:
            done = subprocess.run([sys.executable, "scripts/layout.py", "show", "--project", str(project), "--json"], cwd=str(ROOT),
                                  capture_output=True, text=True, timeout=120, env=dict(os.environ, SPARK_HOME=store))
        shown = {step["number"]: step["words"] for step in json.loads(done.stdout)["data"]["steps"]}
        self.assertTrue(any("Holes:" in words for words in shown.values()), done.stderr[-500:])
        self.assertEqual({step.number: step.words for step in kept_wiring(project).steps}, shown)
        self.assertNotEqual(shown, {n: words + (" Holes: %s." % holes if holes else "") for n, (words, holes) in self.sheet_of(project).items()})

    def test_with_no_sheet_the_page_still_says_the_holes(self):
        project = self.moved_project()
        (project / SHEET_FILE).unlink()
        self.assertTrue(any("Holes:" in words for words in (step.words for step in kept_wiring(project).steps)))

    def test_a_part_with_no_name_is_printed_as_none_in_the_sheet_and_left_out_of_the_page_list(self):
        rows = sheet.parts_rows({"id": "b"}, [], {}, {}, None)
        self.assertEqual(sheet._parts_table({"id": "b"}, [], {}, {}, None)[2], "| 1 | None | the board |  |")
        self.assertEqual(sheet.page_parts(rows), ["a breadboard and jumper wires"])

    def test_the_page_says_a_part_by_its_real_name_and_no_component_name_stands_in_the_wiring_section(self):
        """P1267 PR 2: the steps and the lines before power name the parts as a person does; a code name is for the developer fold."""
        project = keep.new_project(keep.FULL)
        keep.build(project)
        section = page_sections.WiringHtmlSection().text(kept_wiring(project), False)
        self.assertNotIn("TactileButton", section)
        self.assertNotIn("LedRed5mm", section)
        self.assertIn("6x6 mm tactile push button", section)
        self.assertIn("Kingbright L-7113ID 5 mm red LED", section)

    def test_the_page_a_build_writes_is_the_page_flow_py_page_writes(self):
        """A: `write_kept_page` (the build's) and `write_page` (flow.py page) go through `kept_wiring`: the same parts list, the same holes."""
        project = self.moved_project()
        tabs = [(picture.title, picture.svg, None) for picture in kept_pictures(project)]
        built = write_kept_page(project, tabs)[0].read_text()
        self.assertIn("Parts for the steps below", built)
        self.assertIn(" Holes: ", built)
        wiring = lambda text: text[text.index('<section id="wiring">'):text.index("</section>", text.index('<section id="wiring">'))]  # noqa: E731  the pictures differ (the tabs here have no tsci drawing)
        self.assertEqual(wiring(write_page(project).path.read_text()), wiring(built))

    def test_a_picture_older_than_a_kept_move_says_so_and_a_fresh_one_does_not(self):
        """B: a move with no build since leaves breadboard.svg from the last build, and the page says it instead of "find the holes there"."""
        project = self.moved_project()
        fresh = page_sections.WiringHtmlSection().text(kept_wiring(project), True)
        self.assertIn("find the holes there", fresh)
        self.assertNotIn("from the last build", fresh)
        later = (project / "breadboard.json").stat().st_mtime + 10
        os.utime(project / "breadboard.json", (later, later))
        old = page_sections.WiringHtmlSection().text(kept_wiring(project), True)
        self.assertIn("from the last build", old)
        self.assertNotIn("find the holes there", old)
        record = project / ".spark" / "layout-edits.json"  # edit-layout's record counts too
        os.utime(project / "breadboard.json", (later - 100, later - 100))
        record.parent.mkdir(exist_ok=True)
        record.write_text("{}")
        os.utime(record, (later, later))
        self.assertIn("from the last build", page_sections.WiringHtmlSection().text(kept_wiring(project), True))

    def test_the_parts_to_get_are_the_breadboard_then_each_part_of_the_sheet_s_table(self):
        project = self.moved_project()
        table = [[cell.strip() for cell in line.strip("|").split("|")] for line in (project / SHEET_FILE).read_text().partition("| --- |")[2].splitlines()[1:]
                 if line.startswith("|")]
        expected = ["a breadboard and jumper wires"] + ["%s × %s" % (row[0], row[1]) for row in table if row[0]]
        parts = kept_wiring(project).parts_lines
        self.assertEqual(list(parts), expected)
        self.assertGreater(len(parts), 3)
        self.assertFalse(any("supply" in part for part in parts), "no supply row")
        text = page_sections.WiringHtmlSection().text(kept_wiring(project), False)
        self.assertLess(text.index("Parts for the steps below"), text.index('<ol id="steps">'))
        for part in parts:
            self.assertIn("<li>%s</li>" % page_sections._text(part), text)


if __name__ == "__main__":
    unittest.main()
