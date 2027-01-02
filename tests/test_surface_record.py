"""
The breadboard's record (P1892, #2709): the cited body and thickness of Pololu's 400-point board, which spark's drawing of
Wokwi's half board stands for, and `SurfaceRecord`, the small value that reads them (scripts/spark/layout/surface_record.py).

    python3 -m unittest tests.test_surface_record
"""

import copy
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401
from older_sheet import setUpModule, tearDownModule  # noqa: E402,F401  the sheets these tests were written for
import test_wire_routing  # noqa: E402
from test_edit_layout import copied  # noqa: E402
from test_hole_and_step import edit_pin_a  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.breadboard import board_marks, breadboard_kind, label_measure, planned_layout, sheet, wire_routing  # noqa: E402
from platform_base.core.errors import SparkError  # noqa: E402
from spark.layout import surface_record  # noqa: E402
from spark.sourcing import part_records  # noqa: E402

XIAO = ROOT / "tests" / "data" / "breadboard" / "button-light-xiao"


def in_store():
    return mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()})


class TheRecordTest(unittest.TestCase):
    def test_the_half_board_s_record_loads_and_cites_its_drawing(self):
        with in_store():
            record = part_records.load("pololu-4000")
        self.assertEqual((record["body_mm"]["width"], record["body_mm"]["height"], record["physical"]["thickness_mm"]),
                         (82.1, 53.0, 8.3))
        drawing = record["documents"]["pololu-4000-drawing"]
        self.assertRegex(drawing["sha256"], re.compile(r"^[0-9a-f]{64}$"))
        self.assertEqual(record["body_mm"]["cites"]["document"], "pololu-4000-drawing")


class TheBoardRecordTest(unittest.TestCase):
    """`SurfaceRecord.of` reads a loaded record and nothing else: no default, and its own code for a body it cannot use."""

    @classmethod
    def setUpClass(cls):
        with in_store():
            cls.record = part_records.load("pololu-4000")

    def test_it_reads_the_body_and_the_thickness(self):
        self.assertEqual(surface_record.SurfaceRecord.of(self.record), ("pololu-4000", 82.1, 53.0, 8.3, None))  # P2037 PR 7a-2: the relief is the breadboard's to set (`planned_layout.record_of`)

    def test_a_record_with_no_physical_gives_no_thickness(self):
        record = {key: value for key, value in self.record.items() if key not in ("physical", "physical_proof")}
        self.assertIsNone(surface_record.SurfaceRecord.of(record).thickness_mm)

    def test_a_body_of_width_0_is_refused_with_its_own_code(self):
        record = copy.deepcopy(self.record)
        record["body_mm"]["width"] = 0
        with self.assertRaises(SparkError) as refused:
            surface_record.SurfaceRecord.of(record)
        self.assertEqual(refused.exception.code, "surface_record_broken")
        self.assertIn("pololu-4000", refused.exception.fix)


class TheProjectsCopyTest(unittest.TestCase):
    """The record is loaded with the project, so a copy in the project's parts/ wins with no code (A2), and a copy that
    cannot be read stops the plan with surface_record_broken and the record's id (A3)."""

    def project_with(self, text):
        folder = Path(tempfile.mkdtemp()) / "button-light-xiao"
        shutil.copytree(XIAO, folder)
        (folder / "parts").mkdir(exist_ok=True)
        (folder / "parts" / "pololu-4000.json").write_text(text)
        return folder

    def test_a_project_s_own_copy_of_another_width_changes_the_body_in_the_same_process(self):
        with in_store():
            record = part_records.load("pololu-4000")
        record["body_mm"]["width"] = 100
        folder = self.project_with(json.dumps(record))
        with in_store():
            layout = sheet._plan_layout(sheet._read_build(folder / "requirements.json"))
        box = board_marks.BoardMarks(layout.geometry.surface, board_marks.BoardPalette.load().sizes,
                                     label_measure.PxLabelMeasure(7)).box()
        self.assertAlmostEqual(box.right - box.left, 377.95, delta=0.01)

    def test_a_body_narrower_than_the_holes_stops_the_plan_with_surface_record_broken(self):
        with in_store():
            record = part_records.load("pololu-4000")
        record["body_mm"]["width"] = 10
        folder = self.project_with(json.dumps(record))
        with in_store(), self.assertRaises(SparkError) as refused:
            sheet._plan_layout(sheet._read_build(folder / "requirements.json"))
        self.assertEqual(refused.exception.code, "surface_record_broken")
        self.assertIn("smaller than the span of the holes", str(refused.exception))

    def test_a_broken_copy_in_the_project_stops_the_plan_with_surface_record_broken(self):
        folder = self.project_with("{ not json")
        with in_store(), self.assertRaises(SparkError) as refused:
            sheet._plan_layout(sheet._read_build(folder / "requirements.json"))
        self.assertEqual(refused.exception.code, "surface_record_broken")
        self.assertIn("pololu-4000", str(refused.exception))


