"""
P1359 S2 PR 1: `SvgPartPicture.draw`, one placed part as one `g.part[data-part]` with its turn and its fit, the same for
the breadboard's sheet and the perfboard (moved from `svg_diagram`; the goldens pin the bytes).
"""

import sys
import unittest
import xml.etree.ElementTree as ElementTree
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

from fakes import placed_part  # noqa: E402
from spark.breadboard.part_pictures import DATA_PART, SVG_NAMESPACE, Picture  # noqa: E402
from spark.breadboard.svg_part import SvgPartPicture, svg_element, svg_tag  # noqa: E402
from spark.layout.surface import Hole  # noqa: E402

PART_PX = {"size": [40, 20], "center": [20, 10]}


def drawn(part, picture):
    root = ElementTree.Element(svg_tag("svg"))
    SvgPartPicture().draw(root, part, PART_PX, picture)
    return root


class TheDrawnPartTest(unittest.TestCase):
    def test_a_box_picture_is_one_part_group_with_its_turn_and_a_scale_into_the_box(self):
        picture = Picture("<rect/>", (0, 0, 80, 40), "by someone")
        root = drawn(placed_part("wokwi-led", left=10, top=5, rotate=90), picture)
        (group,) = list(root)
        self.assertEqual((group.get("class"), group.get(DATA_PART)), ("part", "part1"))
        self.assertEqual(group.get("transform"), "translate(10 5) rotate(90 20 10)")
        inner, title = list(group)
        self.assertEqual(inner.get("transform"), "scale(0.5 0.5) translate(0 0)")
        self.assertEqual(inner[0].tag, "{%s}rect" % SVG_NAMESPACE)
        self.assertEqual(title.text, "by someone")

    def test_a_picture_with_pins_is_fitted_by_its_pins_on_the_part_s_holes(self):
        holes = {"1": Hole("1", 100, 50, None, 0), "2": Hole("2", 124, 50, None, 0)}
        picture = Picture("<rect/>", (0, 0, 10, 4), "", "", {"1": (1.0, 1.0), "2": (7.0, 1.0)})
        part = placed_part("wokwi-resistor", holes=holes, left=90, top=40)
        group = list(drawn(part, picture))[0]
        inner = list(group)[0]
        self.assertTrue(inner.get("transform").startswith("translate("), inner.get("transform"))
        self.assertNotIn("scale(", inner.get("transform").split(" ")[0])
        self.assertEqual(len(list(group)), 1, "a picture with no credit has no title")

    def test_svg_element_rounds_each_number_once_and_keeps_its_text(self):
        root = ElementTree.Element(svg_tag("svg"))
        element = svg_element(root, "text", "a1", x=1.23456, y=2, fill="#fff")
        self.assertEqual((element.text, element.get("fill")), ("a1", "#fff"))
        self.assertEqual(element.tag, svg_tag("text"))
        self.assertNotIn("1.23456", element.get("x"))


if __name__ == "__main__":
    unittest.main()
