"""
P1506 (#2140): a wire's hole is never walled in by two part bodies; P1503 (#2137): both legs of a resistor go in at
one step. On temp copies of button-light-xiao.

    python3 -m unittest tests.test_hole_and_step
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from plug_towards_parts import setUpModule, tearDownModule  # noqa: E402,F401  the XIAO sheet these tests were written for
from spark.breadboard.drawing import BreadboardHoleLedger, WokwiGeometry  # noqa: E402
from spark.breadboard.spacing import BodyBox, LegsClear  # noqa: E402
from spark.breadboard import bench_changes  # noqa: E402
from spark.breadboard.wiring_steps import BreadboardSteps, StepPoint, number_seats  # noqa: E402
from test_breadboard_steps import BUTTON_LIGHT, board, numbered, pin, resistor  # noqa: E402
from test_edit_layout import copied, run_cli  # noqa: E402

GEOMETRY = WokwiGeometry.load()
NOT_DRAWN = "finds no way around the parts and is not drawn"


def edit_pin_a(project, hole):
    """The exit code of keeping the LED's pin A in `hole`."""
    code, _ = run_cli(["edit", "--project", str(project), "--part", "LedRed5mm", "--pin", "A", "--hole", hole])
    return code


def shown(project):
    code, answer = run_cli(["show", "--project", str(project), "--svg"])
    assert code == 0, code
    return answer["data"]


def holes_of_step(scene, step):
    return next(join["holes"] for join in scene["joins"] if join["step"] == step)


class ALegsClearTest(unittest.TestCase):
    PITCH = GEOMETRY.surface.pitch
    BY_NAME = {hole.name: hole for hole in GEOMETRY.surface.holes}

    def box_over(self, name, rows=1):
        """A box that covers one hole's two legs, and the legs of `rows - 1` holes below it."""
        hole = self.BY_NAME[name]
        return BodyBox(hole.x - 3, hole.y - self.PITCH * 0.75, hole.x + 3,
                       hole.y + self.PITCH * 0.75 + self.PITCH * (rows - 1))

    def test_a_hole_with_a_body_over_both_legs_is_walled_and_one_with_one_clear_leg_is_not(self):
        legs = LegsClear([self.box_over("5b.g")], self.PITCH)
        self.assertTrue(legs.walled(self.BY_NAME["5b.g"]))
        self.assertFalse(legs.walled(self.BY_NAME["5b.f"]), "the box reaches its lower leg only")
        self.assertFalse(legs.walled(self.BY_NAME["5b.i"]), "the box reaches its upper leg only")
        self.assertFalse(legs.walled(self.BY_NAME["5b.j"]))

    def test_a_rail_hole_is_never_walled(self):
        rail = next(hole for hole in GEOMETRY.surface.holes if not hole.column)
        everywhere = BodyBox(-1e6, -1e6, 1e6, 1e6)
        self.assertFalse(LegsClear([everywhere], self.PITCH).walled(rail))

    def test_the_ledger_takes_the_next_free_hole_of_a_row_when_the_first_is_walled(self):
        ledger = BreadboardHoleLedger(GEOMETRY.surface)
        ledger.keep_legs_clear(LegsClear([self.box_over("5b.g")], self.PITCH))
        self.assertEqual(ledger.claim_free_hole("5b", "a jumper").name, "5b.f")
        self.assertEqual(ledger.claim_free_hole("5b", "a jumper").name, "5b.h")

    def test_when_every_free_hole_is_walled_the_first_is_taken_and_nothing_is_refused(self):
        ledger = BreadboardHoleLedger(GEOMETRY.surface)
        ledger.keep_legs_clear(LegsClear([BodyBox(-1e6, -1e6, 1e6, 1e6)], self.PITCH))
        self.assertEqual(ledger.claim_free_hole("5b", "a jumper").name, "5b.f")

    def test_by_default_no_hole_is_walled(self):
        self.assertEqual(BreadboardHoleLedger(GEOMETRY.surface).claim_free_hole("5b", "a jumper").name, "5b.f")


class TheLedsPinAIsNeverWalledInTest(unittest.TestCase):
    """P1506's case: pin A at 19b.f put wire 5 in 13b.f, between the button's pins, and the picture did not draw it. Since P1486
    R1 keeps its far leg right of pin A, so wire 5 no longer goes there; the sweep test is the guard against a wire walled in."""

    def test_wire_5_joins_row_25b_and_is_drawn(self):
        project = copied("button-light-xiao")
        self.assertEqual(edit_pin_a(project, "19b.f"), 0)
        scene = shown(project)
        start, goal = holes_of_step(scene, 5)
        self.assertEqual(start, "4b.j")
        self.assertEqual(goal, "25b.f")  # R1 keeps its far leg right (P1486), so wire 5 joins row 25b, and 25b.f is free
        self.assertNotIn(NOT_DRAWN, scene["svg"])

    #: Positions that lost a wire on main (19b.f, 10b.g, 13b.g, 19b.g: wire 5 or wire 8) and positions the rows file
    #: names (26b.g), each swept on a fresh copy.
    SWEEP = ("10b.g", "13b.g", "19b.f", "19b.g", "20b.f", "21b.f", "22b.g", "26b.g")

    def test_a_sweep_of_the_leds_pin_a_draws_every_wire(self):
        project = copied("button-light-xiao")
        undrawn = []
        for hole in self.SWEEP:
            self.assertEqual(edit_pin_a(project, hole), 0, hole)
            if NOT_DRAWN in shown(project)["svg"]:
                undrawn.append(hole)
        self.assertEqual(undrawn, [])


