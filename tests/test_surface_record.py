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
import test_wire_routing  # noqa: E402
from test_edit_layout import copied, run_cli  # noqa: E402
from test_hole_and_step import edit_pin_a  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.breadboard import board_marks, breadboard_kind, drawing, label_measure, planned_layout, sheet, wire_pills, wire_routing  # noqa: E402
from spark.core.errors import SparkError  # noqa: E402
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
        self.assertEqual(surface_record.SurfaceRecord.of(self.record), ("pololu-4000", 82.1, 53.0, 8.3, 6.7))

    def test_it_reads_the_rails_place(self):
        self.assertEqual(surface_record.SurfaceRecord.of(self.record).rails_from_row_mm, 6.7)

    def test_a_record_with_no_rails_mm_gives_none(self):
        record = {key: value for key, value in self.record.items() if key != "rails_mm"}
        self.assertIsNone(surface_record.SurfaceRecord.of(record).rails_from_row_mm)

    def test_a_rails_place_of_0_is_refused_with_its_own_code(self):
        record = copy.deepcopy(self.record)
        record["rails_mm"]["from_row"] = 0
        with self.assertRaises(SparkError) as refused:
            surface_record.SurfaceRecord.of(record)
        self.assertEqual(refused.exception.code, "surface_record_broken")
        self.assertIn("rails_mm", refused.exception.fix)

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


