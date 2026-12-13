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

    def test_a_value_with_a_k_suffix_gets_the_bands_of_its_ohms_as_in_3d_P2052(self):
        self.assertEqual(drawn("4.7k")[0], drawn("4700")[0])

    def test_a_value_the_code_cannot_hold_raises(self):
        with self.assertRaises(ValueError) as raised:
            family_drawings.AxialResistorDrawing().svg(FAMILY, {"ohms": "332"})
        self.assertIn("332", str(raised.exception))

    def test_no_ohms_raises(self):
        with self.assertRaises(ValueError):
            family_drawings.AxialResistorDrawing().svg(FAMILY, {})


LED = part_families.read_families()["led-round-5mm"]


def led(lens_color="red"):
    text, shape = family_drawings.RoundLedDrawing().svg(LED, {"lens_color": lens_color})
    return text, shape, ElementTree.fromstring(text)


class TheRoundLedDrawingTest(unittest.TestCase):
    def test_the_frame_is_the_flange_plus_a_margin_each_side(self):
        _, shape, root = led()
        self.assertEqual(root.get("viewBox"), "0 0 6.7 6.7")
        self.assertEqual(shape.size, (6.7, 6.7))

    def test_the_lens_is_5_mm_across_and_filled_by_its_gradient(self):
        circle = next(led()[2].iter(SVG + "circle"))
        self.assertEqual((circle.get("r"), circle.get("fill")), ("2.5", "url(#lens)"))

    def test_the_defs_holds_one_gradient_of_three_stops(self):
        defs = list(led()[2].iter(SVG + "defs"))
        self.assertEqual(len(defs), 1)
        gradients = list(defs[0])
        self.assertEqual([(g.tag, g.get("id")) for g in gradients], [(SVG + "radialGradient", "lens")])
        self.assertEqual([stop.get("stop-color") for stop in gradients[0]], ["#ff7a70", "#d9262f", "#9c121b"])
        self.assertEqual([stop.get("offset") for stop in gradients[0]], ["0", "0.6", "1"])
        self.assertEqual([key for key in gradients[0].attrib], ["id", "cx", "cy", "r"])

    def test_the_flange_is_5_9_across_and_its_flat_is_on_the_cathodes_side(self):
        _, shape, root = led()
        flange = next(root.iter(SVG + "path"))
        tokens = flange.get("d").replace("M", "").replace("A", " ").replace("Z", "").split()
        flat_x, radius = float(tokens[0]), float(tokens[2])
        self.assertAlmostEqual(2 * radius, 5.9, places=6)
        self.assertLess(flat_x, 3.35)
        self.assertLess(abs(flat_x - shape.pins["K"][0]), abs(flat_x - shape.pins["A"][0]))

    def test_the_anode_is_right_of_the_cathode_on_one_line_2_54_apart(self):
        _, shape, _ = led()
        (ax, ay), (kx, ky) = shape.pins["A"], shape.pins["K"]
        self.assertGreater(ax, kx)
        self.assertEqual(ay, ky)
        self.assertAlmostEqual(ax - kx, 2.54, places=6)
        self.assertEqual(sorted(shape.pins), ["A", "K"])

    def test_the_drawing_passes_the_picture_check_and_holds_no_text(self):
        text, shape, root = led()
        self.assertEqual(PictureCheck(shape).problems(text.encode("utf-8")), [])
        self.assertEqual([element for element in root.iter() if element.tag in (SVG + "text", SVG + "tspan")], [])

    def test_two_calls_give_the_same_bytes(self):
        self.assertEqual(led()[0], led()[0])

    def test_a_lens_the_family_does_not_draw_raises_with_the_sentence(self):
        with self.assertRaises(ValueError) as raised:
            led("blue")
        self.assertEqual(str(raised.exception), "the family draws no blue lens, only red")

    def test_no_lens_color_raises(self):
        with self.assertRaises(ValueError):
            family_drawings.RoundLedDrawing().svg(LED, {})
        with self.assertRaises(ValueError):
            family_drawings.RoundLedDrawing().svg(LED, {"lens_color": ["red"]})


BUTTON = part_families.read_families()["tactile-button-6mm"]


def button(parameters=None):
    text, shape = family_drawings.TactileButtonDrawing().svg(BUTTON, parameters or {})
    return text, shape, ElementTree.fromstring(text)


