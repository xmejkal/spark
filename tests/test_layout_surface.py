"""
P1378: the layout area, what every board of holes shares. Its error is one class with an old name in the breadboard,
and a code is required to make one.

    python3 -m unittest tests.test_layout_surface
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.breadboard import drawing, part_shape  # noqa: E402
from spark.layout import layout_codes  # noqa: E402
from spark.layout.surface import Hole, HoleLedger, Surface  # noqa: E402


class TheLayoutErrorTest(unittest.TestCase):
    def test_the_old_name_is_the_same_class(self):
        self.assertIs(drawing.NotDrawnError, layout_codes.LayoutError)
        self.assertIs(part_shape.NotDrawnError, layout_codes.LayoutError)

    def test_a_layout_error_made_without_its_code_is_a_type_error(self):
        with self.assertRaises(TypeError):
            layout_codes.LayoutError("no room")

    def test_a_layout_error_keeps_its_code_subject_and_record(self):
        error = layout_codes.LayoutError("no room", "planner_fault", "1t.a", "rec")
        self.assertEqual((str(error), error.code, error.subject, error.record),
                         ("no room", "planner_fault", "1t.a", "rec"))


class TheHoleLedgerTest(unittest.TestCase):
    """The ledger on a small hand-made surface, with no breadboard."""

    def setUp(self):
        self.surface = Surface([Hole("1t.a", 0, 0, "1t", 1), Hole("1t.b", 0, 9, "1t", 1), Hole("2t.a", 9, 0, "2t", 2)])

    def test_a_second_claim_of_one_hole_is_refused_with_its_code_under_both_names(self):
        ledger = HoleLedger(self.surface)
        ledger.claim(self.surface.holes[0], "R1")
        for name, catcher in (("drawing", drawing.NotDrawnError), ("part_shape", part_shape.NotDrawnError)):
            with self.subTest(name=name), self.assertRaises(catcher) as raised:
                ledger.claim(self.surface.holes[0], "R2")
            self.assertEqual((raised.exception.code, raised.exception.subject), ("planner_fault", "1t.a"))
            self.assertEqual(str(raised.exception), "hole 1t.a is taken by R1, and R2 needs it too")

    def test_a_ledger_starts_with_the_holes_it_is_given_as_taken(self):
        ledger = HoleLedger(self.surface, {"1t.a": "x"})
        self.assertEqual([ledger.is_free(hole) for hole in self.surface.holes], [False, True, True])

    def test_a_group_is_not_free_once_one_hole_of_it_is_taken(self):
        ledger = HoleLedger(self.surface)
        self.assertEqual((ledger.group_is_free("1t"), ledger.group_is_free("2t")), (True, True))
        ledger.claim(self.surface.holes[1], "R1")
        self.assertEqual((ledger.group_is_free("1t"), ledger.group_is_free("2t")), (False, True))

    def test_a_hole_made_by_hand_has_no_cell(self):
        self.assertIsNone(Hole("1t.a", 0, 0, "1t", 1).cell)


if __name__ == "__main__":
    unittest.main()
