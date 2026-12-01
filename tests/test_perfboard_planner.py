"""
P1359 S2 PR 2: the perfboard's placement. `BodyOnBoard` and `BodiesApart`, the two rules of a place that the perfboard asks
besides the layout library's four, `PerfboardPlanner`, which puts each part of a build on the pads of the FIT0193 by first fit,
and `PerfboardSteps`, one step to lay the board and one for each part.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_perfboard_planner
"""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.breadboard import drawing  # noqa: E402
from spark.breadboard.spacing import BodyBox  # noqa: E402
from spark.layout.placement import NotHereResult, Place, PlaceHoles  # noqa: E402
from spark.perfboard.perfboard_planner import BODY_GAP_PX, BodiesApart, BodyOnBoard  # noqa: E402
from spark.perfboard.perfboard_surface import PITCH_PX, PerfboardSurfaceMaker  # noqa: E402

DATA = ROOT / "tests" / "data"
RECORD = json.loads((DATA / "perfboard" / "dfrobot-fit0193.json").read_text())
SURFACE = PerfboardSurfaceMaker().make(RECORD)
HOLES = {hole.name: hole for hole in SURFACE.holes}
BUTTON = drawing.WokwiGeometry.load().part("wokwi-pushbutton")


def holes_at(name, turn=0):
    """The PlaceHoles of the button's pin 1.l on pad `name`, which is all that the two rules read."""
    place = Place("1.l", HOLES[name], turn)
    return PlaceHoles(place, {"1.l": HOLES[name]}, ())


def off(side, why):
    return NotHereResult("body_off_bounds", {"side": side, "why": why})


class TheBodyOnBoardTest(unittest.TestCase):
    def test_a_body_that_crosses_the_right_edge_is_refused_and_one_inside_it_passes(self):
        rule = BodyOnBoard(SURFACE, BUTTON)
        self.assertEqual(rule.why_not(None, holes_at("a36"), None), off("left", "the board's right edge"))
        self.assertIsNone(rule.why_not(None, holes_at("a12"), None))

    def test_a_body_that_crosses_the_bottom_edge_is_told_to_move_up(self):
        self.assertEqual(BodyOnBoard(SURFACE, BUTTON).why_not(None, holes_at("z1"), None), off("up", "the board's bottom edge"))

    def test_a_body_that_crosses_the_left_or_the_top_edge_is_told_the_way_in(self):
        deep = BodyOnBoard(SURFACE, dict(BUTTON, pins={"1.l": (40, 13)}))  # its pin lies 40 px in from its left edge
        self.assertEqual(deep.why_not(None, holes_at("a1"), None), off("right", "the board's left edge"))
        low = BodyOnBoard(SURFACE, dict(BUTTON, pins={"1.l": (0, 30)}))  # its pin lies 30 px down from its top edge
        self.assertEqual(low.why_not(None, holes_at("a1"), None), off("down", "the board's top edge"))

    def test_the_body_is_the_box_of_its_turn(self):
        # turned 90 degrees the button is 45 px wide and 67 px tall: it fits in a column where it lay across the edge
        turned = Place("1.l", HOLES["a36"], 90)
        self.assertIsNone(BodyOnBoard(SURFACE, BUTTON).why_not(None, PlaceHoles(turned, {}, ()), None))


class TheBodiesApartTest(unittest.TestCase):
    def setUp(self):
        self.first = BodyBox.of_place(BUTTON, Place("1.l", HOLES["a2"], 0))
        self.rule = BodiesApart(BUTTON, [self.first])

    def test_a_body_less_than_a_pitch_from_another_is_refused_and_one_at_two_pitches_passes(self):
        # the button is 67.28 px wide, 7.008 pitches: a2 + 8 columns leaves 9.52 px, a2 + 9 leaves 19.12 px
        self.assertEqual(self.rule.why_not(None, holes_at("a10"), None).code, "body_off_bounds")
        self.assertIsNone(self.rule.why_not(None, holes_at("a11"), None))
        self.assertEqual(self.rule.why_not(None, holes_at("a9"), None).code, "body_off_bounds")  # a body over the other

    def test_the_gap_is_one_pitch_and_the_refusal_names_the_way_away(self):
        self.assertEqual(BODY_GAP_PX, PITCH_PX)
        self.assertEqual(self.rule.why_not(None, holes_at("a10"), None), off("away", "it lies within one pitch of the part before it"))

    def test_a_body_below_another_is_apart_by_the_same_gap(self):
        # the button is 45 px tall, 4.7 pitches: 5 rows down leaves 2.6 px, 6 rows down leaves 12.2 px
        self.assertEqual(self.rule.why_not(None, holes_at("f2"), None).code, "body_off_bounds")
        self.assertIsNone(self.rule.why_not(None, holes_at("g2"), None))

    def test_the_boxes_of_the_parts_placed_later_are_read_too(self):
        later = BodiesApart(BUTTON, [])
        self.assertIsNone(later.why_not(None, holes_at("a10"), None))
        later.placed.append(self.first)
        self.assertEqual(later.why_not(None, holes_at("a10"), None).code, "body_off_bounds")


if __name__ == "__main__":
    unittest.main()
