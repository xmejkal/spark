"""
P1537 (#2192): `PartLabels`, a label for each part of a perfboard. It stands on free pads within 3 pitches of its part, trying below, above, right, then
left, and keeps clear of every body, pin, trail and label; with no free place it stands in the lane under the board with a leader to its part.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_part_labels
"""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from spark.breadboard.drawing import PlacedPart  # noqa: E402
from spark.breadboard.label_measure import PxLabelMeasure  # noqa: E402
from spark.perfboard.part_labels import PartLabels  # noqa: E402

PITCH = 9.6


def board(width=200, height=100):
    return SimpleNamespace(pitch=PITCH, body=SimpleNamespace(width=width, height=height))


def part(name, left, top, width=20, height=10):
    placed = PlacedPart(name, "t", {}, left, top, 0, {}, {"name": name + " part"})
    return placed, {"size": (width, height), "center": (width / 2, height / 2), "pins": {}}


def trail(*points):
    return SimpleNamespace(holes=[SimpleNamespace(x=x, y=y) for x, y in points])


LABELS = PartLabels(PxLabelMeasure(7))


class ThePlaceTest(unittest.TestCase):
    def test_a_part_with_room_has_its_label_below_it_and_no_leader(self):
        label = LABELS.place(board(), [part("A", 50, 20)], [])["A"]
        self.assertIsNone(label.leader)
        self.assertEqual(label.caption.words, "A part")
        self.assertEqual((label.caption.x, label.caption.box().top > 30), (50, True))

    def test_a_trail_below_sends_it_above_and_two_labels_never_meet(self):
        wall = trail(*[(x, y) for y in range(33, 70, 5) for x in range(0, 200, 5)])  # a band of trail under the part, deeper than 3 pitches
        labels = LABELS.place(board(), [part("A", 50, 20), part("B", 120, 80)], [wall])
        self.assertLess(labels["A"].caption.box().bottom, 20)
        self.assertFalse(labels["A"].caption.box().meets(labels["B"].caption.box(), 0))

    def test_with_no_free_place_the_label_stands_in_the_lane_under_the_board_with_a_leader(self):
        label = LABELS.place(board(60, 40), [part("A", 0, 0, 60, 40)], [])["A"]
        self.assertGreater(label.caption.y, 40)
        self.assertEqual(label.leader[1][1], 40)  # to the foot of its body
        self.assertGreaterEqual(label.caption.x, 0)

    def test_a_label_stays_within_the_board(self):
        for label in LABELS.place(board(), [part("A", 0, 0), part("B", 180, 90)], []).values():
            box = label.caption.box()
            self.assertTrue(label.leader or (box.left >= 0 and box.top >= 0 and box.right <= 200 and box.bottom <= 100))

    def test_a_label_is_not_over_a_pin_or_a_trail(self):
        placed, size = part("A", 50, 20)
        placed = placed._replace(holes={"1": SimpleNamespace(x=55, y=36)})
        label = LABELS.place(board(), [(placed, size)], [trail((40, 38), (80, 38))])["A"]
        self.assertTrue(label.caption.box().top > 40 or label.caption.box().bottom < 20 or label.caption.x != 50)


if __name__ == "__main__":
    unittest.main()
