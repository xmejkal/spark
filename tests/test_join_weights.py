"""
P1523 step 4: `JoinWeights` and `TRAIL_SPACINGS`. The defaults, the three members of the setting, and each weight set to 0 in
turn, which changes one named thing of the trail that the weighted search finds on a small hand-made board.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_join_weights
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from test_trail_router import board, ledger_of, point  # noqa: E402
from spark.perfboard.join_weights import DEFAULT_TRAIL_SPACING, TRAIL_SPACINGS, JoinWeights, TrailSpacing  # noqa: E402
from spark.perfboard.trail_router import OrderRun, PadNets  # noqa: E402
from spark.perfboard.trail_search import WeightedTrailSearch  # noqa: E402


def corridors(columns, rows, *ways):
    """The board and its walls: every cell that none of the `ways` (lists of cells) holds."""
    surface = board(columns, rows)
    return surface, [cell for cell in surface.cells if not any(cell in way for way in ways)]


def bends(path):
    return sum(1 for before, here, after in zip(path, path[1:], path[2:])
               if (here[0] - before[0], here[1] - before[1]) != (after[0] - here[0], after[1] - here[1]))


def find(surface, start, goal, weights, walls=(), trail=None, keeps_apart=False):
    """The path of `WeightedTrailSearch` for the spacing (`weights`, `keeps_apart`) from the pin at `start` to the pin at `goal`, with
    `walls` pins of no point and `trail`, an optional {cell: net} of another net's laid trail."""
    wanted = [point(surface, start, goal)]
    ledger = ledger_of(surface, *wanted, walls=walls)
    run = OrderRun(surface, ledger.taken, nets=PadNets.of(wanted, ledger))
    run.net = 0
    for cell, net in (trail or {}).items():
        run.taken.add(surface.cells[cell].name)
        run.trail_net[cell] = net
    found = WeightedTrailSearch(TrailSpacing("test", weights, keeps_apart)).find((surface.cells[start],), {goal}, run)
    return None if found is None else found[0]


class TheDefaultsTest(unittest.TestCase):
    def test_the_defaults_are_a_pad_10_a_bend_8_a_pad_beside_a_trail_40_and_beside_a_pin_15(self):
        self.assertEqual(tuple(JoinWeights()), (10, 8, 40, 15))
        self.assertEqual(JoinWeights()._fields, ("pad", "bend", "beside_trail", "beside_pin"))

    def test_the_three_members_are_close_one_free_pad_and_strict_and_one_free_pad_is_the_default(self):
        self.assertEqual(sorted(TRAIL_SPACINGS), ["close", "one-free-pad", "strict"])
        self.assertEqual(DEFAULT_TRAIL_SPACING, "one-free-pad")
        self.assertEqual(WeightedTrailSearch().spacing, TRAIL_SPACINGS["one-free-pad"])

    def test_close_weighs_nothing_beside_another_net_and_one_free_pad_weighs_it(self):
        close, one, strict = (TRAIL_SPACINGS[name] for name in ("close", "one-free-pad", "strict"))
        self.assertEqual((close.weights.beside_trail, close.weights.beside_pin, close.keeps_apart), (0, 0, False))
        self.assertEqual((one.weights, one.keeps_apart), (JoinWeights(), False))
        self.assertEqual((strict.weights, strict.keeps_apart), (JoinWeights(), True))

    def test_a_name_that_is_no_member_is_refused(self):
        with self.assertRaises(KeyError):
            WeightedTrailSearch("tight")


class TheWeightsTest(unittest.TestCase):
    def test_a_bend_of_weight_0_gives_the_shorter_way_with_more_bends(self):
        stairs = [(1, 1), (2, 1), (3, 1), (3, 2), (4, 2), (4, 3), (5, 3), (5, 4), (5, 5)]
        round_it = [(1, 1), (1, 2), (1, 3), (1, 4), (1, 5), (1, 6), (2, 6), (3, 6), (4, 6), (5, 6), (5, 5)]
        surface, walls = corridors(5, 6, stairs, round_it)
        with_bends = find(surface, (1, 1), (5, 5), JoinWeights(), walls)
        without = find(surface, (1, 1), (5, 5), JoinWeights(bend=0), walls)
        self.assertEqual((with_bends, bends(with_bends)), (round_it, 2))
        self.assertEqual((without, bends(without)), (stairs, 5))

    def test_a_pad_beside_another_nets_trail_weighs_and_with_weight_0_the_trail_runs_beside_it(self):
        surface = board(9, 5)
        laid = {(3, 4): 1}
        weighed = find(surface, (1, 3), (5, 1), JoinWeights(), trail=laid)
        free = find(surface, (1, 3), (5, 1), JoinWeights(beside_trail=0), trail=laid)
        self.assertNotIn((3, 3), weighed)
        self.assertIn((3, 3), free)

    def test_a_pad_beside_a_pin_of_no_point_weighs_and_with_weight_0_the_trail_runs_beside_it(self):
        surface = board(9, 5)
        weighed = find(surface, (1, 3), (5, 1), JoinWeights(), walls=[(3, 4)])
        free = find(surface, (1, 3), (5, 1), JoinWeights(beside_pin=0), walls=[(3, 4)])
        self.assertNotIn((3, 3), weighed)
        self.assertIn((3, 3), free)

    def test_the_pad_weight_makes_a_shorter_trail_weigh_less(self):
        surface = board(9, 5)
        path = find(surface, (1, 3), (5, 1), JoinWeights())
        self.assertEqual(len(path), 7)

    def test_strict_never_enters_a_pad_beside_another_net_and_leaves_no_way_when_the_only_way_is_beside(self):
        surface = board(5, 3)
        self.assertIsNone(find(surface, (1, 2), (5, 2), JoinWeights(), trail={(2, 1): 1, (2, 3): 1}, keeps_apart=True))
        self.assertIsNotNone(find(surface, (1, 2), (5, 2), JoinWeights(), trail={(2, 1): 1, (2, 3): 1}))


if __name__ == "__main__":
    unittest.main()
