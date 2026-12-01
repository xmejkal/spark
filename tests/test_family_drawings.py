"""
Proof that spark draws a 330 ohm axial resistor from its family (P1467 F1 #2093): at true size in mm, the body 6.3 x 2.4,
four bands in the datasheet's colours that rise away from pin 1, the pins 15.24 mm apart on one line, as plain shapes that
pass `PictureCheck`, the same bytes each time, and a refusal of a value the 4-band code cannot hold.

    python3 -m unittest tests.test_family_drawings
"""

import sys
import unittest
import xml.etree.ElementTree as ElementTree
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from spark.breadboard import family_drawings  # noqa: E402
from spark.breadboard.picture_check import PictureCheck  # noqa: E402
from spark.sourcing import part_families  # noqa: E402

SVG = "{http://www.w3.org/2000/svg}"
FAMILY = part_families.read_families()["resistor-axial-quarter-watt"]


def drawn(ohms="330"):
    text, shape = family_drawings.AxialResistorDrawing().svg(FAMILY, {"ohms": ohms})
    return text, shape, ElementTree.fromstring(text)


def rects(root):
    return [element for element in root.iter(SVG + "rect")]


class TheAxialResistorDrawingTest(unittest.TestCase):
    def test_the_bands_are_orange_orange_brown_gold_in_order(self):
        bands = [element.get("fill") for element in rects(drawn()[2])[1:]]
        self.assertEqual(bands, ["#ff6600", "#ff6600", "#993300", "#ffcc99"])

    def test_the_bands_rise_away_from_pin_1(self):
        root = drawn()[2]
        centers = [float(element.get("x")) + float(element.get("width")) / 2 for element in rects(root)[1:]]
        self.assertEqual(centers, sorted(centers))
        pin_1 = drawn()[1].pins["1"][0]
        self.assertLess(pin_1, centers[0])

    def test_each_band_has_the_thin_dark_outline_of_the_convention(self):
        for element in rects(drawn()[2])[1:]:
            self.assertEqual((element.get("stroke"), element.get("stroke-width")), ("#3a3a3a", "0.05"))

    def test_the_body_is_6_3_by_2_4_mm(self):
        body = rects(drawn()[2])[0]
        self.assertEqual((float(body.get("width")), float(body.get("height"))), (6.3, 2.4))

    def test_the_pins_are_15_24_apart_on_one_line_and_the_frame_is_the_pins_plus_a_margin(self):
        _, shape, root = drawn()
        (x1, y1), (x2, y2) = shape.pins["1"], shape.pins["2"]
        self.assertAlmostEqual(x2 - x1, 15.24, places=6)
        self.assertEqual(y1, y2)
        self.assertEqual(sorted(shape.pins), ["1", "2"])
        self.assertEqual(shape.size, (16.04, 3.2))
        self.assertEqual(root.get("viewBox"), "0 0 16.04 3.2")

    def test_the_drawing_passes_the_picture_check_and_holds_no_text(self):
        text, shape, root = drawn()
        self.assertEqual(PictureCheck(shape).problems(text.encode("utf-8")), [])
        self.assertEqual([element for element in root.iter() if element.tag in (SVG + "text", SVG + "tspan")], [])

    def test_two_calls_give_the_same_bytes_and_another_value_gives_other_bands(self):
        self.assertEqual(drawn()[0], drawn()[0])
        self.assertEqual([element.get("fill") for element in rects(drawn("4700")[2])[1:]],
                         ["#ffff00", "#cc99ff", "#ff0000", "#ffcc99"])

    def test_a_value_the_code_cannot_hold_raises(self):
        with self.assertRaises(ValueError) as raised:
            family_drawings.AxialResistorDrawing().svg(FAMILY, {"ohms": "332"})
        self.assertIn("332", str(raised.exception))

    def test_no_ohms_raises(self):
        with self.assertRaises(ValueError):
            family_drawings.AxialResistorDrawing().svg(FAMILY, {})

    def test_the_drawings_are_found_by_the_name_the_family_gives(self):
        self.assertIs(family_drawings.DRAWINGS[FAMILY.drawing], family_drawings.AxialResistorDrawing)


if __name__ == "__main__":
    unittest.main()
