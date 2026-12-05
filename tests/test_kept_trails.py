"""
P1552: a perfboard trail kept through one pad (`PerfboardJoinEditRules`), on the small lattices of test_trail_router.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_kept_trails
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from spark.layout.layout_edits import EditKeepingJoinRouter, JoinEdit  # noqa: E402
from spark.layout.placement import NotHereResult  # noqa: E402
from spark.perfboard.kept_trails import PerfboardJoinEditRules  # noqa: E402
from spark.perfboard.trail_router import PadLatticeJoinRouter  # noqa: E402
from spark.perfboard.trail_search import WeightedTrailSearch  # noqa: E402
from test_trail_router import board, cells, ledger_of, point  # noqa: E402


def rules():
    return PerfboardJoinEditRules(WeightedTrailSearch())


class TheHeldTrailTest(unittest.TestCase):
    def setUp(self):
        self.surface = board(10, 6)
        self.point = point(self.surface, (1, 1), (8, 1))  # ends A and B
        self.ledger = ledger_of(self.surface, self.point)

    def hold(self, *holes, ends=("A", "B")):
        return rules().hold(JoinEdit(ends, holes), self.point, self.ledger)

    def test_it_runs_from_the_later_end_through_the_pad_to_the_earlier_end_and_uses_no_pad_twice(self):
        trail = self.hold("5.4")
        found = cells(trail)
        self.assertEqual((found[0], found[-1], trail.ends), ((8, 1), (1, 1), ("B", "A")))
        self.assertIn((5, 4), found)
        self.assertEqual(len(found), len(set(found)))
        self.assertTrue(all(abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1 for a, b in zip(found, found[1:])))
        self.assertEqual({hole.name for hole in trail.holes[1:-1]} - set(self.ledger.taken), set())  # claimed

    def test_a_taken_pad_is_hole_taken_and_a_rail_hole_is_hole_unknown(self):
        self.ledger.taken["5.4"] = "a wall"
        self.assertEqual(self.hold("5.4").code, "hole_taken")
        surface = board(10, 6)
        surface.pin_holes = [hole for hole in surface.holes if hole.name != "6.4"]
        surface._takes_a_pin = {hole.name for hole in surface.pin_holes}
        found = rules().hold(JoinEdit(("A", "B"), ("6.4",)), self.point, ledger_of(surface, self.point))
        self.assertEqual(found.code, "hole_unknown")

    def test_a_pad_walled_in_has_no_trail_through_and_claims_nothing(self):
        before = dict(self.ledger.taken)
        for cell in ((5, 3), (4, 4), (6, 4), (5, 5)):
            self.ledger.taken[self.surface.cells[cell].name] = "a wall"
        before = dict(self.ledger.taken)
        self.assertEqual(self.hold("5.4").code, "no_trail_through")
        self.assertEqual(self.ledger.taken, before)

    def test_two_holes_are_through_one_pad(self):
        self.assertEqual(self.hold("5.4", "5.5").code, "through_one_pad")

    def test_a_one_end_edit_matches_nothing_and_two_ends_of_a_bigger_point_match(self):
        big = point(self.surface, (1, 1), (8, 1), (5, 6))
        self.assertFalse(rules().matches(JoinEdit(("A",), ("5.4",)), big))
        self.assertTrue(rules().matches(JoinEdit(("A", "B"), ("5.4",)), big))
        self.assertTrue(rules().matches(JoinEdit(("C", "A"), ("5.4",)), big))


class TheRestTest(unittest.TestCase):
    def route(self, *cells_of_ends):
        surface = board(10, 8)
        wanted = [point(surface, *cells_of_ends)]
        ledger = ledger_of(surface, *wanted)
        router = EditKeepingJoinRouter(PadLatticeJoinRouter(), [JoinEdit(("A", "B"), ("5.4",))], rules())
        return router.route(wanted, ledger), wanted

    def test_a_third_end_routes_to_the_kept_trail(self):
        answer, wanted = self.route((1, 1), (8, 1), (5, 8))
        self.assertEqual([trail.ends[0] for trail in answer], ["B", "C"])
        pads = set(cells(answer[0]))
        self.assertIn(cells(answer[1])[-1], pads)  # it meets a pad of the kept trail
        self.assertEqual(answer[1].ends[1], "A")  # whose owner is the earlier end

    def test_a_fourth_end_does_too(self):
        answer, wanted = self.route((1, 1), (8, 1), (5, 8), (10, 8))
        self.assertEqual([trail.ends[0] for trail in answer], ["B", "C", "D"])
        used = [cell for trail in answer for cell in cells(trail)[1:-1]]
        self.assertEqual(len(used), len(set(used)))
        self.assertEqual({name for trail in answer for name in trail.ends}, {"A", "B", "C", "D"})
        pins = {(1, 1), (8, 1), (5, 8), (10, 8)}  # every end's pin pad is on a trail
        self.assertEqual(pins - {cell for trail in answer for cell in cells(trail)}, set())

    def test_two_ends_leave_no_rest(self):
        surface = board(10, 8)
        two = point(surface, (1, 1), (8, 1))
        trail = rules().hold(JoinEdit(("A", "B"), ("5.4",)), two, ledger_of(surface, two))
        self.assertIsNone(rules().rest(two, trail))
        self.assertNotIsInstance(trail, NotHereResult)


if __name__ == "__main__":
    unittest.main()
