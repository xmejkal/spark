"""
P1500 S1b PR 1: the perfboard as a `SurfaceKind`. `show-layout --surface perfboard` draws the bare board as data: every
hole free, no part, no join, one step, the note that no part is placed and the two assumptions. A part edit on it is
refused, the breadboard build is not stopped by its entry, and a board whose record is gone is refused, not crashed on.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_perfboard_kind
"""

import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import layout  # noqa: E402
from spark.breadboard import planned_layout  # noqa: E402
from spark.layout import surface_kind  # noqa: E402
from spark.layout.edit_layout import save  # noqa: E402
from spark.layout.kind_for import SURFACE_KINDS, surface_of  # noqa: E402
from spark.layout.layout_edits import LayoutEdits, SurfaceEdits  # noqa: E402
from spark.layout.surface_kind import SurfaceRef  # noqa: E402
from spark.perfboard.perfboard_kind import PerfboardSurfaceKind  # noqa: E402
from test_show_layout import schema_errors  # noqa: E402

DATA = ROOT / "tests" / "data"
RECORD_ID = "dfrobot-fit0193"


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}), contextlib.redirect_stdout(out), \
            contextlib.redirect_stderr(err):
        code = layout.main(argv)
    return code, out.getvalue(), err.getvalue()


def project_with_a_perfboard(surfaces=None, with_record=True):
    """A scratch copy of button-light, the board's record in its parts/ and the layout record naming the perfboard."""
    project = Path(tempfile.mkdtemp()) / "button-light"
    shutil.copytree(DATA / "breadboard" / "button-light", project)
    if with_record:
        (project / "parts").mkdir(exist_ok=True)
        shutil.copy(DATA / "perfboard" / (RECORD_ID + ".json"), project / "parts")
    save(project, LayoutEdits({"perfboard": SurfaceEdits("perfboard", RECORD_ID, ())} if surfaces is None else surfaces))
    return project


class TheShowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.project = project_with_a_perfboard()
        cls.code, out, _ = run_cli(["show", "--project", str(cls.project), "--surface", "perfboard", "--holes", "all", "--json"])
        cls.envelope = json.loads(out)
        cls.data = cls.envelope["data"]

    def test_the_bare_board_holds_every_hole_free_and_no_part_no_join(self):
        data = self.data
        self.assertEqual((self.code, self.envelope["status"]), (0, "ok"))
        self.assertEqual((len(data["holes"]), data["parts"], data["joins"], data["edits"]), (1004, [], [], []))
        self.assertTrue(all(hole["taken_by"] is None for hole in data["holes"]))
        self.assertEqual(data["holes"][0], {"name": "a1", "group": "a1", "at": [20.976, 21.732], "taken_by": None})

    def test_the_surface_is_the_one_with_its_record_and_the_steps_are_one(self):
        self.assertEqual(self.data["surface"], {"id": "perfboard", "kind": "perfboard", "record": RECORD_ID})
        self.assertEqual(self.data["steps"], [{"number": 1, "words": (
            "Lay the ProtoBoard Pro - Double Sided (100x75mm) (dfrobot-fit0193) on the bench, front face up: "
            "rows a to z from the top, columns 1 to 36 from the left.")}])

    def test_the_scene_meets_the_schema_and_lists_the_other_surface(self):
        self.assertEqual(schema_errors(self.data, surface_kind.SCENE_SCHEMA), [])
        self.assertEqual(self.data["surfaces"], ["breadboard"])

    def test_the_note_says_no_part_is_placed_and_the_assumptions_are_two(self):
        self.assertEqual([note["code"] for note in self.envelope["notes"]], ["not_placed"])
        self.assertIn("no same-pins check ran", self.envelope["notes"][0]["sentence"])
        self.assertEqual(len(self.envelope["assumptions"]), 2)

    def test_the_text_view_says_the_board_holds_no_part(self):
        code, out, _ = run_cli(["show", "--project", str(self.project), "--surface", "perfboard"])
        self.assertEqual(code, 0)
        self.assertIn("perfboard: 0 parts, 0 joins, 0 holes taken", out)
        self.assertIn("spark places no part on a perfboard yet", out)

    def test_with_svg_the_picture_is_the_bare_board_and_its_view_box(self):
        code, out, _ = run_cli(["show", "--project", str(self.project), "--surface", "perfboard", "--svg", "--json"])
        data = json.loads(out)["data"]
        self.assertEqual(code, 0)
        self.assertEqual(data["view_box"], [-14, -14, 405.953, 311.465])
        self.assertTrue(data["svg"].startswith("<svg"))
        self.assertEqual(data["svg"].count("<circle"), 1004)
        self.assertEqual(schema_errors(data, surface_kind.SCENE_SCHEMA), [])

    def test_the_breadboard_scene_of_the_same_project_lists_the_perfboard(self):
        code, out, _ = run_cli(["show", "--project", str(self.project), "--json"])
        self.assertEqual((code, json.loads(out)["data"]["surfaces"]), (0, ["perfboard"]))

    def test_a_second_perfboard_works_through_its_entry_s_kind(self):
        project = project_with_a_perfboard({"perfboard-2": SurfaceEdits("perfboard", RECORD_ID, ())})
        code, out, _ = run_cli(["show", "--project", str(project), "--surface", "perfboard-2", "--json"])
        data = json.loads(out)["data"]
        self.assertEqual((code, data["surface"]), (0, {"id": "perfboard-2", "kind": "perfboard", "record": RECORD_ID}))
        self.assertEqual(data["surfaces"], ["breadboard"])


