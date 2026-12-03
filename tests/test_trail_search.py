"""
P1523 step 3: `TrailSearch` and `BreadthFirstTrailSearch`, today's search of one trail (straight with at most one bend, else by
breadth first), called on its own with the pads of one end and the cells a point holds. Its weight is always 0, which the order
search's stop at (0, 0) rests on.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_trail_search
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from test_trail_router import board, ledger_of, point  # noqa: E402
from spark.perfboard.trail_router import OrderRun  # noqa: E402
from spark.perfboard.trail_search import BreadthFirstTrailSearch, TrailSearch, WeightedTrailSearch, distance, line  # noqa: E402


def find(surface, start, held, walls=(), search=None):
    """The (path, weight) of `search` from the pad at `start` to the cells `held`, with the pins of `held` and `start` and the
    `walls` taken, as the planner's ledger holds them."""
    wanted = [point(surface, start, *held)]
    run = OrderRun(surface, ledger_of(surface, *wanted, walls=walls).taken)
    return (search or BreadthFirstTrailSearch()).find((surface.cells[start],), set(held), run)


class TheBreadthFirstMemberTest(unittest.TestCase):
    def test_a_straight_path_runs_from_the_start_to_the_held_cell_with_the_weight_0(self):
        path, weight = find(board(8, 6), (1, 1), [(4, 1)])
        self.assertEqual((path, weight), ([(1, 1), (2, 1), (3, 1), (4, 1)], 0))

    def test_a_one_bend_path_turns_at_the_corner_of_the_target_column_first(self):
        path, _ = find(board(8, 6), (1, 1), [(4, 3)])
        self.assertEqual(path, [(1, 1), (2, 1), (3, 1), (4, 1), (4, 2), (4, 3)])

    def test_the_other_corner_is_taken_when_the_first_is_walled(self):
        path, _ = find(board(8, 6), (1, 1), [(4, 3)], walls=[(4, 1)])
        self.assertEqual(path, [(1, 1), (1, 2), (1, 3), (2, 3), (3, 3), (4, 3)])

    def test_a_wall_across_the_way_gives_a_breadth_first_path_that_goes_round_it(self):
        wall = [(3, row) for row in range(1, 6)]
        path, weight = find(board(7, 6), (1, 3), [(5, 3)], walls=wall)
        self.assertEqual((path[0], path[-1], (3, 6) in path, weight), ((1, 3), (5, 3), True, 0))
        self.assertTrue(set(path[1:-1]).isdisjoint(wall))

    def test_no_way_gives_none(self):
        self.assertIsNone(find(board(7, 3), (1, 2), [(5, 2)], walls=[(3, 1), (3, 2), (3, 3)]))

    def test_the_weight_is_0_whatever_the_bound(self):
        surface = board(8, 6)
        wanted = [point(surface, (1, 1), (4, 3))]
        run = OrderRun(surface, ledger_of(surface, *wanted).taken)
        found = BreadthFirstTrailSearch().find((surface.cells[(1, 1)],), {(4, 3)}, run, bound=1)
        self.assertEqual(found[1], 0)


def bends(path):
    return sum(1 for before, here, after in zip(path, path[1:], path[2:])
               if (here[0] - before[0], here[1] - before[1]) != (after[0] - here[0], after[1] - here[1]))


class TheWeightedMemberTest(unittest.TestCase):
    def test_it_takes_fewer_bends_than_breadth_first_round_a_wall_by_a_way_as_short(self):
        surface, wall = board(8, 6), [(4, row) for row in range(1, 6)]
        breadth, _ = find(surface, (1, 3), [(7, 5)], walls=wall)
        weighted, _ = find(surface, (1, 3), [(7, 5)], walls=wall, search=WeightedTrailSearch())
        self.assertEqual((len(weighted), bends(weighted)), (len(breadth), 2))
        self.assertEqual(bends(breadth), 3)

    def test_its_weight_is_the_weight_of_the_path_a_pad_10_and_a_bend_8(self):
        path, weight = find(board(8, 6), (1, 1), [(4, 3)], search=WeightedTrailSearch())
        self.assertEqual((len(path), bends(path), weight), (6, 1, 5 * 10 + 8))

    def test_a_bound_at_its_weight_cuts_it_and_one_over_does_not(self):
        surface = board(8, 6)
        wanted = [point(surface, (1, 1), (4, 3))]
        run = OrderRun(surface, ledger_of(surface, *wanted).taken)
        search = WeightedTrailSearch()
        self.assertIsNone(search.find((surface.cells[(1, 1)],), {(4, 3)}, run, bound=58))
        self.assertEqual(search.find((surface.cells[(1, 1)],), {(4, 3)}, run, bound=59)[1], 58)

    def test_it_counts_the_states_its_searches_took_and_breadth_first_counts_none(self):
        search = WeightedTrailSearch()
        self.assertEqual(search.expanded, 0)
        find(board(8, 6), (1, 1), [(4, 3)], search=search)
        self.assertGreater(search.expanded, 0)
        self.assertEqual(BreadthFirstTrailSearch().expanded, 0)

    def test_no_way_gives_none(self):
        self.assertIsNone(find(board(7, 3), (1, 2), [(5, 2)], walls=[(3, 1), (3, 2), (3, 3)], search=WeightedTrailSearch()))


class TheLatticeHelpersTest(unittest.TestCase):
    def test_a_line_counts_both_ends_and_a_distance_is_in_pitches(self):
        self.assertEqual(line((1, 1), (1, 3)), [(1, 1), (1, 2), (1, 3)])
        self.assertEqual(distance((1, 1), (4, 3)), 5)

    def test_the_base_class_has_no_search(self):
        with self.assertRaises(NotImplementedError):
            TrailSearch().find((), set(), None)


if __name__ == "__main__":
    unittest.main()
