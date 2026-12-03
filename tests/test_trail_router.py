"""
P1501 S3a: the pad lattice's router (`PadLatticeJoinRouter`) on a small hand-made surface of pads, one pad a cell, a cell
(column, row) from 1. Each test names the one thing of the spike's search that it pins.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_trail_router
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from spark.layout.joins import BARE_WIRE, BRIDGE, JUMPER  # noqa: E402
from spark.layout.surface import Hole, HoleLedger, Surface  # noqa: E402
from spark.perfboard.trail_router import (ORDER_SEARCH_CAP, SEARCH_BUDGET, JumperFallback, OrderRun,  # noqa: E402
                                          PadLatticeJoinRouter, PointPads, TrailFallback)
from spark.perfboard.trail_search import BreadthFirstTrailSearch, TrailSearch  # noqa: E402


def board(columns, rows):
    return Surface([Hole("%d.%d" % (column, row), column * 10, row * 10, "%d.%d" % (column, row), column, (column, row))
                    for row in range(1, rows + 1) for column in range(1, columns + 1)])


def point(surface, *cells, kind=BRIDGE, names=None, contacts=()):
    """A PointPads whose ends are the pads at `cells`, named A, B, C ... unless `names` says. `contacts` are tuples of cells."""
    pads = [surface.cells[cell] for cell in cells]
    names = names or "ABCDEFGH"[:len(pads)]
    return PointPads(kind, tuple(pads), tuple(names), tuple(tuple(surface.cells[cell] for cell in node) for node in contacts))


def ledger_of(surface, *points, walls=()):
    """The ledger with every pin pad of `points` (and the contacts') and the `walls` cells held, as the planner holds them."""
    held = {hole.name: "pin" for one in points for hole in one.holes}
    held.update({hole.name: "pin" for one in points for node in one.contacts for hole in node})
    held.update({surface.cells[cell].name: "wall" for cell in walls})
    return HoleLedger(surface, held)


def todays_router(fallback=None, **keywords):
    """The router with today's search, breadth first: the tests of this file pin it, and the weighted one has its own."""
    return PadLatticeJoinRouter(fallback, search=BreadthFirstTrailSearch(), **keywords)


def cells(trail):
    return [hole.cell for hole in trail.holes]


class Recording(TrailFallback):
    def __init__(self):
        self.asked = []

    def connect(self, point, held, apart, ledger):
        self.asked.append((point, held, apart))
        return ()


class TheOneTrailTest(unittest.TestCase):
    def test_a_straight_path_runs_from_the_end_to_the_first_end(self):
        surface = board(8, 6)
        wanted = [point(surface, (1, 1), (4, 1))]
        answer = todays_router().route(wanted, ledger_of(surface, *wanted))
        self.assertEqual([(trail.kind, cells(trail), trail.ends) for trail in answer],
                         [(BRIDGE, [(4, 1), (3, 1), (2, 1), (1, 1)], ("B", "A"))])

    def test_a_one_bend_path_turns_at_the_first_corner_when_it_is_free(self):
        surface = board(8, 6)
        wanted = [point(surface, (1, 1), (4, 3))]
        answer = todays_router().route(wanted, ledger_of(surface, *wanted))
        self.assertEqual(cells(answer[0]), [(4, 3), (3, 3), (2, 3), (1, 3), (1, 2), (1, 1)])

    def test_a_one_bend_path_turns_at_the_other_corner_when_the_first_is_taken(self):
        surface = board(8, 6)
        wanted = [point(surface, (1, 1), (4, 3))]
        answer = todays_router().route(wanted, ledger_of(surface, *wanted, walls=[(1, 3)]))
        self.assertEqual(cells(answer[0]), [(4, 3), (4, 2), (4, 1), (3, 1), (2, 1), (1, 1)])

    def test_a_wall_across_the_way_makes_a_breadth_first_path_with_more_than_one_bend(self):
        surface = board(7, 6)
        wanted = [point(surface, (1, 3), (5, 3))]
        wall = [(3, row) for row in range(1, 6)]
        answer = todays_router().route(wanted, ledger_of(surface, *wanted, walls=wall))
        found = cells(answer[0])
        self.assertEqual((found[0], found[-1], (3, 6) in found), ((5, 3), (1, 3), True))
        bends = sum(1 for before, here, after in zip(found, found[1:], found[2:])
                    if (here[0] - before[0], here[1] - before[1]) != (after[0] - here[0], after[1] - here[1]))
        self.assertGreater(bends, 1)
        self.assertTrue(set(found[1:-1]).isdisjoint(wall))

    def test_a_branch_of_a_three_end_point_meets_the_trail_before_it(self):
        surface = board(10, 6)
        wanted = [point(surface, (1, 1), (8, 1), (4, 4))]
        answer = todays_router().route(wanted, ledger_of(surface, *wanted))
        self.assertEqual([trail.ends for trail in answer], [("C", "A"), ("B", "A")])
        self.assertIn(cells(answer[1])[-1], cells(answer[0]))

    def test_a_trail_starts_at_the_other_leg_of_a_contact_when_it_is_nearer(self):
        surface = board(10, 4)
        wanted = [point(surface, (9, 2), (1, 2), contacts=[((1, 2), (2, 2))])]
        answer = todays_router().route(wanted, ledger_of(surface, *wanted))
        self.assertEqual(cells(answer[0])[0], (2, 2))
        self.assertEqual(answer[0].ends, ("B", "A"))

    def test_two_ends_on_one_contact_make_no_trail_between_them(self):
        surface = board(10, 6)
        wanted = [point(surface, (1, 1), (3, 4), (4, 4), contacts=[((3, 4), (4, 4))])]
        answer = todays_router().route(wanted, ledger_of(surface, *wanted))
        self.assertEqual([(trail.ends, len(trail.holes) > 1) for trail in answer], [(("B", "A"), True)])

    def test_a_bridge_of_four_pads_stays_a_bridge_and_one_of_five_is_a_bare_wire(self):
        surface = board(8, 3)
        four, five = point(surface, (1, 1), (4, 1)), point(surface, (1, 3), (5, 3))
        answer = todays_router().route([four, five], ledger_of(surface, four, five))
        self.assertEqual([(len(trail.holes), trail.kind) for trail in answer], [(4, BRIDGE), (5, BARE_WIRE)])

    def test_a_bare_wire_point_stays_a_bare_wire(self):
        surface = board(8, 3)
        wanted = [point(surface, (1, 1), (3, 1), kind=BARE_WIRE)]
        self.assertEqual(todays_router().route(wanted, ledger_of(surface, *wanted))[0].kind, BARE_WIRE)

    def test_the_inner_pads_of_a_trail_are_claimed_in_the_ledger(self):
        surface = board(8, 3)
        wanted = [point(surface, (1, 1), (4, 1))]
        ledger = ledger_of(surface, *wanted)
        todays_router().route(wanted, ledger)
        self.assertTrue(ledger.taken["2.1"].startswith("trail") and ledger.taken["3.1"].startswith("trail"))


class TheOpenConnectionTest(unittest.TestCase):
    def test_a_walled_end_stays_open_the_rest_is_joined_and_the_fallback_gets_the_two_pad_sets(self):
        surface = board(10, 6)
        wanted = [point(surface, (1, 1), (8, 1), (5, 4))]
        walls = [(4, 4), (6, 4), (5, 3), (5, 5)]
        fallback = Recording()
        answer = todays_router(fallback).route(wanted, ledger_of(surface, *wanted, walls=walls))
        self.assertEqual([trail.ends for trail in answer], [("B", "A")])
        (asked, held, apart), = fallback.asked
        self.assertEqual((asked, {hole.cell for hole in apart}), (wanted[0], {(5, 4)}))
        self.assertTrue({(1, 1), (8, 1)} <= {hole.cell for hole in held})

    def test_the_base_fallback_gives_no_join(self):
        self.assertEqual(TrailFallback().connect(None, frozenset(), frozenset(), None), ())


def crossing_on(rows):
    """Two points that cross on a surface of 5 columns: the row one (1,2)-(5,2) and the column one (3,1)-(3,3). The row one
    first leaves the column one no way. The column one first leaves the row one the rows below, if `rows` is more than 3."""
    surface = board(5, rows)
    return surface, point(surface, (1, 2), (5, 2)), point(surface, (3, 1), (3, 3), names="CD")


class TheOrderSearchTest(unittest.TestCase):
    def test_a_walled_first_order_gives_a_later_order_that_joins_all(self):
        surface, row, column = crossing_on(4)
        router = todays_router()
        answer = router.route([row, column], ledger_of(surface, row, column))
        self.assertEqual([trail.ends for trail in answer], [("D", "C"), ("B", "A")])
        self.assertEqual(router.orders_tried, 2)

    def test_a_tie_keeps_the_first_order_tried(self):
        surface, row, column = crossing_on(3)
        router = todays_router()
        answer = router.route([row, column], ledger_of(surface, row, column))
        self.assertEqual([trail.ends for trail in answer], [("B", "A")])
        self.assertEqual(router.orders_tried, 2)

    def test_the_search_tries_at_most_the_cap_of_orders(self):
        surface = board(9, 3)
        row, column = point(surface, (1, 2), (5, 2)), point(surface, (3, 1), (3, 3), names="CD")
        top, bottom = point(surface, (7, 1), (9, 1), names="EF"), point(surface, (7, 3), (9, 3), names="GH")
        wall = [(6, 1), (6, 2), (6, 3)]
        for cap, tried in ((7, 7), (ORDER_SEARCH_CAP, 24)):
            with self.subTest(cap):
                router = todays_router(cap=cap)
                router.route([row, column, top, bottom], ledger_of(surface, row, column, top, bottom, walls=wall))
                self.assertEqual(router.orders_tried, tried)

    def test_the_cap_is_120(self):
        self.assertEqual(ORDER_SEARCH_CAP, 120)

    def test_the_same_input_gives_the_same_answer(self):
        runs = []
        for _ in range(2):
            surface, row, column = crossing_on(4)
            runs.append([(trail.kind, cells(trail), trail.ends) for trail in
                         todays_router().route([row, column], ledger_of(surface, row, column))])
        self.assertEqual(runs[0], runs[1])


class Scripted(TrailSearch):
    """A search that finds the way breadth first does and gives each trail the next weight of `weights`."""

    def __init__(self, weights):
        self.weights, self.inner = iter(weights), BreadthFirstTrailSearch()

    def find(self, node, held, run, bound=None):
        found = self.inner.find(node, held, run, bound)
        return None if found is None else (found[0], next(self.weights))


class TheOrderScoreTest(unittest.TestCase):
    """P1523: the order search keeps the order with the lowest (connections open, sum of weights), a tie keeps the earlier one,
    and it stops at (0, 0), which only a search with no weights reaches."""

    @staticmethod
    def two_apart():
        surface = board(8, 4)
        top, bottom = point(surface, (1, 1), (3, 1)), point(surface, (1, 4), (3, 4), names="CD")
        return surface, top, bottom

    def route(self, weights):
        surface, top, bottom = self.two_apart()
        router = PadLatticeJoinRouter(search=Scripted(weights))
        answer = router.route([top, bottom], ledger_of(surface, top, bottom))
        return [trail.ends for trail in answer], router.orders_tried

    def test_the_order_of_the_lowest_sum_is_kept(self):
        self.assertEqual(self.route([5, 5, 1, 1]), ([("D", "C"), ("B", "A")], 2))

    def test_a_tie_keeps_the_earlier_order(self):
        self.assertEqual(self.route([2, 2, 2, 2]), ([("B", "A"), ("D", "C")], 2))

    def test_fewer_connections_open_win_over_a_lower_weight(self):
        surface, row, column = crossing_on(4)
        router = PadLatticeJoinRouter(search=Scripted([1, 9, 9, 9]))
        answer = router.route([row, column], ledger_of(surface, row, column))
        self.assertEqual([trail.ends for trail in answer], [("D", "C"), ("B", "A")])

    def test_a_search_with_no_weights_stops_at_the_first_order_that_joins_all(self):
        surface, top, bottom = self.two_apart()
        router = todays_router()
        router.route([top, bottom], ledger_of(surface, top, bottom))
        self.assertEqual(router.orders_tried, 1)

    def test_a_weighted_order_that_joins_all_is_no_reason_to_stop(self):
        self.assertEqual(self.route([1, 1, 1, 1])[1], 2)

    def test_an_order_run_sums_the_weights_of_its_trails(self):
        surface, top, bottom = self.two_apart()
        run = OrderRun(surface, ledger_of(surface, top, bottom).taken, Scripted([3, 4]))
        run.run([top, bottom])
        self.assertEqual(run.weight, 7)


class ThePruneTest(unittest.TestCase):
    """P1523: the bound only cuts what cannot win, so it changes no answer, and it takes fewer states."""

    @staticmethod
    def four_points():
        surface = board(9, 3)
        row, column = point(surface, (1, 2), (5, 2)), point(surface, (3, 1), (3, 3), names="CD")
        top, bottom = point(surface, (7, 1), (9, 1), names="EF"), point(surface, (7, 3), (9, 3), names="GH")
        return surface, [row, column, top, bottom], [(6, 1), (6, 2), (6, 3)]

    def route(self, prune, wanted_of):
        surface, wanted, walls = wanted_of
        router = PadLatticeJoinRouter(prune=prune)
        answer = router.route(wanted, ledger_of(surface, *wanted, walls=walls))
        return [(trail.kind, cells(trail), trail.ends) for trail in answer], router

    def test_the_answer_is_the_same_with_and_without_the_bound(self):
        surface, row, column = crossing_on(4)
        for name, case in (("crossing", (surface, [row, column], ())), ("four", self.four_points())):
            with self.subTest(name):
                self.assertEqual(self.route(True, case)[0], self.route(False, case)[0])

    def test_the_bound_takes_fewer_states_and_tries_the_same_orders(self):
        _, pruned = self.route(True, self.four_points())
        _, whole = self.route(False, self.four_points())
        self.assertLess(pruned.expanded, whole.expanded)
        self.assertEqual(pruned.orders_tried, whole.orders_tried)

    def test_the_states_of_a_route_are_counted_and_a_search_with_no_states_counts_none(self):
        _, router = self.route(True, self.four_points())
        self.assertGreater(router.expanded, 0)
        surface = board(8, 3)
        wanted = [point(surface, (1, 1), (4, 1))]
        plain = todays_router()
        plain.route(wanted, ledger_of(surface, *wanted))
        self.assertEqual(plain.expanded, 0)


class TheBudgetTest(unittest.TestCase):
    """P1523: the budget of states stops new orders, in every case, and keeps the best so far."""

    def route(self, budget):
        surface, wanted, walls = ThePruneTest.four_points()
        router = PadLatticeJoinRouter(JumperFallback(), budget=budget)
        answer = router.route(wanted, ledger_of(surface, *wanted, walls=walls))
        return [(trail.kind, cells(trail), trail.ends) for trail in answer], router

    def test_the_budget_is_200000_states(self):
        self.assertEqual(SEARCH_BUDGET, 200000)

    def test_a_spent_budget_stops_new_orders_after_the_first_and_keeps_the_best_so_far(self):
        answer, router = self.route(1)
        self.assertEqual(router.orders_tried, 1)
        self.assertEqual(len(answer), 4)

    def test_a_budget_not_spent_changes_nothing(self):
        whole, router = self.route(SEARCH_BUDGET)
        self.assertEqual(router.orders_tried, 24)
        self.assertEqual(whole, self.route(10 ** 9)[0])

    def test_an_order_with_a_jumper_is_stopped_by_the_budget_too(self):
        surface = board(10, 6)
        wanted = [point(surface, (1, 1), (8, 1), (5, 4)), point(surface, (1, 6), (3, 6), names="DEF")]
        walls = [(4, 4), (6, 4), (5, 3), (5, 5)]
        router = PadLatticeJoinRouter(JumperFallback(), budget=1)
        answer = router.route(wanted, ledger_of(surface, *wanted, walls=walls))
        self.assertEqual(router.orders_tried, 1)
        self.assertIn(JUMPER, [trail.kind for trail in answer])

    def test_with_the_prefixes_reused_the_answer_is_the_same_and_the_states_fewer(self):
        surface, wanted, walls = ThePruneTest.four_points()
        runs = []
        for reuse in (True, False):
            router = PadLatticeJoinRouter()
            router.reuse = reuse
            answer = router.route(wanted, ledger_of(surface, *wanted, walls=walls))
            runs.append(([(cells(trail), trail.ends) for trail in answer], router.expanded))
        self.assertEqual(runs[0][0], runs[1][0])
        self.assertLess(runs[0][1], runs[1][1])


if __name__ == "__main__":
    unittest.main()


class TheJumperFallbackTest(unittest.TestCase):
    """P1502 S3b: what joins a connection the lattice left open is one jumper, joint to joint, on the nearest pin pads."""

    @staticmethod
    def asked(surface, wanted, held_cells, apart_cells, walls=()):
        ledger = ledger_of(surface, *wanted, walls=walls)
        held = frozenset(surface.cells[cell] for cell in held_cells)
        apart = frozenset(surface.cells[cell] for cell in apart_cells)
        answer = JumperFallback().connect(wanted[0], held, apart, ledger)
        return answer, ledger

    def test_a_walled_end_gets_one_jumper_on_its_pad_and_the_nearest_held_pin_pad(self):
        surface = board(10, 6)
        wanted = [point(surface, (1, 1), (8, 1), (5, 4))]
        walls = [(4, 4), (6, 4), (5, 3), (5, 5)]
        answer = todays_router(JumperFallback()).route(wanted, ledger_of(surface, *wanted, walls=walls))
        self.assertEqual([trail.ends for trail in answer], [("B", "A"), ("C", "B")])
        self.assertEqual((answer[1].kind, cells(answer[1])), (JUMPER, [(5, 4), (8, 1)]))

    def test_a_held_trail_pad_that_is_nearer_is_not_taken(self):
        surface = board(10, 6)
        wanted = [point(surface, (1, 1), (8, 1), (5, 4))]
        answer, _ = self.asked(surface, wanted, [(1, 1), (5, 1), (8, 1)], [(5, 4)])
        self.assertEqual((cells(answer[0]), answer[0].ends), ([(5, 4), (8, 1)], ("C", "B")))

    def test_the_apart_side_of_a_contact_takes_its_nearer_leg(self):
        surface = board(10, 6)
        wanted = [point(surface, (1, 1), (8, 3), (4, 3), contacts=[((8, 3), (4, 3))])]
        answer, _ = self.asked(surface, wanted, [(1, 1)], [(8, 3), (4, 3)])
        self.assertEqual((cells(answer[0]), answer[0].ends), ([(4, 3), (1, 1)], ("C", "A")))

    def test_a_tie_takes_the_smaller_cells(self):
        surface = board(10, 6)
        wanted = [point(surface, (1, 5), (3, 3), (1, 1))]
        answer, _ = self.asked(surface, wanted, [(1, 5), (1, 1)], [(3, 3)])
        self.assertEqual((cells(answer[0]), answer[0].ends), ([(3, 3), (1, 1)], ("B", "C")))

    def test_a_tie_between_two_legs_of_the_open_end_takes_the_smaller_cell(self):
        surface = board(10, 6)
        wanted = [point(surface, (1, 3), (5, 4), (5, 2), contacts=[((5, 4), (5, 2))])]
        answer, _ = self.asked(surface, wanted, [(1, 3)], [(5, 4), (5, 2)])
        self.assertEqual((cells(answer[0]), answer[0].ends), ([(5, 2), (1, 3)], ("C", "A")))

    def test_two_ends_of_one_walled_in_contact_get_one_jumper(self):
        surface = board(10, 7)
        wanted = [point(surface, (1, 1), (5, 4), (5, 5), contacts=[((5, 4), (5, 5))])]
        walls = [(4, 4), (6, 4), (5, 3), (4, 5), (6, 5), (5, 6)]
        answer = todays_router(JumperFallback()).route(wanted, ledger_of(surface, *wanted, walls=walls))
        self.assertEqual([(join.kind, cells(join), join.ends) for join in answer], [(JUMPER, [(5, 4), (1, 1)], ("B", "A"))])

    def test_the_ledger_is_unchanged(self):
        surface = board(10, 6)
        wanted = [point(surface, (1, 1), (8, 1), (5, 4))]
        ledger = ledger_of(surface, *wanted)
        before = dict(ledger.taken)
        held, apart = frozenset([surface.cells[(1, 1)]]), frozenset([surface.cells[(5, 4)]])
        JumperFallback().connect(wanted[0], held, apart, ledger)
        self.assertEqual(ledger.taken, before)

    def test_the_same_input_gives_the_same_answer(self):
        surface = board(10, 6)
        wanted = [point(surface, (1, 1), (8, 1), (5, 4))]
        one, _ = self.asked(surface, wanted, [(1, 1), (8, 1)], [(5, 4)])
        two, _ = self.asked(surface, wanted, [(8, 1), (1, 1)], [(5, 4)])
        self.assertEqual(one, two)
