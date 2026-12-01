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

from spark.breadboard.drawing import BreadboardHoleLedger, WokwiGeometry  # noqa: E402
from spark.breadboard.spacing import BodyBox, LegsClear  # noqa: E402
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
    """The PO's case: pin A at 19b.f put wire 5 in 13b.f, between the button's pins, and the picture did not draw it."""

    def test_wire_5_takes_a_hole_of_row_13b_that_is_not_13b_f_and_is_drawn(self):
        project = copied("button-light-xiao")
        self.assertEqual(edit_pin_a(project, "19b.f"), 0)
        scene = shown(project)
        start, goal = holes_of_step(scene, 5)
        self.assertEqual(start, "4b.j")
        self.assertTrue(goal.startswith("13b.") and goal != "13b.f", goal)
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


if __name__ == "__main__":
    unittest.main()
