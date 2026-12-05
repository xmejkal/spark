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
from spark.breadboard.part_pictures import DATA_PART, DRAWN_ID, SVG_NAMESPACE, NoPicture, Picture, drawn_id  # noqa: E402
from spark.breadboard.svg_part import DASHES, GradientDefinitions, SvgPartPicture, svg_element, svg_tag  # noqa: E402
from spark.layout.surface import Hole  # noqa: E402

PART_PX = {"size": [40, 20], "center": [20, 10]}


def drawn(part, picture):
    root = ElementTree.Element(svg_tag("svg"))
    SvgPartPicture().draw(root, part, PART_PX, picture, GradientDefinitions(root))
    return root


def drawn_together(*pairs):
    """One root with each (part, picture) drawn into it, and the root."""
    root = ElementTree.Element(svg_tag("svg"))
    gradients = GradientDefinitions(root)
    for part, picture in pairs:
        SvgPartPicture().draw(root, part, PART_PX, picture, gradients)
    return root


def lens(color):
    return Picture('<circle r="2" fill="url(#lens)"/><radialGradient id="lens"><stop offset="0" stop-color="%s"/>'
                   '</radialGradient>' % color, (0, 0, 80, 40), "")


def tags(element):
    return [child.tag.rsplit("}", 1)[-1] for child in element]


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
        self.assertEqual(element.get("x"), "1.235")


class TheNoTopViewMarkTest(unittest.TestCase):
    """P1450 L4: a part with no picture is a dashed box over its own box and the words "no top view", upright on a turned part."""

    def test_it_is_one_dashed_rect_of_the_box_and_the_words_with_no_defs_and_no_title(self):
        root = drawn(placed_part("wokwi-led", left=10, top=5), NoPicture("a note", ("a command",)))
        (group,) = list(root)
        rect, text = list(group)
        self.assertEqual(tags(group), ["rect", "text"])
        self.assertEqual((rect.get("width"), rect.get("height"), rect.get("fill"), rect.get("fill-opacity")), ("40", "20", "#ffffff", "0.85"))  # the page, lightly, so the words read over the holes
        self.assertEqual(rect.get("stroke-dasharray"), DASHES)
        self.assertEqual(text.text, "no top view")
        self.assertEqual(root.findall(".//" + svg_tag("defs")), [])

    def test_the_words_are_turned_back_on_a_turned_part(self):
        group = list(drawn(placed_part("wokwi-led", rotate=90), NoPicture("", ())))[0]
        self.assertEqual(group.get("transform"), "translate(0 0) rotate(90 20 10)")
        self.assertEqual(group.find(svg_tag("text")).get("transform"), "rotate(-90 20 10)")


class TheGradientsTest(unittest.TestCase):
    """P1450 L2: each gradient stands once in the root's one defs, under its drawn id."""

    def test_one_picture_drawn_twice_writes_its_gradient_once(self):
        picture = lens("#f00")
        root = drawn_together((placed_part("wokwi-led"), picture), (placed_part("wokwi-led"), picture))
        self.assertEqual(tags(root), ["defs", "g", "g"])
        (gradient,) = list(root[0])
        want = drawn_id(picture.markup, "lens")
        self.assertEqual((gradient.tag, gradient.get("id")), (svg_tag("radialGradient"), want))
        for group in list(root)[1:]:
            self.assertEqual(group[0][0].get("fill"), "url(#%s)" % want)
            self.assertEqual([element.tag for element in group.iter() if element.tag.endswith("Gradient")], [])
            self.assertNotIn("defs", tags(group[0]))

    def test_two_pictures_with_one_own_id_never_clash(self):
        red, blue = lens("#f00"), lens("#00f")
        root = drawn_together((placed_part("wokwi-led"), red), (placed_part("wokwi-led"), blue))
        gradients = {gradient.get("id"): gradient[0].get("stop-color") for gradient in root[0]}
        self.assertEqual(len(gradients), 2)
        for group, color in zip(list(root)[1:], ("#f00", "#00f")):
            self.assertEqual(gradients[group[0][0].get("fill")[5:-1]], color)

    def test_a_gradient_anywhere_is_moved_and_the_emptied_defs_dropped(self):
        picture = Picture('<defs><radialGradient id="lens"/></defs><g><linearGradient id="a"><stop offset="0"/></linearGradient>'
                          '<rect stroke="url(#a)"/></g>', (0, 0, 80, 40), "")
        root = drawn_together((placed_part("wokwi-led"), picture))
        self.assertEqual(sorted(gradient.tag[-14:] for gradient in root[0]), ["linearGradient", "radialGradient"])
        inner = root[1][0]
        self.assertEqual(tags(inner), ["g"])
        self.assertEqual(tags(inner[0]), ["rect"])
        self.assertEqual(inner[0][0].get("stroke"), "url(#%s)" % drawn_id(picture.markup, "a"))

    def test_paint_places_a_gradient_once_and_returns_the_url_of_its_drawn_id(self):
        markup = '<radialGradient id="own"><stop offset="0" stop-color="#fff"/></radialGradient>'
        root = ElementTree.Element(svg_tag("svg"))
        gradients = GradientDefinitions(root)
        first, second = gradients.paint(markup, "own"), gradients.paint(markup, "own")
        self.assertEqual(first, second)
        self.assertEqual(first, "url(#%s)" % drawn_id(markup, "own"))
        self.assertRegex(first[5:-1], DRAWN_ID.pattern)
        (gradient,) = list(root[0])
        self.assertEqual(gradient.get("id"), first[5:-1])
        self.assertEqual(tags(root), ["defs"])

    def test_a_picture_with_no_gradient_adds_no_defs(self):
        root = drawn_together((placed_part("wokwi-led"), Picture("<rect/>", (0, 0, 80, 40), "")))
        self.assertEqual(tags(root), ["g"])

    def test_the_defs_is_first_under_a_root_that_has_other_children(self):
        root = ElementTree.Element(svg_tag("svg"))
        svg_element(root, "rect", x=0, y=0)
        SvgPartPicture().draw(root, placed_part("wokwi-led"), PART_PX, lens("#f00"), GradientDefinitions(root))
        self.assertEqual(tags(root), ["defs", "rect", "g"])


if __name__ == "__main__":
    unittest.main()
