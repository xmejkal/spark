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
from spark.layout.label_placer import Box, LabelPlacer  # noqa: E402


class Label:
    def __init__(self, left):
        self.left = left

    def box(self):
        return Box(self.left, 0, self.left + 10, 10)


class TheLabelPlacerTest(unittest.TestCase):
    def test_a_label_takes_the_first_try_that_is_clear_of_what_is_taken(self):
        placer = LabelPlacer([Box(0, 0, 10, 10)], clear=1)
        self.assertEqual(placer.place([Label(0), Label(5), Label(10), Label(40)], Label(99)).left, 40)

    def test_the_clear_is_the_least_space_kept(self):
        self.assertEqual(LabelPlacer([Box(0, 0, 10, 10)], clear=3).place([Label(12), Label(14)], Label(99)).left, 14)

    def test_with_no_clear_try_it_takes_the_fallback(self):
        self.assertEqual(LabelPlacer([Box(0, 0, 100, 10)], clear=1).place([Label(0), Label(20)], Label(99)).left, 99)

    def test_a_placed_label_is_taken_for_the_next_and_the_fallback_too(self):
        placer = LabelPlacer([], clear=1)
        self.assertEqual([placer.place([Label(0), Label(20)], Label(99)).left for _ in range(3)], [0, 20, 99])
        self.assertEqual(len(placer.taken), 3)

    def test_the_breadboard_s_body_box_is_this_box(self):
        self.assertIsInstance(BodyBox(0, 0, 1, 1), Box)


if __name__ == "__main__":
    unittest.main()
