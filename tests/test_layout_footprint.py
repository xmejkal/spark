"""
P1237 L2 (design row 8): a part's footprint on a board of holes, its pins and its body as whole-hole offsets for each
turn and each anchor pin (`spark.layout.footprint`), and the breadboard's maker of one from px
(`spark.breadboard.part_footprint`).

    python3 -m unittest tests.test_layout_footprint
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.breadboard import drawing, part_footprint  # noqa: E402
from spark.layout.footprint import Footprint  # noqa: E402


class TheFootprintTest(unittest.TestCase):
    """A hand-made footprint of two pins, one column apart, with one hole under its body."""

    def setUp(self):
        self.footprint = Footprint({0: {"1": ({"1": (0, 0), "2": (1, 0)}, {(2, 0)}),
                                        "2": ({"1": (-1, 0), "2": (0, 0)}, {(1, 0)})},
                                    90: {"1": ({"1": (0, 0), "2": None}, set())}})

    def test_it_gives_the_offsets_from_the_anchor_it_is_asked_for(self):
        self.assertEqual(self.footprint.holes_of(0, "1"), ({"1": (0, 0), "2": (1, 0)}, frozenset({(2, 0)})))
        self.assertEqual(self.footprint.holes_of(0, "2"), ({"1": (-1, 0), "2": (0, 0)}, frozenset({(1, 0)})))

    def test_a_pin_off_the_pitch_has_no_offset(self):
        self.assertEqual(self.footprint.holes_of(90, "1"), ({"1": (0, 0), "2": None}, frozenset()))

    def test_its_turns_are_the_turns_it_holds(self):
        self.assertEqual(self.footprint.turns, (0, 90))


class TheBreadboardFootprintTest(unittest.TestCase):
    """`BreadboardFootprints` makes a footprint from a Wokwi type's px, with the pitch and the tolerance (1.5 px): a pin
    1.4 px off the pitch takes a hole, and one 1.6 px off takes none."""

    PITCH = 9.6

    def footprint(self, pins, covers=False):
        part = {"center": [20, 5], "size": [40, 10], "covers_holes": covers, "pins": pins}
        geometry = drawing.WokwiGeometry.load().with_part("hand-made", part)
        return part_footprint.BreadboardFootprints(geometry).of("hand-made")

    def test_a_pin_within_the_tolerance_of_the_pitch_gets_its_offset_and_one_past_it_none(self):
        found = self.footprint({"1": [0, 5], "2": [2 * self.PITCH + 1.4, 5], "3": [3 * self.PITCH + 1.6, 5]})
        self.assertEqual(found.holes_of(0, "1")[0], {"1": (0, 0), "2": (2, 0), "3": None})
        self.assertEqual(found.holes_of(90, "1")[0], {"1": (0, 0), "2": (0, 2), "3": None})

    def test_each_anchor_measures_from_its_own_pin(self):
        # pin 2 lies 1.0 px past the pitch from pin 1, so from pin 2 the others lie 1.0 px and 2.0 px off it
        found = self.footprint({"1": [0, 5], "2": [self.PITCH + 1.0, 5], "3": [3 * self.PITCH - 1.0, 5]})
        self.assertEqual(found.holes_of(0, "1")[0], {"1": (0, 0), "2": (1, 0), "3": (3, 0)})
        self.assertEqual(found.holes_of(0, "2")[0], {"1": (-1, 0), "2": (0, 0), "3": None})

    def test_a_body_that_covers_holes_covers_the_offsets_under_it_besides_its_pins(self):
        found = self.footprint({"1": [0, 5], "2": [4 * self.PITCH, 5]}, covers=True)
        self.assertEqual(found.holes_of(0, "1")[1], frozenset({(1, 0), (2, 0), (3, 0)}))
        self.assertEqual(found.holes_of(90, "1")[1], frozenset({(0, 1), (0, 2), (0, 3)}))
        self.assertEqual(self.footprint({"1": [0, 5], "2": [4 * self.PITCH, 5]}).holes_of(0, "1")[1], frozenset())

    def test_a_footprint_is_made_once_for_each_type(self):
        footprints = part_footprint.BreadboardFootprints(drawing.WokwiGeometry.load())
        self.assertIs(footprints.of("wokwi-led"), footprints.of("wokwi-led"))


if __name__ == "__main__":
    unittest.main()
