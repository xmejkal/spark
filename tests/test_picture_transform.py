"""
Proof that a picture with pins is placed by them (P1450 L1): at true scale, 96 px to the inch, its pins' mean on the mean of
the part's holes and turned with the part, whatever the part's corner and turn.

    python3 -m unittest tests.test_picture_transform
"""

import math
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401
from fakes import placed_part  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from spark.breadboard.picture_transform import PictureTransform  # noqa: E402
from spark.layout.surface import Hole  # noqa: E402

CENTER = (20.0, 10.0)
PINS = {"A": (1.0, 1.0), "C": (3.54, 1.0)}


def _rotate(x, y, degrees):
    radians = math.radians(degrees)
    return x * math.cos(radians) - y * math.sin(radians), x * math.sin(radians) + y * math.cos(radians)


def part_turned(degrees, left=50.0, top=30.0):
    """A part whose pins A and C lie at (10, 5) and (19.6, 5) in its own frame, placed at (left, top) and turned about
    CENTER, as the planner does (the holes are where the pins land on the sheet)."""
    holes = {}
    for name, (x, y) in {"A": (10.0, 5.0), "C": (19.6, 5.0)}.items():
        turned = _rotate(x - CENTER[0], y - CENTER[1], degrees)
        holes[name] = Hole(name, left + CENTER[0] + turned[0], top + CENTER[1] + turned[1], None, 0)
    return placed_part("wokwi-led", holes=holes, left=left, top=top, rotate=degrees)


def on_the_sheet(text, part, x, y, center=CENTER):
    """Where picture point (x, y) lands when the part's own transform (its corner, then its turn about CENTER) is run on
    the group whose transform is `text`; `center` is the turn's centre."""
    move, scale, back = (tuple(float(number) for number in group.split()) for group in re.findall(r"\(([^)]*)\)", text))
    px, py = move[0] + scale[0] * (x + back[0]), move[1] + scale[1] * (y + back[1])
    turned = _rotate(px - center[0], py - center[1], part.rotate)
    return part.left + center[0] + turned[0], part.top + center[1] + turned[1]


class ThePictureTransformTest(unittest.TestCase):
    def test_a_five_millimetre_circle_is_18_9_px_across(self):
        transform = PictureTransform.by_pins(PINS, part_turned(0))
        across = transform.point(0.0, 0.0), transform.point(5.0, 0.0)
        self.assertAlmostEqual(across[1][0] - across[0][0], 18.9, delta=0.1)
        self.assertIn("scale(3.78 3.78)", transform.svg(part_turned(0), CENTER))

    def test_the_pins_mean_lands_on_the_holes_mean_at_each_turn(self):
        for degrees in (0, 90, 180, 270):
            with self.subTest(degrees=degrees):
                part = part_turned(degrees)
                transform = PictureTransform.by_pins(PINS, part)
                mean = (sum(x for x, _ in PINS.values()) / 2, sum(y for _, y in PINS.values()) / 2)
                holes = (sum(hole.x for hole in part.holes.values()) / 2, sum(hole.y for hole in part.holes.values()) / 2)
                self.assertAlmostEqual(transform.point(*mean)[0], holes[0], places=6)
                self.assertAlmostEqual(transform.point(*mean)[1], holes[1], places=6)
                landed = on_the_sheet(transform.svg(part, CENTER), part, *mean)
                self.assertAlmostEqual(landed[0], holes[0], delta=0.01)
                self.assertAlmostEqual(landed[1], holes[1], delta=0.01)

    def test_each_pin_lands_where_point_says_and_on_its_hole_when_the_pins_are_the_holes(self):
        for degrees in (0, 90, 180, 270):
            with self.subTest(degrees=degrees):
                part = part_turned(degrees)
                transform = PictureTransform.by_pins(PINS, part)
                for name, (x, y) in PINS.items():
                    landed = on_the_sheet(transform.svg(part, CENTER), part, x, y)
                    point = transform.point(x, y)
                    self.assertAlmostEqual(landed[0], point[0], delta=0.01)
                    self.assertAlmostEqual(landed[1], point[1], delta=0.01)
                    self.assertAlmostEqual(point[0], part.holes[name].x, delta=0.1)
                    self.assertAlmostEqual(point[1], part.holes[name].y, delta=0.1)

    def test_two_pins_2_54_mm_apart_land_9_6_px_apart_and_are_never_stretched_on_one_axis(self):
        for degrees in (0, 90):
            with self.subTest(degrees=degrees):
                transform = PictureTransform.by_pins(PINS, part_turned(degrees))
                one, other = transform.point(*PINS["A"]), transform.point(*PINS["C"])
                self.assertAlmostEqual(math.hypot(other[0] - one[0], other[1] - one[1]), 9.6, delta=0.01)
                tall = transform.point(1.0, 3.54)
                self.assertAlmostEqual(math.hypot(tall[0] - one[0], tall[1] - one[1]), 9.6, delta=0.01)


class AFrameTurnedOnTheHolesTest(unittest.TestCase):
    """P1719: a picture drawn in spark's frame on a board that Wokwi's drawing turns by 180 degrees (`frame_turn`)."""

    TURNED = {"A": (3.54, 1.0), "C": (1.0, 1.0)}  # PINS turned 180 degrees about their mean

    def test_a_turned_pin_lands_on_its_hole(self):
        part = part_turned(0)
        transform = PictureTransform.by_pins(self.TURNED, part, 180)
        for name, (x, y) in self.TURNED.items():
            landed = transform.point(x, y)
            self.assertAlmostEqual(landed[0], part.holes[name].x, delta=0.1)
            self.assertAlmostEqual(landed[1], part.holes[name].y, delta=0.1)
        unturned = PictureTransform.by_pins(self.TURNED, part)
        self.assertGreater(abs(unturned.point(*self.TURNED["A"])[0] - part.holes["A"].x), 5)

    def test_the_svg_turns_the_group_and_puts_a_pin_where_point_says(self):
        part = part_turned(90)
        transform = PictureTransform.by_pins(self.TURNED, part, 180)
        text = transform.svg(part, CENTER)
        self.assertIn(" rotate(180) scale(3.78 3.78)", text)
        move, _, scale, back = (tuple(float(number) for number in group.split()) for group in re.findall(r"\(([^)]*)\)", text))
        x, y = self.TURNED["A"]
        turned = _rotate(scale[0] * (x + back[0]), scale[1] * (y + back[1]), 180)
        px, py = move[0] + turned[0], move[1] + turned[1]
        turned = _rotate(px - CENTER[0], py - CENTER[1], part.rotate)
        landed = part.left + CENTER[0] + turned[0], part.top + CENTER[1] + turned[1]
        self.assertAlmostEqual(landed[0], transform.point(x, y)[0], delta=0.01)
        self.assertAlmostEqual(landed[1], transform.point(x, y)[1], delta=0.01)


if __name__ == "__main__":
    unittest.main()