class TheRefusalsTest(unittest.TestCase):
    def test_a_surface_with_no_entry_is_unknown_and_the_fix_names_layout_py_add(self):
        project = project_with_a_perfboard({})
        code, out, _ = run_cli(["show", "--project", str(project), "--surface", "perfboard", "--json"])
        found = json.loads(out)["unchecked"][0]
        self.assertEqual((code, found["code"]), (2, "unknown_surface"))
        self.assertIn("layout.py add", found["fix"])

    def test_a_board_whose_record_is_gone_is_refused_by_its_code_by_show_and_by_edit(self):
        project = project_with_a_perfboard(with_record=False)
        for argv in (["show", "--surface", "perfboard"],
                     ["edit", "--surface", "perfboard", "--part", "TactileButton", "--pin", "1.l", "--hole", "a1", "--dry-run"]):
            with self.subTest(verb=argv[0]):
                code, out, _ = run_cli(argv[:1] + ["--project", str(project)] + argv[1:] + ["--json"])
                self.assertEqual((code, json.loads(out)["unchecked"][0]["code"]), (2, "no_such_part"))

    def test_a_record_that_is_no_json_is_refused_by_its_code_not_a_crash(self):
        project = project_with_a_perfboard()
        (project / "parts" / (RECORD_ID + ".json")).write_text("{ not json")
        code, out, _ = run_cli(["show", "--project", str(project), "--surface", "perfboard", "--json"])
        self.assertEqual((code, json.loads(out)["unchecked"][0]["code"]), (2, "part_contract_broken"))

    def test_a_part_edit_on_a_perfboard_is_refused_and_nothing_is_written(self):
        project = project_with_a_perfboard()
        before = (project / ".spark" / "layout-edits.json").read_text()
        code, out, _ = run_cli(["edit", "--project", str(project), "--surface", "perfboard", "--part", "TactileButton",
                                "--pin", "1.l", "--hole", "a1", "--json"])
        envelope = json.loads(out)
        self.assertEqual((code, envelope["problems"][0]["code"]), (1, "part_not_in_plan"))
        self.assertIn("no part yet", envelope["problems"][0]["fix"])
        self.assertEqual((project / ".spark" / "layout-edits.json").read_text(), before)

    def test_the_breadboard_build_plans_as_before_with_a_perfboard_entry_in_the_record(self):
        project = project_with_a_perfboard()
        plain = Path(tempfile.mkdtemp()) / "button-light"
        shutil.copytree(DATA / "breadboard" / "button-light", plain)
        def read(folder):
            return planned_layout.read_build(folder / "requirements.json")

        planned = planned_layout.plan_in(read(project), project)
        before = planned_layout.plan_in(read(plain), plain)
        self.assertEqual(planned.planned.stopped, None)
        self.assertEqual(planned.planned.layout.parts, before.planned.layout.parts)


class TheKindTest(unittest.TestCase):
    def test_it_is_a_kind_of_the_map_and_accepts_a_perfboard_record_only(self):
        self.assertIs(SURFACE_KINDS["perfboard"], PerfboardSurfaceKind)
        self.assertTrue(PerfboardSurfaceKind.accepts({"kind": "perfboard"}))
        self.assertFalse(PerfboardSurfaceKind.accepts({"kind": "module"}))

    def test_surface_of_gives_the_entry_s_ref_else_the_id_as_its_kind(self):
        edits = LayoutEdits({"perfboard-2": SurfaceEdits("perfboard", RECORD_ID, ())})
        self.assertEqual(surface_of(edits, "perfboard-2"), SurfaceRef("perfboard-2", "perfboard", RECORD_ID))
        self.assertEqual(surface_of(edits, "breadboard"), SurfaceRef("breadboard", "breadboard", None))


if __name__ == "__main__":
    unittest.main()
