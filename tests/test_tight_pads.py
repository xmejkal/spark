"""
P1523 step 6: `TightPads`, the one place that finds a middle pad one pitch, in a straight line, from a middle pad of another
net's trail, on hand-made trails.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_tight_pads
"""

import collections
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from spark.perfboard.tight_pads import TightPads  # noqa: E402

Pad = collections.namedtuple("Pad", "name cell")
Trail = collections.namedtuple("Trail", "kind holes ends")


def trail(ends, *cells):
    return Trail("bare-wire", tuple(Pad("%d.%d" % cell, cell) for cell in cells), tuple(ends))


def pairs(tight):
    return [(pair.join, pair.hole.cell, pair.beside.cell) for pair in tight.pairs]


class TheTightPairTest(unittest.TestCase):
    def test_two_trails_side_by_side_are_tight_at_each_middle_pad_and_each_pair_is_listed_at_the_later_trail(self):
        tight = TightPads([trail("AB", (1, 1), (2, 1), (3, 1), (4, 1)), trail("CD", (1, 2), (2, 2), (3, 2), (4, 2))])
        self.assertEqual(pairs(tight), [(1, (2, 2), (2, 1)), (1, (3, 2), (3, 1))])
        self.assertEqual((tight.count, tight.of(0), len(tight.of(1))), (4, [], 2))

    def test_trails_of_one_net_are_never_tight(self):
        tight = TightPads([trail(["A", "B"], (1, 1), (2, 1), (3, 1), (4, 1)), trail(["B", "C"], (1, 2), (2, 2), (3, 2), (4, 2))])
        self.assertEqual((tight.pairs, tight.count), ([], 0))

    def test_two_trails_that_share_an_end_name_through_a_third_are_one_net(self):
        a, b, c = (trail(ends, (1, row), (2, row), (3, row), (4, row)) for ends, row in ((["A", "B"], 1), (["C", "D"], 2), (["B", "C"], 9)))
        self.assertEqual(TightPads([a, b, c]).count, 0)

    def test_the_end_pads_of_a_trail_are_no_middle_pads(self):
        tight = TightPads([trail("AB", (1, 1), (2, 1), (3, 1)), trail("CD", (1, 2), (2, 2), (3, 2))])
        self.assertEqual(pairs(tight), [(1, (2, 2), (2, 1))])
        self.assertEqual(tight.count, 2)

    def test_a_pad_a_diagonal_or_two_pitches_away_is_not_tight(self):
        diagonal = TightPads([trail("AB", (1, 1), (2, 1), (3, 1)), trail("CD", (3, 2), (4, 2), (5, 2))])
        far = TightPads([trail("AB", (1, 1), (2, 1), (3, 1), (4, 1)), trail("CD", (1, 3), (2, 3), (3, 3), (4, 3))])
        self.assertEqual((diagonal.pairs, far.pairs), ([], []))

    def test_a_pad_with_two_neighbours_is_one_tight_pad_and_two_pairs(self):
        tight = TightPads([trail("AB", (1, 1), (2, 1), (3, 1)), trail("CD", (1, 3), (2, 3), (3, 3)), trail("EF", (1, 2), (2, 2), (3, 2))])
        self.assertEqual(pairs(tight), [(2, (2, 2), (2, 1)), (2, (2, 2), (2, 3))])
        self.assertEqual(tight.count, 3)

    def test_the_pad_where_a_branch_meets_its_trail_is_the_trails_pad_and_counted_once(self):
        main = trail(["A", "B"], (1, 1), (2, 1), (3, 1), (4, 1))
        branch = trail(["C", "A"], (3, 3), (3, 2), (3, 1))  # its last pad (3, 1) is the main trail's middle pad
        other = trail(["X", "Y"], (1, 0), (2, 0), (3, 0), (4, 0))
        tight = TightPads([main, branch, other])
        self.assertEqual(pairs(tight), [(2, (2, 0), (2, 1)), (2, (3, 0), (3, 1))])
        self.assertEqual(tight.count, 4)

    def test_a_jumper_has_no_middle_pad(self):
        tight = TightPads([trail("AB", (1, 1), (2, 1), (3, 1), (4, 1)), Trail("jumper", (Pad("2.2", (2, 2)), Pad("5.5", (5, 5))), ("C", "D"))])
        self.assertEqual((tight.pairs, tight.count), ([], 0))

    def test_steps_name_the_trails_that_make_a_pair_and_the_pairs_come_in_order(self):
        a = trail("AB", (1, 1), (2, 1), (3, 1), (4, 1))
        b = trail("CD", (1, 2), (2, 2), (3, 2), (4, 2))
        c = trail("EF", (1, 3), (2, 3), (3, 3), (4, 3))
        tight = TightPads([a, b, c])
        self.assertEqual(tight.steps_of([6, 7, 8]), [7, 8])
        self.assertEqual([pair.join for pair in tight.pairs], [1, 1, 2, 2])


if __name__ == "__main__":
    unittest.main()