class TheRailsAndWiresInsideTest(unittest.TestCase):
    """P2029 (#2876), on the LED project: the rails lie where Pololu's drawing puts them (6.7 mm from rows a and j, then one
    pitch further), the router's grid ends strictly inside the body, and so no wire leaves the board or covers a rail's line."""

    @classmethod
    def setUpClass(cls):
        cls.layout, cls.bodies, _ = test_wire_routing.routed("button-light-xiao")
        cls.surface = cls.layout.geometry.surface
        cls.marks = board_marks.BoardMarks(cls.surface, board_marks.BoardPalette.load().sizes, label_measure.PxLabelMeasure(7))
        cls.obstacles = cls.marks.obstacles(cls.bodies)
        cls.box = cls.marks.box()
        cls.routings = {member: planned_layout.TRACK_ROUTER_OF[member].routing(cls.layout, cls.obstacles)
                        for member in planned_layout.TRACK_ROUTINGS}

    def test_the_rails_lie_where_the_drawing_puts_them(self):
        rails = {hole.group: hole.y for hole in self.surface.holes if hole.group in self.surface.rails}
        for rail, y in {"tp": 16.08, "tn": 25.68, "bp": 181.92, "bn": 191.52}.items():
            self.assertAlmostEqual(rails[rail], y, delta=0.01, msg=rail)
        # derived from 6.7 mm + 2.54 mm and the body centred on the holes, never printed on the drawing: 3.29 mm
        self.assertAlmostEqual((rails["tp"] - self.box.top) / surface_record.PX_PER_MM, 3.29, delta=0.01)
        self.assertAlmostEqual((self.box.bottom - rails["bn"]) / surface_record.PX_PER_MM, 3.29, delta=0.01)

    def test_the_rail_holes_keep_their_cells(self):
        # Wokwi's px gave bp and bn the cells 18 and 19; the move leaves them (the router rounds px itself, and nothing
        # else reads a rail hole's cell), so a fresh rounding of the moved y (17 and 18) is not what they hold
        board = drawing.WokwiGeometry.load().surface
        cells = {hole.name: hole.cell for hole in board.holes}
        self.assertEqual({hole.name: hole.cell for hole in self.surface.holes}, cells)
        self.assertEqual({cells["bp.1"][1], cells["bn.1"][1]}, {18, 19})

    def test_the_63_column_board_keeps_its_rails_and_its_reach(self):
        layout, bodies, routing = test_wire_routing.routed("walk-c6")
        surface = layout.geometry.surface
        self.assertIsNone(surface.record)
        self.assertEqual({hole.group: hole.y for hole in surface.holes if hole.group in surface.rails},
                         json.loads((ROOT / "data" / "breadboards.json").read_text())["full"]["rails_y"])
        self.assertLessEqual(routing.grid.low[0], -5)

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

    def test_one_pass_runs_wires_5_6_and_9_past_the_edge_and_the_scene_and_the_note_say_so(self):
        scene = planned_layout.scene_maker_for(planned_layout.ONE_PASS).make(self.layout)
        past = scene.off_board_pieces()
        self.assertEqual({step: bool(count) for step, count in past.items()}, {5: True, 6: True, 7: False, 8: False, 9: True})
        self.assertTrue(any("runs %d piece" % past[6] in note and "past the board's edge: no track inside" in note
                            for note in scene.wire_notes()), scene.wire_notes())
        self.assertEqual(set(planned_layout.scene_maker_for(planned_layout.DEFAULT_TRACK_ROUTING).make(self.layout).off_board_pieces().values()), {0})

    def test_no_wire_covers_a_rail_s_line(self):
        reach = wire_pills.WIRE_SIZES_PX.under_stroke / 2 + board_marks.BoardPalette.load().sizes["rail_line"] / 2
        for member, routing in self.routings.items():
            for step, path in routing.paths.items():
                for (x1, y1), (x2, y2) in test_wire_routing.pieces(path.points):
                    if y1 != y2:
                        continue
                    for rail, _, line_y, left, right in self.marks.rail_lines():
                        with self.subTest(member=member, step=step, rail=rail):
                            self.assertFalse(abs(y1 - line_y) < reach and min(x1, x2) < right and max(x1, x2) > left)

    def test_every_rail_hole_s_leg_reaches_a_track(self):
        # after the move a rail's row lies on an odd cell, a track, so its leg lands one cell off it on an even one; the run
        # that the wire turns onto from its first piece is on a track nonetheless
        for member, routing in self.routings.items():
            for jumper in self.layout.jumpers:
                path = routing.paths[jumper.step]
                for hole, corner in ((jumper.one, path.points[1:2]), (jumper.other, path.points[-2:-1])):
                    if hole.group in self.surface.rails:
                        with self.subTest(member=member, step=jumper.step, hole=hole.name):
                            self.assertNotEqual(path.fallback, wire_routing.NO_WAY)
                            if len(path.points) > 2:
                                self.assertEqual(routing.grid.cell(*corner[0])[1] % 2, 1)

    def test_no_wire_goes_undrawn_that_main_draws(self):
        for member in planned_layout.TRACK_ROUTINGS:
            scene = planned_layout.scene_maker_for(member).make(self.layout)
            with self.subTest(member=member):
                self.assertEqual(breadboard_kind.NoWayJumpers(scene).findings(), [])
                self.assertEqual({one.path.fallback for one in scene.jumpers} & {wire_routing.NO_WAY}, set())

    #: The nine holes where the LED's pin A was checked for pills and captions (test_wire_pills). Five keep their way. In four a
    #: rail wire has no way: a rail's pair (2.54 mm) leaves no track between its two rows, so a wire that cannot come to the
    #: rail's hole from the board's side has none; a way between the holes or across a rail's line is P2047 (#2905).
    KEPT = ("9b.f", "10b.f", "11b.f", "11b.i", "17t.c")
    REFUSED = ("19t.a", "11t.a", "17t.b", "19t.b")

    def test_five_of_the_nine_moves_of_the_led_s_pin_a_keep_their_way(self):
        for hole in self.KEPT:
            with self.subTest(hole):
                self.assertEqual(edit_pin_a(copied("button-light-xiao"), hole), 0)  # a copy each, as test_wire_pills moves it

    def test_four_of_the_nine_are_still_refused_with_join_no_way_until_p2047(self):
        for hole in self.REFUSED:
            with self.subTest(hole):
                code, answer = run_cli(["edit", "--project", str(copied("button-light-xiao")), "--part", "LedRed5mm", "--pin", "A", "--hole", hole])
                self.assertEqual((code, [one["code"] for one in answer["problems"]]), (1, ["join_no_way"]))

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
