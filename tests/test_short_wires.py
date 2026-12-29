"""
The rules that keep a breadboard's wires short: the near side, the nearest rail and the nearest ground pin.

    python3 -m unittest tests.test_short_wires
"""

import collections
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from spark.breadboard import planned_layout, short_wires, wiring_steps  # noqa: E402
from spark.breadboard.bench_changes import WiringLog  # noqa: E402
from spark.design.circuit_ends import BOARD, PART, RESISTOR  # noqa: E402
from spark.layout.layout_edits import JoinEdit  # noqa: E402
from spark.layout.surface import Hole  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "data" / "breadboard"
End = collections.namedtuple("End", "kind component pin")
Point = collections.namedtuple("Point", "ends")
Box = collections.namedtuple("Box", "left top right bottom")


def point(*ends):
    return Point([End(BOARD if one == "board" else RESISTOR if one[0] == "R" else PART, one, pin) for one, pin in ends])


def side(end):
    """The board of these tests: its pins whose name starts with t are above the gap."""
    return end.pin[0]


class TheNearSideTest(unittest.TestCase):
    LED = [point(("board", "t1"), ("R1", "1")), point(("LED", "A"), ("R1", "2")), point(("board", "t2"), ("LED", "K"))]

    def test_a_part_goes_where_its_board_pins_are_also_through_a_resistor(self):
        self.assertEqual(short_wires.near_side("LED", self.LED, side), "t")
        self.assertEqual(short_wires.near_side("LED", self.LED[:2], side), "t")

    def test_a_tie_and_a_part_with_no_board_pin_have_no_side(self):
        both = [point(("board", "t1"), ("LED", "A")), point(("board", "b1"), ("LED", "K"))]
        self.assertIsNone(short_wires.near_side("LED", both, side))
        self.assertIsNone(short_wires.near_side("LED", [point(("LED", "A"), ("Button", "B"))], side))


class TheRunTest(unittest.TestCase):
    ONE, OTHER = Hole("5b.f", 40, 50, "5b", 5), Hole("bp.5", 60, 90, "bp", 0)

    def test_a_body_over_the_first_hole_s_column_adds_the_way_to_its_nearer_edge(self):
        self.assertEqual(short_wires.run_px(self.ONE, self.OTHER, []), 60)
        self.assertEqual(short_wires.run_px(self.ONE, self.OTHER, [Box(10, 60, 45, 80)]), 65)
        self.assertEqual(short_wires.run_px(self.ONE, self.OTHER, [Box(10, 0, 45, 40), Box(41, 60, 45, 80)]), 60)  # not between, not over it

    def test_a_rail_with_no_free_hole_is_never_the_nearest(self):
        self.assertEqual(short_wires.rail_run("bp", [self.ONE], [self.OTHER], []), 60)
        self.assertEqual(short_wires.rail_run("tp", [self.ONE], [self.OTHER], []), float("inf"))


class ThePlannedBoardTest(unittest.TestCase):
    @staticmethod
    def layout(fixture):
        return planned_layout.plan_layout(planned_layout.read_build(FIXTURES / fixture / "requirements.json"))

    def test_the_led_lies_beside_the_xiao_s_ground_with_its_free_holes_behind_its_legs(self):
        layout = self.layout("button-light-xiao")
        holes = {part.id: {pin: hole.name for pin, hole in part.holes.items()} for part in layout.parts}
        self.assertEqual(holes["board"]["GND"][-3:-1], "t.")
        self.assertEqual(holes["LedRed5mm"], {"A": "17t.e", "C": "18t.e"})
        self.assertEqual(holes["R1"], {"1": "23t.d", "2": "17t.d"})  # a resistor keeps its own turn, its far leg away from the board
        self.assertEqual({jumper.other.group for jumper in layout.jumpers if jumper.role == "ground"}, {"tn"})

    def test_the_button_keeps_its_wired_legs_on_the_near_side(self):
        button = next(part for part in self.layout("button-light-xiao").parts if part.id == "TactileButton")
        self.assertEqual({button.holes[pin].group[-1] for pin in ("1.l", "2.l")}, {"t"})

    def test_a_board_with_two_ground_pins_uses_the_one_beside_the_rail(self):
        layout = self.layout("walk-c6")
        ground = {jumper.step: jumper for jumper in layout.jumpers if jumper.role == "ground"}
        board = next(part for part in layout.parts if part.id == "board")
        self.assertEqual({jumper.other.group for jumper in ground.values()}, {"tn"})
        self.assertIn(board.holes["GND2"].group, {jumper.one.group for jumper in ground.values()})
        self.assertEqual(layout.geometry.part(board.type)["ground"], "GND2")  # the sheet names the pin it drew

    def test_a_board_with_one_usable_ground_pin_keeps_it(self):
        layout = self.layout("epaper")
        self.assertEqual(layout.geometry.part(next(part for part in layout.parts if part.id == "board").type)["ground"], "GND2")


class TheWayThatIsPickedTest(unittest.TestCase):
    """The rules for short wires never cost a person what they have: a board that can be drawn, holes that are wired, or an edit."""

    def setUp(self):
        self.walk = planned_layout.read_build(FIXTURES / "walk-c6" / "requirements.json")

    def test_a_board_that_the_rules_find_no_room_for_is_laid_without_them(self):
        read = planned_layout.read_build(FIXTURES / "button-light-xiao" / "requirements.json")
        order = wiring_steps.BreadboardSteps(["board", "LedRed5mm", "TactileButton"], read.steps.points, read.steps.display_names)
        read = read._replace(steps=order)
        plain, short = [planned_layout._plan_way(way, read) for way in planned_layout.ways(read)]
        self.assertEqual((short.layout, short.stopped.code), (None, "no_hole_left"))  # else this case shows nothing
        self.assertEqual(planned_layout.plan_layout(read).jumpers, plain.layout.jumpers)

    def test_a_wired_board_keeps_every_hole(self):
        older = planned_layout._plan_way(planned_layout.ways(self.walk)[0], self.walk).layout
        self.assertNotEqual(planned_layout.plan_layout(self.walk).jumpers, older.jumpers)
        wired = WiringLog([], [(jumper.one.name, jumper.other.name) for jumper in older.jumpers])
        self.assertEqual(planned_layout.plan_once(self.walk, None, wired).layout.jumpers, older.jumpers)

    def test_an_edit_that_holds_a_jumper_on_the_other_rail_is_kept(self):
        planned = planned_layout.plan_once(self.walk, join_edits=[JoinEdit(("e-paper GND", "GND rail"), ("48b.g", "bn.22"))])
        self.assertEqual((planned.not_kept, planned.edit_findings), ([], {}))
        self.assertIn(("48b.g", "bn.22"), [(jumper.one.name, jumper.other.name) for jumper in planned.layout.jumpers])


if __name__ == "__main__":
    unittest.main()
