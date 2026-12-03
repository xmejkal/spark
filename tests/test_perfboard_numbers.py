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

DATA = ROOT / "tests" / "data" / "perfboard"
TODAY = json.loads((DATA / "button-light.breadth-first.joins.json").read_text())["joins"]


def todays_router():
    """The planner's router as it was before P1523: breadth first, the first order that joins everything."""
    return PadLatticeJoinRouter(JumperFallback())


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
    def test_todays_fixture_gives_83_13_28_and_14(self):
        scene = json.loads((ROOT / "screens" / "tests" / "fixtures" / "button-light.perfboard.scene.json").read_text())["data"]
        pins = {pin["hole"] for part in scene["parts"] for pin in part["pins"]}
        numbers = TrailNumbers(scene["joins"], pins)
        self.assertEqual((numbers.length, numbers.bends, numbers.tight, numbers.beside_pin), (83, 13, 28, 14))
        self.assertEqual((numbers.rows[3]["length"], numbers.rows[3]["bends"]), (48, 8))


class TodaysRouterTest(unittest.TestCase):
    def test_button_light_gives_todays_numbers_and_todays_five_trails(self):
        routed = RoutedProject("button-light", todays_router())
        numbers = routed.numbers
        self.assertEqual((numbers.length, numbers.bends, numbers.tight, numbers.beside_pin, numbers.jumpers), (83, 13, 28, 14, 0))
        self.assertEqual([{"kind": trail.kind, "holes": [hole.name for hole in trail.holes], "ends": list(trail.ends)}
                          for trail in routed.trails], TODAY)

    def test_button_light_xiao_gives_todays_numbers(self):
        numbers = RoutedProject("button-light-xiao", todays_router()).numbers
        self.assertEqual((numbers.length, numbers.bends, numbers.tight, numbers.beside_pin, numbers.jumpers), (56, 21, 14, 15, 0))


if __name__ == "__main__":
    unittest.main()
