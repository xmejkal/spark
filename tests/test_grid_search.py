"""
P1523 step 2: `GridSearch` and `SearchRules` of the layout library, on fake rules over a small grid. Each test names the one
thing of the search that it pins; the last two are shaped like the breadboard's `TrackRouting` (a state with more than the
cell, the state as the tie key, a budget for each search and weighted starts), which will move onto this search.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_grid_search
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from spark.layout.grid_search import BestPath, GridSearch, SearchRules  # noqa: E402

STEPS = ((1, 0), (-1, 0), (0, 1), (0, -1))


class FakeGrid(SearchRules):
    """A `size` by `size` grid from (0, 0); a state is a cell; a step weighs `heavy`'s weight when it enters one of them, else 1."""

    def __init__(self, goal, size=4, walls=(), heavy=None):
        self.goal, self.size, self.walls, self.heavy = goal, size, set(walls), heavy or {}

    def moves(self, state):
        for dx, dy in STEPS:
            near = (state[0] + dx, state[1] + dy)
            if 0 <= near[0] < self.size and 0 <= near[1] < self.size and near not in self.walls:
                yield near, self.heavy.get(near, 1)

    def is_goal(self, state):
        return state == self.goal

    def heuristic(self, state):
        return abs(state[0] - self.goal[0]) + abs(state[1] - self.goal[1])


class ByState(FakeGrid):
    def tie_key(self, state, pushed):
        return state


class TheBestPathTest(unittest.TestCase):
    def test_the_best_path_wins_over_the_shortest(self):
        rules = FakeGrid((3, 0), heavy={(1, 0): 20, (2, 0): 20})
        found = GridSearch().best_path([((0, 0), 0)], rules)
        self.assertEqual(found.weight, 5)
        self.assertEqual(found.states[0], (0, 0))
        self.assertEqual(found.states[-1], (3, 0))
        self.assertNotIn((1, 0), found.states)

    def test_the_answer_is_a_best_path_of_states_from_the_start_to_the_goal_with_its_weight(self):
        found = GridSearch().best_path([((0, 0), 0)], FakeGrid((2, 0)))
        self.assertEqual(found, BestPath([(0, 0), (1, 0), (2, 0)], 2))

    def test_no_way_gives_none_and_counts_the_states_it_took(self):
        search = GridSearch()
        rules = FakeGrid((3, 3), walls=[(2, 3), (3, 2)])
        self.assertIsNone(search.best_path([((0, 0), 0)], rules))
        self.assertEqual((search.expanded, search.cut_short), (13, 0))  # 16 cells less 2 walls and the walled-in goal

    def test_a_tie_gives_the_same_answer_twice(self):
        rules = FakeGrid((1, 1))
        self.assertEqual(GridSearch().best_path([((0, 0), 0)], rules), GridSearch().best_path([((0, 0), 0)], rules))

    def test_a_tie_goes_to_the_state_pushed_first_by_default_and_to_the_lowest_state_when_the_rules_say_so(self):
        self.assertEqual(GridSearch().best_path([((0, 0), 0)], FakeGrid((1, 1))).states, [(0, 0), (1, 0), (1, 1)])
        self.assertEqual(GridSearch().best_path([((0, 0), 0)], ByState((1, 1))).states, [(0, 0), (0, 1), (1, 1)])


class TheBoundTest(unittest.TestCase):
    def test_a_bound_cuts_a_way_that_reaches_it_and_never_a_cheaper_one(self):
        rules = FakeGrid((3, 0))
        self.assertIsNone(GridSearch().best_path([((0, 0), 0)], rules, bound=3))
        self.assertEqual(GridSearch().best_path([((0, 0), 0)], rules, bound=4).weight, 3)

    def test_a_bound_cuts_a_way_equal_to_it_that_a_step_after_the_start_reaches(self):
        rules = FakeGrid((2, 0), heavy={(1, 0): 5})  # the best way goes round the heavy pad and weighs 4; the start's heuristic is 2
        self.assertIsNone(GridSearch().best_path([((0, 0), 0)], rules, bound=4))
        self.assertEqual(GridSearch().best_path([((0, 0), 0)], rules, bound=5).weight, 4)

    def test_a_bound_changes_no_answer_it_does_not_cut(self):
        rules = FakeGrid((3, 3), heavy={(1, 1): 9})
        free, bounded = GridSearch(), GridSearch()
        self.assertEqual(free.best_path([((0, 0), 0)], rules), bounded.best_path([((0, 0), 0)], rules, bound=99))
        self.assertLessEqual(bounded.expanded, free.expanded)

    def test_a_bound_that_no_way_beats_takes_fewer_states_than_no_bound(self):
        free, bounded = GridSearch(), GridSearch()
        free.best_path([((0, 0), 0)], FakeGrid((3, 3)))
        bounded.best_path([((0, 0), 0)], FakeGrid((3, 3)), bound=6)
        self.assertLess(bounded.expanded, free.expanded)


