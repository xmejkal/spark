"""
P1537, P1591: the one label placer of the layout area (`spark.layout.label_placer`): a label takes the first of its tries that is clear of
everything taken, and is taken itself. The breadboard's captions and the perfboard's labels and the preview's tags go through it.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_label_placer
"""

import collections
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from spark.breadboard.spacing import BodyBox  # noqa: E402
from spark.layout.label_placer import Box, Label, LabelPlacer, LightBox, polyline_boxes  # noqa: E402


class Try:
    """A try that stands at `left`, 10 wide and 10 high."""

    def __init__(self, left):
        self.left = left

    def box(self):
        return Box(self.left, 0, self.left + 10, 10)


class TheLabelPlacerTest(unittest.TestCase):
    def test_a_label_takes_the_first_try_that_is_clear_of_what_is_taken(self):
        placer = LabelPlacer([Box(0, 0, 10, 10)], clear=1)
        self.assertEqual(placer.place([Try(0), Try(5), Try(10), Try(40)], Try(99)).left, 40)

    def test_the_clear_is_the_least_space_kept(self):
        self.assertEqual(LabelPlacer([Box(0, 0, 10, 10)], clear=3).place([Try(12), Try(14)], Try(99)).left, 14)

    def test_with_no_clear_try_it_takes_the_fallback(self):
        self.assertEqual(LabelPlacer([Box(0, 0, 100, 10)], clear=1).place([Try(0), Try(20)], Try(99)).left, 99)

    def test_a_placed_label_is_taken_for_the_next_and_the_fallback_too(self):
        placer = LabelPlacer([], clear=1)
        self.assertEqual([placer.place([Try(0), Try(20)], Try(99)).left for _ in range(3)], [0, 20, 99])
        self.assertEqual(len(placer.taken), 3)

    def test_a_label_outside_the_bounds_is_no_try_and_the_fallback_may_lie_outside(self):
        placer = LabelPlacer([], clear=1, bounds=Box(0, 0, 50, 50))
        self.assertEqual(placer.place([Try(45), Try(30)], Try(99)).left, 30)  # 45 + 10 is past the bounds
        self.assertEqual(placer.place([Try(45)], Try(99)).left, 99)

    def test_clear_of_gives_the_first_try_or_none_and_takes_nothing(self):
        placer = LabelPlacer([Box(0, 0, 10, 10)], clear=1)
        self.assertEqual((placer.clear_of([Try(5), Try(40)]).left, placer.clear_of([Try(5)]), len(placer.taken)), (40, None, 1))

    def test_polyline_boxes_stand_every_step_along_each_piece_and_on_a_single_point(self):
        boxes = polyline_boxes([(0, 0), (10, 0)], reach=1, step=5)
        self.assertEqual([box.left for box in boxes], [-1, 4, 9])
        self.assertEqual(polyline_boxes([(3, 4)], reach=1, step=5), [Box(2, 3, 4, 5)])
        self.assertEqual(polyline_boxes([], reach=1, step=5), [])

    def test_a_label_has_its_box_from_its_baseline_and_is_named_unless_it_says_it_is_not(self):
        label = Label("ab", 10, 20, 8, 30)
        self.assertEqual((label.box(), label.named), (Box(10, 14, 40, 22), True))
        self.assertFalse(Label("ab", 10, 20, 8, 30, False).named)

    def test_with_no_clear_try_the_ranked_place_covers_a_light_box_before_a_heavy_one_and_one_before_two(self):
        """P1668: a body weighs more than a mark; the earlier try wins a tie; a try out of the bounds is last."""
        placer = LabelPlacer([Box(0, 0, 10, 10), LightBox(20, 0, 30, 10), LightBox(30, 0, 40, 10)], 0, Box(0, 0, 100, 10))
        self.assertEqual(placer.place_ranked([Try(0), Try(20), Try(25)]).left, 20)  # the body, one mark, two marks: the one mark's
        self.assertEqual(placer.place_ranked([Try(0), Try(40)]).left, 40)  # a clear try beats the body at 0
        self.assertEqual(LabelPlacer([Box(0, 0, 10, 10)], 0, Box(0, 0, 100, 10)).place_ranked([Try(95), Try(0)]).left, 0)  # 95 is out of the bounds
        self.assertEqual(LabelPlacer([], 0).place_ranked([Try(7), Try(3)]).left, 7)  # a clear first try

    def test_the_breadboard_s_body_box_is_this_box(self):
        self.assertIsInstance(BodyBox(0, 0, 1, 1), Box)


