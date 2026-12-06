"""
P1537, P1591: the one label placer of the layout area (`spark.layout.label_placer`): a label takes the first of its tries that is clear of
everything taken, and is taken itself. The breadboard's captions and the perfboard's labels and the preview's tags go through it.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_label_placer
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from spark.breadboard.spacing import BodyBox  # noqa: E402
from spark.layout.label_placer import Box, Label, LabelPlacer, polyline_boxes  # noqa: E402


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

    def test_the_breadboard_s_body_box_is_this_box(self):
        self.assertIsInstance(BodyBox(0, 0, 1, 1), Box)


if __name__ == "__main__":
    unittest.main()