class TheWiresInsideTest(unittest.TestCase):
    """P2029 (#2876), on the LED project: the router's grid ends strictly inside the body, so a wire leaves the board only where
    no track inside is free, and the scene counts its pieces past the edge."""

    @classmethod
    def setUpClass(cls):
        cls.layout, cls.bodies, _ = test_wire_routing.routed("button-light-xiao")
        cls.surface = cls.layout.geometry.surface
        cls.marks = board_marks.BoardMarks(cls.surface, board_marks.BoardPalette.load().sizes, label_measure.PxLabelMeasure(7))
        cls.obstacles = cls.marks.obstacles(cls.bodies)
        cls.box = cls.marks.box()
        cls.routings = {member: planned_layout.TRACK_ROUTER_OF[member].routing(cls.layout, cls.obstacles)
                        for member in planned_layout.TRACK_ROUTINGS}

    def test_every_wire_point_lies_inside_the_body_wherever_a_track_inside_is_free_with_every_routing(self):
        # the points, not the stroke: a point strictly inside can still have its 2 px under-stroke reach 0.45 px past the edge.
        # A wire with a point outside is one the scene counts in `off_board_pieces`, and no other
        for member in planned_layout.TRACK_ROUTINGS:
            scene = planned_layout.scene_maker_for(member).make(self.layout)
            past = scene.off_board_pieces()
            for one in scene.jumpers:
                outside = [(x, y) for x, y in one.path.points
                           if not (self.box.left < x < self.box.right and self.box.top < y < self.box.bottom)]
                with self.subTest(member=member, step=one.jumper.step):
                    self.assertEqual(bool(outside), past[one.jumper.step] > 0)
                    self.assertGreaterEqual(past[one.jumper.step], 0)
                    if member != planned_layout.ONE_PASS:
                        self.assertEqual(outside, [])  # the sheet's rail-crossing finds a track inside for every wire

    def test_the_led_project_runs_no_wire_past_the_edge_with_any_routing(self):
        # the walled end of test_wire_routing pins the case where a wire does (its note and its count)
        for member in planned_layout.TRACK_ROUTINGS:
            with self.subTest(member):
                scene = planned_layout.scene_maker_for(member).make(self.layout)
                self.assertEqual(set(scene.off_board_pieces().values()), {0})
                self.assertFalse([note for note in scene.wire_notes() if "past the board's edge" in note])

    def test_no_wire_goes_undrawn_that_main_draws(self):
        for member in planned_layout.TRACK_ROUTINGS:
            scene = planned_layout.scene_maker_for(member).make(self.layout)
            with self.subTest(member=member):
                self.assertEqual(breadboard_kind.NoWayJumpers(scene).findings(), [])
                self.assertEqual({one.path.fallback for one in scene.jumpers} & {wire_routing.NO_WAY}, set())

    #: The nine holes where the LED's pin A was checked for pills and captions (test_wire_pills): each keeps its way, as on main.
    NINE = ("9b.f", "10b.f", "11b.f", "11b.i", "17t.c", "19t.a", "11t.a", "17t.b", "19t.b")

    def test_each_of_the_nine_moves_of_the_led_s_pin_a_keeps_its_way(self):
        for hole in self.NINE:
            with self.subTest(hole):
                self.assertEqual(edit_pin_a(copied("button-light-xiao"), hole), 0)  # a copy each, as test_wire_pills moves it

    def test_the_grid_ends_one_cell_inside_the_body(self):
        grid = self.routings[planned_layout.ONE_PASS].grid
        for cell, step in ((grid.low, 1), (grid.high, -1)):
            for axis in (0, 1):
                inside, past = list(cell), list(cell)
                past[axis] -= step
                self.assertFalse(grid.outside(tuple(inside)), cell)
                self.assertTrue(grid.outside(tuple(past)), cell)


if __name__ == "__main__":
    unittest.main()
