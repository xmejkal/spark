"""
P1537 (#2192): `PartLabels`, a label for each part of a perfboard, the canvas's dark pill. It stands on free pads within 3 pitches of its part, trying
below, above, right, then left, and keeps clear of every body, pin, trail ring and label; with no free place it stands in the lane under the board with a
leader to its part.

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
from spark.layout.label_placer import Box  # noqa: E402
from spark.perfboard.part_labels import PartLabels, label_data  # noqa: E402

PITCH = 9.6


def board(width=200, height=100):
    return SimpleNamespace(pitch=PITCH, body=SimpleNamespace(width=width, height=height))


def part(name, left, top, width=20, height=10):
    placed = PlacedPart(name, "t", {}, left, top, 0, {}, {"name": name + " part"})
    return placed, {"size": (width, height), "center": (width / 2, height / 2), "pins": {}}


def trail(*points):
    return SimpleNamespace(holes=[SimpleNamespace(x=x, y=y) for x, y in points])


LABELS = PartLabels(PxLabelMeasure)


class ThePlaceTest(unittest.TestCase):
    def test_a_part_with_room_has_its_pill_below_it_at_the_canvas_size_and_no_leader(self):
        label = LABELS.place(board(), [part("A", 50, 20)], [])["A"]
        self.assertIsNone(label.leader)
        self.assertEqual(label.label.words, "A part")
        pill = label.pill
        self.assertAlmostEqual(pill.bottom - pill.top, 1.8 * PITCH)  # the canvas's 1.8 pitch high
        self.assertAlmostEqual(label.label.size, 1.3 * PITCH)  # and its words 1.3 pitch
        self.assertEqual((pill.left, pill.top > 30), (50, True))
        self.assertTrue(pill.left < label.label.x and label.label.x + label.label.width < pill.right)  # the words are inside the pill

    def test_a_trail_below_sends_it_above_and_two_labels_never_meet(self):
        wall = trail(*[(x, y) for y in range(63, 120, 5) for x in range(0, 300, 5)])  # a band of trail under the part, deeper than 3 pitches
        labels = LABELS.place(board(300, 200), [part("A", 50, 40), part("B", 220, 150)], [wall])
        self.assertLess(labels["A"].pill.bottom, 40)
        self.assertFalse(labels["A"].pill.meets(labels["B"].pill, 0))

    def test_with_no_free_place_the_pill_stands_in_the_lane_under_the_board_with_a_leader(self):
        label = LABELS.place(board(80, 60), [part("A", 0, 0, 80, 60)], [])["A"]
        self.assertGreater(label.pill.top, 60)
        self.assertEqual(label.leader[1][1], 60)  # to the foot of its body
        self.assertGreaterEqual(label.pill.left, 0)
        self.assertLessEqual(label.pill.bottom, 60 + PartLabels.LANE_TOP_PX + PartLabels.lane_height(PITCH))  # inside the lane that the face box holds

    def test_two_long_labels_with_no_free_place_take_two_rows_of_the_lane_and_never_meet(self):
        labels = LABELS.place(board(160, 60), [part("AAAAAAAA", 0, 0, 60, 60), part("BBBBBBBB", 60, 0, 60, 60)], [])
        self.assertFalse(labels["AAAAAAAA"].pill.meets(labels["BBBBBBBB"].pill, 0))
        self.assertEqual({label.leader is not None for label in labels.values()}, {True})
        self.assertEqual(len({label.pill.top for label in labels.values()}), 2)

    def test_a_pill_stays_within_the_board_unless_it_is_in_the_lane(self):
        for label in LABELS.place(board(), [part("A", 0, 0), part("B", 180, 90)], []).values():
            box = label.pill
            self.assertTrue(label.leader or (box.left >= 0 and box.top >= 0 and box.right <= 200 and box.bottom <= 100))

    def test_a_label_is_not_over_a_trail(self):
        label = LABELS.place(board(), [part("A", 50, 20)], [trail((40, 36), (80, 36))])["A"]
        self.assertGreater(label.pill.top, 36 + PartLabels.RING_REACH)  # the nearest try below that clears the trail and the ring of its pads

    def test_a_label_keeps_clear_of_the_ring_of_a_pad_of_a_trail(self):
        label = LABELS.place(board(), [part("A", 50, 20)], [trail((70, 27), (70, 28))])["A"]  # inside the part's box, so only its ring reaches the first place below
        self.assertFalse(label.pill.meets(Box(70 - 5.5, 27 - 5.5, 70 + 5.5, 28 + 5.5), 0))

    def test_a_label_is_not_over_a_pin_that_no_body_covers(self):
        placed, size = part("A", 50, 20)
        label = LABELS.place(board(), [(placed._replace(holes={"1": SimpleNamespace(x=55, y=36)}), size)], [])["A"]
        self.assertFalse(label.pill.meets(Box(52.5, 33.5, 57.5, 38.5), 0))

    def test_a_label_stands_within_3_pitches_of_its_part_or_in_the_lane(self):
        wall = trail(*[(x, y) for y in range(0, 100, 4) for x in range(0, 300, 4)])  # all the room round the part out to 3 pitches and a little more
        label = LABELS.place(board(400, 300), [part("A", 90, 40)], [wall])["A"]
        self.assertGreater(label.pill.top, 300)  # not a try 4 pitches or more out: the lane, with its leader
        self.assertIsNotNone(label.leader)

    def test_the_scene_s_label_has_the_words_the_pill_and_the_leader(self):
        data = label_data(LABELS.place(board(80, 60), [part("A", 0, 0, 80, 60)], [])["A"])
        self.assertEqual((data["words"], data["named"], len(data["box"]), len(data["leader"])), ("A part", True, 4, 2))


if __name__ == "__main__":
    unittest.main()
