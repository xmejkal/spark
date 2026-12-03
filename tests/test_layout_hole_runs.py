"""Runs of holes (P1529): the finder cuts cells into straight runs, and picks the direction with fewer pieces."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from spark.layout.hole_runs import ACROSS, DOWN, fewest_runs, find_runs  # noqa: E402

SHORTEST = 3


def cells(*names):
    """Pad names such as "a1" as (column, row) cells: the number is the column, the letter the row."""
    return [(int(name[1:]), ord(name[0]) - ord("a")) for name in names]


def label(cell):
    return "%s%d" % (chr(ord("a") + cell[1]), cell[0])


def runs_of(runs):
    return [[label(cell) for cell in run] for run in runs]


def same(cell):
    return cell


class FindRunsTest(unittest.TestCase):
    def test_a_column_run_goes_down_and_a_row_run_goes_across(self):
        pads = cells("a1", "b1", "c1", "c2")
        self.assertEqual(runs_of(find_runs(pads, same, DOWN)), [["a1", "b1", "c1"], ["c2"]])
        self.assertEqual(runs_of(find_runs(pads, same, ACROSS)), [["a1"], ["b1"], ["c1", "c2"]])

    def test_a_gap_cuts_a_run_in_two(self):
        self.assertEqual(runs_of(find_runs(cells("a1", "b1", "d1", "e1"), same, DOWN)), [["a1", "b1"], ["d1", "e1"]])

    def test_an_l_shape_is_two_runs_that_never_turn(self):
        self.assertEqual(runs_of(find_runs(cells("a1", "b1", "c1", "c2", "c3"), same, DOWN)), [["a1", "b1", "c1"], ["c2"], ["c3"]])

    def test_runs_go_by_column_then_row_down_and_by_row_then_column_across(self):
        pads = cells("c2", "a2", "b1", "a1")
        self.assertEqual(runs_of(find_runs(pads, same, DOWN)), [["a1", "b1"], ["a2"], ["c2"]])
        self.assertEqual(runs_of(find_runs(pads, same, ACROSS)), [["a1", "a2"], ["b1"], ["c2"]])

    def test_the_order_of_the_input_changes_nothing(self):
        pads = cells("a1", "b1", "c1", "e4", "e5")
        self.assertEqual(find_runs(pads, same, DOWN), find_runs(list(reversed(pads)), same, DOWN))

    def test_a_row_may_be_a_string_along_a_row_and_a_rail_hole_never_joins(self):
        holes = [(14, "e"), (12, "e"), (12, "j"), (14, "j"), (15, "j"), (16, "j"), (0, "3"), (0, "4")]
        self.assertEqual(find_runs(holes, same, ACROSS), [[(0, "3")], [(0, "4")], [(12, "e")], [(14, "e")], [(12, "j")], [(14, "j"), (15, "j"), (16, "j")]])

    def test_no_items_give_no_runs(self):
        self.assertEqual(find_runs([], same, DOWN), [])
        self.assertEqual(fewest_runs([], same, SHORTEST), [])


class FewestRunsTest(unittest.TestCase):
    def test_the_boards_pins_are_two_runs_down_the_columns(self):
        pads = cells(*["%s1" % chr(97 + row) for row in range(14)], *["%s10" % chr(97 + row) for row in range(18)])
        self.assertEqual(runs_of(fewest_runs(pads, same, SHORTEST)),
                         [["%s1" % chr(97 + row) for row in range(14)], ["%s10" % chr(97 + row) for row in range(18)]])

    def test_a_header_along_a_row_is_one_run_across(self):
        self.assertEqual(runs_of(fewest_runs(cells("a20", "a21", "a22", "a23"), same, SHORTEST)), [["a20", "a21", "a22", "a23"]])

    def test_a_tie_in_pieces_goes_to_the_direction_with_fewer_runs(self):
        # across: a1 a2 | c1 c2 | e5 is 3 runs, down is 5 singles; both print 5 pieces
        self.assertEqual(runs_of(fewest_runs(cells("a1", "a2", "c1", "c2", "e5"), same, SHORTEST)), [["a1", "a2"], ["c1", "c2"], ["e5"]])

    def test_a_tie_in_pieces_and_runs_goes_to_down_the_columns(self):
        self.assertEqual(runs_of(fewest_runs(cells("a1", "a2", "b1", "b2"), same, SHORTEST)), [["a1", "b1"], ["a2", "b2"]])
        self.assertEqual(runs_of(fewest_runs(cells("a12", "c12", "a15", "c15"), same, SHORTEST)), [["a12"], ["c12"], ["a15"], ["c15"]])

    def test_a_two_pad_run_counts_as_two_pieces_beside_a_single_pad(self):
        self.assertEqual(runs_of(fewest_runs(cells("d18", "d19", "f2"), same, SHORTEST)), [["d18", "d19"], ["f2"]])

    def test_the_direction_with_more_pieces_loses(self):
        # down: a1 b1 c1 are one piece, then d5; across would be four singles
        self.assertEqual(runs_of(fewest_runs(cells("a1", "b1", "c1", "d5"), same, SHORTEST)), [["a1", "b1", "c1"], ["d5"]])


if __name__ == "__main__":
    unittest.main()
