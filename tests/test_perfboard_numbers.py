"""
P1523 step 1: today's numbers, pinned before the router moves. The counting helper `perfboard_numbers` gives, on the viewer's
perfboard fixture as it was on b63dcd11, 83 pitches, 13 bends, 28 tight pads and 14 pads beside a pin; and today's router
(breadth first) gives the same on both projects. The five trails of button-light are kept hole by hole in a small data file, so
that today's bytes stay pinned after the default changes.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_perfboard_numbers
"""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from perfboard_numbers import RoutedProject, TrailNumbers, cell_of  # noqa: E402
from spark.perfboard.trail_router import JumperFallback, PadLatticeJoinRouter  # noqa: E402
from spark.perfboard.trail_search import BreadthFirstTrailSearch, WeightedTrailSearch  # noqa: E402

DATA = ROOT / "tests" / "data" / "perfboard"
TODAY = json.loads((DATA / "button-light.breadth-first.joins.json").read_text())["joins"]


def todays_router():
    """The planner's router as it was before P1523: breadth first, the first order that joins everything."""
    return PadLatticeJoinRouter(JumperFallback(), search=BreadthFirstTrailSearch())


class TheCountingRulesTest(unittest.TestCase):
    def test_a_pad_name_is_a_column_and_a_row(self):
        self.assertEqual([cell_of("a12"), cell_of("c1"), cell_of("aa3")], [(12, 1), (1, 3), (3, 27)])

    def test_bends_and_a_pad_beside_a_pin_of_another_net_are_counted(self):
        joins = [{"kind": "bridge", "holes": ["a1", "a2", "b2", "b3"], "ends": ["P A", "P B"]},
                 {"kind": "bridge", "holes": ["a6", "a5", "a4", "a3"], "ends": ["Q A", "Q B"]}]
        numbers = TrailNumbers(joins, {"a1", "b3", "a6", "a3"})
        self.assertEqual((numbers.length, numbers.bends, numbers.most_bends), (6, 2, 2))
        self.assertEqual((numbers.rows[0]["beside_pin"], numbers.rows[1]["beside_pin"], numbers.tight, numbers.gap), (1, 0, 0, 1))

    def test_two_trails_side_by_side_have_a_tight_pad_each_pad_and_two_ends_of_one_net_are_one_net(self):
        side = [{"kind": "bridge", "holes": ["c1", "c2", "c3", "c4"], "ends": ["X A", "X B"]},
                {"kind": "bridge", "holes": ["d1", "d2", "d3", "d4"], "ends": ["Y A", "Y B"]}]
        pins = {"c1", "c4", "d1", "d4"}
        self.assertEqual(TrailNumbers(side, pins).tight, 4)
        same = [side[0], dict(side[1], ends=["X B", "Y B"])]
        self.assertEqual(TrailNumbers(same, pins).tight, 0)


class TheFixtureTest(unittest.TestCase):
    """The viewer's perfboard fixture moved once, in step 4 (P1523). The gate of step 1 stays on today's five trails, kept in the
    small joins file, with the pins of the fixture's parts, which did not move."""

    @staticmethod
    def scene():
        return json.loads((ROOT / "screens" / "tests" / "fixtures" / "button-light.perfboard.scene.json").read_text())["data"]

    def pins(self):
        return {pin["hole"] for part in self.scene()["parts"] for pin in part["pins"]}

    def test_todays_five_trails_give_83_13_28_and_14(self):
        numbers = TrailNumbers(TODAY, self.pins())
        self.assertEqual((numbers.length, numbers.bends, numbers.tight, numbers.beside_pin), (83, 13, 28, 14))
        self.assertEqual((numbers.rows[3]["length"], numbers.rows[3]["bends"]), (48, 8))

    def test_the_fixture_holds_the_weighted_trails_of_button_light(self):
        numbers = TrailNumbers(self.scene()["joins"], self.pins())
        self.assertEqual((numbers.length, numbers.bends, numbers.tight, numbers.beside_pin), (83, 10, 4, 6))