class TheTactileButtonDrawingTest(unittest.TestCase):
    def test_the_frame_is_the_terminal_span_by_the_body_plus_a_margin_each_side(self):
        _, shape, root = button()
        self.assertEqual(root.get("viewBox"), "0 0 8.5 6.8")
        self.assertEqual(shape.size, (8.5, 6.8))

    def test_the_body_is_6_mm_square_and_centred(self):
        body = next(element for element in rects(button()[2]) if element.get("rx") and element.get("stroke"))
        self.assertEqual((body.get("width"), body.get("height")), ("6", "6"))
        self.assertAlmostEqual(float(body.get("x")) + 3, 4.25, places=6)
        self.assertAlmostEqual(float(body.get("y")) + 3, 3.4, places=6)

    def test_the_plunger_is_3_5_mm_across_and_ivory(self):
        plunger = [c for c in button()[2].iter(SVG + "circle") if c.get("fill") == "#e9e2cf"]
        self.assertEqual([c.get("r") for c in plunger], ["1.75"])

    def test_four_dimples_sit_in_the_corners(self):
        dimples = [c for c in button()[2].iter(SVG + "circle") if c.get("fill") == "#36383d"]
        self.assertEqual(sorted((float(c.get("cx")), float(c.get("cy"))) for c in dimples),
                         [(2.05, 1.2), (2.05, 5.6), (6.45, 1.2), (6.45, 5.6)])

    def test_the_pins_are_6_5_apart_across_and_4_5_along_with_4_top_left_and_1_bottom_right(self):
        pins = button()[1].pins
        self.assertEqual(sorted(pins), ["1", "2", "3", "4"])
        self.assertAlmostEqual(pins["3"][0] - pins["4"][0], 6.5, places=6)
        self.assertAlmostEqual(pins["1"][0] - pins["2"][0], 6.5, places=6)
        self.assertAlmostEqual(pins["2"][1] - pins["4"][1], 4.5, places=6)
        self.assertAlmostEqual(pins["1"][1] - pins["3"][1], 4.5, places=6)
        self.assertEqual(pins["4"][1], pins["3"][1])
        self.assertEqual(pins["2"][1], pins["1"][1])
        self.assertLess(pins["4"][0], pins["3"][0])
        self.assertLess(pins["4"][1], pins["2"][1])

    def test_each_terminal_holds_its_pin_and_is_0_7_mm_high(self):
        _, shape, root = button()
        terminals = [element for element in rects(root) if element.get("fill") == "#b9bdc2"]
        self.assertEqual(len(terminals), 4)
        for x, y in shape.pins.values():
            holds = [t for t in terminals if float(t.get("x")) <= x <= float(t.get("x")) + float(t.get("width"))
                     and float(t.get("y")) <= y <= float(t.get("y")) + float(t.get("height"))]
            self.assertEqual(len(holds), 1)
            self.assertEqual(holds[0].get("height"), "0.7")

    def test_the_outer_terminal_edges_are_the_7_7_mm_span_about_the_centre(self):
        terminals = [element for element in rects(button()[2]) if element.get("fill") == "#b9bdc2"]
        self.assertAlmostEqual(min(float(t.get("x")) for t in terminals), 4.25 - 3.85, places=6)
        self.assertAlmostEqual(max(float(t.get("x")) + float(t.get("width")) for t in terminals), 4.25 + 3.85, places=6)

    def test_the_highlight_is_a_0_45_mm_white_circle(self):
        highlight = [c for c in button()[2].iter(SVG + "circle") if c.get("fill") == "#ffffff"]
        self.assertEqual([c.get("r") for c in highlight], ["0.45"])

    def test_the_drawing_passes_the_picture_check_and_holds_no_text(self):
        text, shape, root = button()
        self.assertEqual(PictureCheck(shape).problems(text.encode("utf-8")), [])
        self.assertEqual([element for element in root.iter() if element.tag in (SVG + "text", SVG + "tspan")], [])

    def test_two_calls_give_the_same_bytes(self):
        self.assertEqual(button()[0], button()[0])

    def test_a_parameter_is_refused_with_the_sentence(self):
        with self.assertRaises(ValueError) as raised:
            button({"color": "red"})
        self.assertEqual(str(raised.exception), "the family draws its one model and takes no parameter, not color")


if __name__ == "__main__":
    unittest.main()