class TheBudgetTest(unittest.TestCase):
    """The parts that the breadboard's TrackRouting needs: a budget for each search, a count of the searches it cut, weighted starts."""

    def test_a_budget_stops_one_search_and_counts_it_cut_short(self):
        search = GridSearch()
        self.assertIsNone(search.best_path([((0, 0), 0)], FakeGrid((3, 3)), budget=3))
        self.assertEqual((search.expanded, search.cut_short), (3, 1))

    def test_a_budget_that_the_goal_comes_within_is_no_stop(self):
        search = GridSearch()
        self.assertIsNotNone(search.best_path([((0, 0), 0)], FakeGrid((1, 0)), budget=2))
        self.assertEqual(search.cut_short, 0)

    def test_no_way_inside_the_budget_is_no_cut(self):
        search = GridSearch()
        rules = FakeGrid((3, 3), walls=[(2, 3), (3, 2)])
        self.assertIsNone(search.best_path([((0, 0), 0)], rules, budget=500))
        self.assertEqual(search.cut_short, 0)

    def test_the_counts_add_up_over_the_searches_of_one_instance(self):
        search = GridSearch()
        search.best_path([((0, 0), 0)], FakeGrid((1, 0)))
        search.best_path([((0, 0), 0)], FakeGrid((3, 3)), budget=2)
        self.assertEqual((search.expanded, search.cut_short), (2 + 2, 1))

    def test_a_start_carries_its_weight(self):
        found = GridSearch().best_path([((0, 0), 5), ((0, 3), 0)], FakeGrid((0, 1)))
        self.assertEqual((found.states, found.weight), ([(0, 3), (0, 2), (0, 1)], 2))
        found = GridSearch().best_path([((0, 0), 0), ((0, 3), 5)], FakeGrid((0, 1)))
        self.assertEqual((found.states, found.weight), ([(0, 0), (0, 1)], 1))


class ShapedLikeTrackRouting(SearchRules):
    """A state is (column, row, the way it came, its bends): a bend weighs 4, a step 1; the state is the tie key."""

    def __init__(self, goal, size=5):
        self.goal, self.size = goal, size

    def moves(self, state):
        column, row, came, bends = state
        for way, (dx, dy) in enumerate(STEPS):
            if came is not None and (dx, dy) == (-STEPS[came][0], -STEPS[came][1]):
                continue
            near = (column + dx, row + dy)
            if 0 <= near[0] < self.size and 0 <= near[1] < self.size:
                bend = came is not None and way != came
                yield near + (way, bends + bend), 1 + 4 * bend

    def is_goal(self, state):
        return state[:2] == self.goal

    def heuristic(self, state):
        return abs(state[0] - self.goal[0]) + abs(state[1] - self.goal[1])

    def tie_key(self, state, pushed):
        return state


class TheTrackRoutingShapeTest(unittest.TestCase):
    def test_a_state_of_more_than_the_cell_with_the_state_as_the_tie_key_gives_the_one_bend_way(self):
        found = GridSearch().best_path([((0, 0, None, 0), 0)], ShapedLikeTrackRouting((3, 2)))
        self.assertEqual(found.weight, 5 + 4)
        self.assertEqual(found.states[-1][3], 1)

    def test_the_heap_orders_a_tie_by_the_state_as_the_breadboards_heap_does(self):
        # two ways of one bend, down then right and right then down: the lower state wins the tie
        found = GridSearch().best_path([((0, 0, None, 0), 0)], ShapedLikeTrackRouting((1, 1)))
        self.assertEqual([state[:2] for state in found.states], [(0, 0), (0, 1), (1, 1)])


if __name__ == "__main__":
    unittest.main()