class AJumperWithNoWayRefusesTheMoveTest(unittest.TestCase):
    """P1617 (#2296): the LED's pin A in a hole that walls its row in (12b.f, 12b.g and 12b.j to 30b.j) either draws every jumper or is refused with
    `join_no_way` and writes nothing. All 21 holes, on one copy: a refused edit leaves the record as it was."""

    HOLES = ("12b.f", "12b.g") + tuple("%db.j" % column for column in range(12, 31))

    def test_each_hole_draws_every_jumper_or_is_refused_for_a_jumper_with_no_way(self):
        project = copied("button-light-xiao")
        refused = []
        for hole in self.HOLES:
            code, answer = run_cli(["edit", "--project", str(project), "--part", "LedRed5mm", "--pin", "A", "--hole", hole])
            if code == 0:
                self.assertNotIn(NOT_DRAWN, shown(project)["svg"], hole)
            else:
                self.assertEqual((code, [one["code"] for one in answer["problems"]]), (1, ["join_no_way"]), hole)
                refused.append(hole)
        self.assertIn("12b.j", refused)  # the card's own hole is one that walls in
        self.assertNotIn(NOT_DRAWN, shown(project)["svg"])


class AResistorsLegsGoInTogetherTest(unittest.TestCase):
    """P1503 (#2137): "A resistor's legs go in together, so both ends belong in step 4." (the PO)"""

    def test_both_legs_of_r1_are_step_4_and_no_step_starts_with_end_2(self):
        self.assertEqual(numbered(*BUTTON_LIGHT)[3],
                         "4. Put R1 (330Ω in series with Led A), end 1, in a free row, and end 2, in the row of Led A.")
        self.assertEqual(len(numbered(*BUTTON_LIGHT)), 8)

    def test_the_numbering_gives_both_legs_one_number_and_the_next_step_does_not_count_it(self):
        numbers = [(number, seated.subject.name) for number, seated in BreadboardSteps(*BUTTON_LIGHT).numbered_seats()
                   if getattr(seated.subject, "name", "").startswith("R1")]
        self.assertEqual(numbers, [(4, "R1 end 1"), (4, "R1 end 2")])
        self.assertEqual(max(number for number, _ in BreadboardSteps(*BUTTON_LIGHT).numbered_seats()), 8)

    def test_a_leg_that_goes_to_a_rail_keeps_a_step_and_a_jumper_of_its_own(self):
        points = [StepPoint([board("GND"), pin("Btn", "B"), resistor("R1", 2)], None, True),
                  StepPoint([pin("Led", "A"), resistor("R1", 1)], None, False)]
        numbers = [(number, seated.subject.name) for number, seated in BreadboardSteps([], points).numbered_seats()]
        self.assertEqual(numbers, [(1, "board GND"), (2, "Btn B"), (3, "R1 end 2"), (4, "R1 end 1")])

    def test_the_sheet_of_xiao_has_nine_steps_and_both_pins_of_r1_carry_step_4(self):
        project = copied("button-light-xiao")
        scene = shown(project)
        self.assertEqual([step["number"] for step in scene["steps"]], list(range(1, 10)))
        self.assertIn("end 1, in a free row, and end 2, in the row of Kingbright L-7113ID 5 mm red LED A", scene["steps"][3]["words"])
        r1 = next(part for part in scene["parts"] if part["id"] == "R1")
        self.assertEqual([(one["pin"], one["step"]) for one in r1["pins"]], [("1", 4), ("2", 4)])
        self.assertEqual([join["step"] for join in scene["joins"]], [5, 6, 7, 8, 9])

    def test_a_jumper_after_the_second_leg_keeps_the_color_of_the_number_the_drawing_gave_it(self):
        points = [StepPoint([pin("Led", "A"), resistor("R1", 1)], None, False),
                  StepPoint([board("D3"), pin("Btn", "A"), resistor("R1", 2)], None, False)]
        seated = BreadboardSteps(["board", "Btn", "Led"], points).anchored()
        numbers = {seat.subject.name: number for number, seat in number_seats(seated)
                   if getattr(seat.subject, "name", "") in ("R1 end 2", "board D3")}
        self.assertEqual(numbers, {"R1 end 2": 4, "board D3": 5})
        jumper = next(step for step in bench_changes.describe(seated, {5: "green"}) if step.color)
        self.assertEqual((jumper.source, jumper.color), ("board D3", "green"))


if __name__ == "__main__":
    unittest.main()