class Dot(collections.namedtuple("Dot", "x y")):
    """A try 10 wide and 10 high whose top left is (x, y)."""

    def box(self):
        return Box(self.x, self.y, self.x + 10, self.y + 10)


class TheNearTest(unittest.TestCase):
    AROUND = [Box(0, 0, 10, 10)]

    def test_the_gap_is_the_px_between_two_boxes(self):
        self.assertEqual((Box(0, 0, 10, 10).gap(Box(13, 0, 20, 10)), Box(0, 0, 10, 10).gap(Box(13, 14, 20, 20)),
                          Box(0, 0, 10, 10).gap(Box(5, 5, 20, 20))), (3, 5, 0))

    def test_the_near_tries_lie_within_the_reach_nearest_first(self):
        found = LabelPlacer.near(Dot(0, 0), self.AROUND, 6, 2)
        gaps = [one.box().gap(self.AROUND[0]) for one in found]
        self.assertEqual((gaps == sorted(gaps), max(gaps) <= 6, gaps[0]), (True, True, 0))
        self.assertEqual(LabelPlacer.near(Dot(0, 0), [], 6, 2), [])

    def test_a_label_with_no_clear_try_takes_the_nearest_place_then_one_over_a_light_box_else_the_fallback(self):
        taken = [Box(0, 0, 10, 10)]
        found = LabelPlacer(taken, 1).place_near([Dot(0, 0)], lambda: LabelPlacer.near(Dot(0, 0), self.AROUND, 6, 2), Dot(99, 99))
        self.assertEqual((found.box().gap(Box(0, 0, 10, 10)) > 1, found.box().gap(Box(0, 0, 10, 10)) <= 6), (True, True))
        every = [LightBox(-30, -30, 40, 40)]
        light = LabelPlacer(every, 0).place_near([Dot(0, 0)], lambda: LabelPlacer.near(Dot(0, 0), self.AROUND, 6, 2), Dot(99, 99))
        self.assertTrue(light.box().gap(Box(0, 0, 10, 10)) <= 6 and light != Dot(99, 99))
        heavy = [Box(-30, -30, 40, 40)]
        self.assertEqual(LabelPlacer(heavy, 0).place_near([Dot(0, 0)], lambda: LabelPlacer.near(Dot(0, 0), self.AROUND, 6, 2), Dot(99, 99)), Dot(99, 99))

    def test_with_outside_a_label_takes_a_clear_place_outside_the_bounds_before_the_fallback(self):
        # P2039: the bounds hold only the taken box, so every clear near place lies outside them
        taken, bounds = [Box(0, 0, 10, 10)], Box(0, 0, 10, 10)
        def near():
            return LabelPlacer.near(Dot(0, 0), self.AROUND, 6, 2)
        outside = LabelPlacer(taken, 1, bounds).place_near([Dot(0, 0)], near, Dot(99, 99), outside=True)
        self.assertEqual((outside != Dot(99, 99), outside.box().gap(Box(0, 0, 10, 10)) > 1), (True, True))
        self.assertEqual(LabelPlacer(taken, 1, bounds).place_near([Dot(0, 0)], near, Dot(99, 99)), Dot(99, 99))


if __name__ == "__main__":
    unittest.main()
