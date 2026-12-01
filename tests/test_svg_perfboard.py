"""
P1500 S1b PR 2: `SvgPerfboardDiagram`, the picture of a bare perfboard: its body, a circle for each of the 1004 holes
(936 pads and 68 rail holes), the row letters a to z and every fifth column number, at the breadboard's 9.6 px per 2.54 mm.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_svg_perfboard
"""

import json
import sys
import unittest
import xml.etree.ElementTree as ElementTree
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.perfboard.perfboard_surface import PerfboardSurfaceMaker  # noqa: E402
from spark.perfboard.svg_perfboard import SvgPerfboardDiagram  # noqa: E402

RECORD = json.loads((ROOT / "tests" / "data" / "perfboard" / "dfrobot-fit0193.json").read_text())
NS = "{http://www.w3.org/2000/svg}"
PX_PER_MM = 9.6 / 2.54


def body_of(root):
    return next(rect for rect in root.iter(NS + "rect") if rect.get("data-board") == "body")


class TheDiagramTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.surface = PerfboardSurfaceMaker().make(RECORD)
        cls.diagram = SvgPerfboardDiagram()
        cls.text = cls.diagram.text(cls.surface)
        cls.root = ElementTree.fromstring(cls.text)

    def test_the_svg_parses_and_has_one_circle_for_each_of_the_1004_holes(self):
        self.assertEqual(self.root.tag, NS + "svg")
        self.assertEqual(len(self.root.findall(".//" + NS + "circle")), 1004)

    def test_the_view_box_holds_the_body_of_100_by_75_mm_at_the_breadboard_pitch(self):
        left, top, width, height = self.diagram.view_box(self.surface)
        self.assertLessEqual((left, top), (0, 0))
        self.assertGreaterEqual(left + width, 100 * PX_PER_MM)
        self.assertGreaterEqual(top + height, 75 * PX_PER_MM)
        self.assertEqual(self.root.get("viewBox"), "%s %s %s %s" % (left, top, width, height))
        body = body_of(self.root)
        self.assertAlmostEqual(float(body.get("width")), 100 * PX_PER_MM, places=2)
        self.assertAlmostEqual(float(body.get("height")), 75 * PX_PER_MM, places=2)

    def test_the_circles_sit_on_the_surface_s_holes(self):
        centres = {(float(c.get("cx")), float(c.get("cy"))) for c in self.root.iter(NS + "circle")}
        self.assertEqual(centres, {(round(h.x, 3), round(h.y, 3)) for h in self.surface.holes})

    def test_no_element_carries_a_data_step_for_the_viewer_takes_each_as_a_join(self):
        self.assertNotIn("data-step", self.text)

    def test_the_row_letters_a_to_z_and_every_fifth_column_number_are_written(self):
        words = [text.text for text in self.root.iter(NS + "text")]
        self.assertEqual([word for word in words if word.isalpha() and word.islower()], [chr(97 + i) for i in range(26)])
        self.assertEqual([word for word in words if word.isdigit()], ["1", "5", "10", "15", "20", "25", "30", "35"] * 2)

    def test_each_rail_is_signed_at_both_ends_by_its_first_and_last_hole(self):
        signs = sorted((text.text, float(text.get("x"))) for text in self.root.iter(NS + "text") if text.text in ("+", "-"))
        by_name = {hole.name: hole for hole in self.surface.holes}
        pitch = self.surface.pitch
        expected = sorted([("+", round(by_name["+1"].x - pitch, 3)), ("+", round(by_name["+34"].x + pitch, 3)),
                           ("-", round(by_name["-1"].x - pitch, 3)), ("-", round(by_name["-34"].x + pitch, 3))])
        self.assertEqual(signs, expected)

    def test_a_rail_with_another_name_is_signed_too(self):
        other = json.loads(json.dumps(RECORD))
        for rail, name in zip(other["facts"]["holes"]["value"]["rails"], ("VCC", "GND")):
            rail["name"] = name
        root = ElementTree.fromstring(self.diagram.text(PerfboardSurfaceMaker().make(other)))
        self.assertEqual(sorted(text.text for text in root.iter(NS + "text") if text.text in ("VCC", "GND")), ["GND", "GND", "VCC", "VCC"])

    def test_the_same_surface_gives_the_same_bytes(self):
        self.assertEqual(self.diagram.text(PerfboardSurfaceMaker().make(RECORD)), self.text)

    def test_the_picture_is_small(self):
        self.assertLess(len(self.text.encode()), 80_000)

    def test_a_record_with_no_body_size_still_gets_a_body_round_its_holes(self):
        bare = {key: value for key, value in RECORD.items() if key != "body_mm"}
        surface = PerfboardSurfaceMaker().make(bare)
        root = ElementTree.fromstring(self.diagram.text(surface))
        body = body_of(root)
        self.assertAlmostEqual(float(body.get("width")), max(hole.x for hole in surface.holes) + 5.55 * PX_PER_MM, places=2)
        self.assertAlmostEqual(float(body.get("height")), max(hole.y for hole in surface.holes) + 3.21 * PX_PER_MM, places=2)


if __name__ == "__main__":
    unittest.main()