class TodaysRouterTest(unittest.TestCase):
    def test_button_light_gives_todays_numbers_and_todays_five_trails(self):
        routed = RoutedProject("button-light", todays_router())
        numbers = routed.numbers
        self.assertEqual((numbers.length, numbers.bends, numbers.tight, numbers.beside_pin, numbers.jumpers), (83, 13, 28, 14, 0))
        self.assertEqual([{"kind": trail.kind, "holes": [hole.name for hole in trail.holes], "ends": list(trail.ends)}
                          for trail in routed.trails], TODAY)

    def test_button_light_xiao_gives_todays_numbers(self):
        numbers = RoutedProject("button-light-xiao", todays_router()).numbers
        # The spike counted 14 tight pads here: one pad where a branch meets its trail lay tight to another net's and was counted in
        # both trails. `TightPads` counts each pad once, 13, and button-light's 28 holds because no branch meets a pad that is tight.
        self.assertEqual((numbers.length, numbers.bends, numbers.tight, numbers.beside_pin, numbers.jumpers), (56, 21, 13, 15, 0))


def weighted_router(spacing="one-free-pad"):
    return PadLatticeJoinRouter(JumperFallback(), search=WeightedTrailSearch(spacing))


class TheWeightedPassLinesTest(unittest.TestCase):
    """The weighted member's lines that bind (the spike P1544's run A): they hold whatever a tie does to the exact numbers."""

    def test_button_light_joins_five_of_five_with_no_jumper_and_no_difference_inside_the_lines(self):
        routed = RoutedProject("button-light", weighted_router())
        numbers = routed.numbers
        self.assertEqual((len(routed.trails), routed.connections, numbers.jumpers, routed.differences), (5, 5, 0, []))
        self.assertLessEqual(numbers.most_bends, 5)
        self.assertLessEqual(numbers.bends, 10)
        self.assertLessEqual(numbers.length, 88)
        self.assertLessEqual(numbers.tight, 6)
        self.assertLessEqual(numbers.beside_pin, 8)

    def test_button_light_xiao_joins_every_connection_with_no_jumper_and_no_more_than_todays_bends_tight_and_beside_pin(self):
        routed = RoutedProject("button-light-xiao", weighted_router())
        numbers = routed.numbers
        self.assertEqual((len(routed.trails), routed.connections, numbers.jumpers, routed.differences), (5, 5, 0, []))
        self.assertLessEqual(numbers.bends, 21)
        self.assertLessEqual(numbers.tight, 13)
        self.assertLessEqual(numbers.beside_pin, 15)


class TheWeightedNumbersTest(unittest.TestCase):
    """The exact numbers of the weighted member, pinned as the build saw them (the plan expected 83, 10, 4, 6 and 43, 8, 8, 5)."""

    @staticmethod
    def numbers(name, spacing="one-free-pad"):
        routed = RoutedProject(name, weighted_router(spacing))
        n = routed.numbers
        return (n.length, n.bends, n.tight, n.beside_pin, n.jumpers), routed.router

    def test_one_free_pad_gives_83_10_4_6_on_button_light_and_43_8_8_5_on_xiao(self):
        self.assertEqual(self.numbers("button-light")[0], (83, 10, 4, 6, 0))
        self.assertEqual(self.numbers("button-light-xiao")[0], (43, 8, 8, 5, 0))

    def test_close_gives_the_same_length_and_bends_with_25_tight_pads_on_button_light(self):
        self.assertEqual(self.numbers("button-light", "close")[0], (83, 10, 25, 10, 0))

    def test_strict_leaves_no_tight_pad_and_no_pad_beside_a_pin_but_one_jumper_on_button_light(self):
        found, _ = self.numbers("button-light", "strict")
        self.assertEqual(found, (131, 12, 0, 0, 1))

    def test_the_states_taken_stay_under_a_tenth_over_what_the_build_saw(self):
        """The ceiling, a count of states, not seconds: 35 792 on button-light and 44 362 on xiao, each plus a tenth. (Before the
        orders reused their shared points, 50 143 and 49 009.)"""
        self.assertLessEqual(self.numbers("button-light")[1].expanded, 39371)
        self.assertLessEqual(self.numbers("button-light-xiao")[1].expanded, 48798)

    def test_the_speed_step_changes_no_trail_the_same_five_with_and_without_reuse_and_prune(self):
        """P1523 step 5, the exact speed step: orders that reuse their shared points and a bound that cuts what cannot win."""
        answers = []
        for prune, reuse in ((True, True), (True, False), (False, False)):
            router = PadLatticeJoinRouter(JumperFallback(), prune=prune)
            router.reuse = reuse
            answers.append([(trail.kind, [hole.name for hole in trail.holes], trail.ends)
                            for trail in RoutedProject("button-light", router).trails])
        self.assertEqual(answers[0], answers[1])
        self.assertEqual(answers[0], answers[2])

    def test_it_tries_24_orders_of_four_points(self):
        self.assertEqual(self.numbers("button-light")[1].orders_tried, 24)


if __name__ == "__main__":
    unittest.main()
