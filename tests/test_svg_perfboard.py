"""
P1500 S1b PR 2: `SvgPerfboardDiagram`, the picture of a perfboard: its body, a circle for each of the 1004 holes
(936 pads and 68 rail holes), the row letters a to z and every fifth column number, at the breadboard's 9.6 px per 2.54 mm.
P1359 S2 PR 2 adds the parts on its pads (`ThePartsTest`).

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

from spark.breadboard import planned_layout  # noqa: E402
from spark.breadboard.part_pictures import PictogramPartPictures  # noqa: E402
from spark.perfboard.perfboard_planner import PerfboardPlanner  # noqa: E402
from spark.perfboard.perfboard_surface import PerfboardSurfaceMaker  # noqa: E402
from spark.perfboard.svg_perfboard import SvgPerfboardDiagram  # noqa: E402
from spark.perfboard.trail_router import JumperWire, Trail  # noqa: E402

RECORD = json.loads((ROOT / "tests" / "data" / "perfboard" / "dfrobot-fit0193.json").read_text())
NS = "{http://www.w3.org/2000/svg}"
PX_PER_MM = 9.6 / 2.54


def face(root, name):
    """The group of one face of the board (P1385): `front` or `back`, a direct child of the root."""
    found = [group for group in root.findall(NS + "g") if group.get("data-face") == name]
    assert len(found) == 1, "%d groups of the %s face" % (len(found), name)
    return found[0]


def body_of(root, name="front"):
    return next(rect for rect in face(root, name).iter(NS + "rect") if rect.get("data-board") == "body")


def holes_of(root, name="front"):
    """The group of hole circles of a face, a direct child of the face's group."""
    return next(group for group in face(root, name).findall(NS + "g") if group.get("fill") == "#14301f")


class TheDiagramTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.surface = PerfboardSurfaceMaker().make(RECORD)
        cls.diagram = SvgPerfboardDiagram()
        cls.text = cls.diagram.text(cls.surface)
        cls.root = ElementTree.fromstring(cls.text)

    def test_the_svg_parses_and_has_one_circle_for_each_of_the_1004_holes_on_each_face(self):
        self.assertEqual(self.root.tag, NS + "svg")
        self.assertEqual(len(face(self.root, "front").findall(".//" + NS + "circle")), 1004)
        self.assertEqual(len(face(self.root, "back").findall(".//" + NS + "circle")), 1004)

    def test_the_view_box_holds_the_body_of_100_by_75_mm_at_the_breadboard_pitch(self):
        left, top, width, height = self.diagram.view_box(self.surface)
        self.assertLessEqual((left, top), (0, 0))
        self.assertGreaterEqual(left + width, 2 * 100 * PX_PER_MM)
        self.assertGreaterEqual(top + height, 75 * PX_PER_MM)
        self.assertEqual(self.root.get("viewBox"), "%s %s %s %s" % (left, top, width, height))
        body = body_of(self.root)
        self.assertAlmostEqual(float(body.get("width")), 100 * PX_PER_MM, places=2)
        self.assertAlmostEqual(float(body.get("height")), 75 * PX_PER_MM, places=2)

    def test_the_circles_sit_on_the_surface_s_holes(self):
        centres = {(float(c.get("cx")), float(c.get("cy"))) for c in holes_of(self.root).iter(NS + "circle")}
        self.assertEqual(centres, {(round(h.x, 3), round(h.y, 3)) for h in self.surface.holes})

    def test_no_element_carries_a_data_step_for_the_viewer_takes_each_as_a_join(self):
        self.assertNotIn("data-step", self.text)

    def test_no_face_group_carries_a_data_step_or_a_data_part(self):
        for name in ("front", "back"):
            self.assertEqual(sorted(set(face(self.root, name).attrib) & {"data-step", "data-part"}), [])

    def test_the_row_letters_a_to_z_and_every_fifth_column_number_are_written(self):
        words = [text.text for text in face(self.root, "front").iter(NS + "text")]
        self.assertEqual([word for word in words if word.isalpha() and word.islower() and len(word) == 1], [chr(97 + i) for i in range(26)])
        self.assertEqual([word for word in words if word.isdigit()], ["1", "5", "10", "15", "20", "25", "30", "35"] * 2)

    def test_each_rail_is_signed_at_both_ends_by_its_first_and_last_hole(self):
        signs = sorted((text.text, float(text.get("x"))) for text in face(self.root, "front").iter(NS + "text") if text.text in ("+", "-"))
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
        self.assertEqual(sorted(text.text for text in face(root, "front").iter(NS + "text") if text.text in ("VCC", "GND")), ["GND", "GND", "VCC", "VCC"])

    def test_the_same_surface_gives_the_same_bytes(self):
        self.assertEqual(self.diagram.text(PerfboardSurfaceMaker().make(RECORD)), self.text)

    def test_the_picture_is_small(self):
        self.assertLess(len(self.text.encode()), 100_000)

    def test_a_record_with_no_body_size_still_gets_a_body_round_its_holes(self):
        bare = {key: value for key, value in RECORD.items() if key != "body_mm"}
        surface = PerfboardSurfaceMaker().make(bare)
        root = ElementTree.fromstring(self.diagram.text(surface))
        body = body_of(root)
        self.assertAlmostEqual(float(body.get("width")), max(hole.x for hole in surface.holes) + 5.55 * PX_PER_MM, places=2)
        self.assertAlmostEqual(float(body.get("height")), max(hole.y for hole in surface.holes) + 3.21 * PX_PER_MM, places=2)


class TheBackFaceTest(unittest.TestCase):
    """P1385 S4: the back face beside the front face, turned over like a page: the board mirrored left to right."""

    @classmethod
    def setUpClass(cls):
        cls.surface = PerfboardSurfaceMaker().make(RECORD)
        cls.diagram = SvgPerfboardDiagram()
        cls.root = ElementTree.fromstring(cls.diagram.text(cls.surface))
        cls.width = cls.surface.body.width
        cls.left = round(cls.width + 2 * cls.diagram.MARGIN_PX, 3)  # the back face's left edge: each face keeps its margin

    def test_each_back_hole_is_the_front_hole_mirrored_about_the_back_body(self):
        back = [(float(c.get("cx")), float(c.get("cy"))) for c in holes_of(self.root, "back").iter(NS + "circle")]
        self.assertEqual(back, [(round(self.left + self.width - hole.x, 3), round(hole.y, 3)) for hole in self.surface.holes])

    def test_the_back_body_starts_at_the_back_face_s_left_edge_and_is_as_wide_as_the_front_s(self):
        body = body_of(self.root, "back")
        self.assertAlmostEqual(float(body.get("x")), self.left, places=2)
        self.assertEqual(body.get("width"), body_of(self.root).get("width"))

    def test_column_1_is_at_the_right_of_the_back_face_and_the_row_letters_right_of_its_body(self):
        x_of = {hole.name: float(circle.get("cx")) for circle, hole in zip(holes_of(self.root, "back").iter(NS + "circle"), self.surface.holes)}
        self.assertGreater(x_of["a1"], x_of["a36"])
        letters = [float(text.get("x")) for text in face(self.root, "back").iter(NS + "text") if text.text == "a"]
        self.assertEqual(len(letters), 1)
        self.assertGreater(letters[0], self.left + self.width)

    def test_each_face_has_its_label_above_its_body(self):
        for name, words in (("front", "Front face"), ("back", "Back face, turned over")):
            label, = [text for text in face(self.root, name).iter(NS + "text") if text.text == words]
            self.assertLess(float(label.get("y")), -self.diagram.MARGIN_PX)

    def test_the_view_box_holds_both_faces_and_the_label_row(self):
        left, top, width, height = self.diagram.view_box(self.surface)
        margin = self.diagram.MARGIN_PX
        self.assertEqual((left, top), (-margin, -(margin + self.diagram.LABEL_ROW_PX)))
        self.assertGreaterEqual(left + width, self.left + self.width + margin - 0.001)
        self.assertGreaterEqual(top + height, self.surface.body.height + margin)

    def test_the_two_faces_hold_the_same_marks(self):
        def marks(name):
            return sorted(text.text for text in face(self.root, name).iter(NS + "text") if text.text not in ("Front face", "Back face, turned over"))
        self.assertEqual(marks("front"), marks("back"))


class ThePartsTest(unittest.TestCase):
    """P1359 S2 PR 2: the parts on the pads, each through `SvgPartPicture`, and a dot on each pin."""

    @classmethod
    def setUpClass(cls):
        read = planned_layout.read_build(ROOT / "tests" / "data" / "breadboard" / "button-light" / "requirements.json")
        geometry, catalog = planned_layout.load_part_inputs(read)
        cls.surface = PerfboardSurfaceMaker().make(RECORD)
        cls.layout = PerfboardPlanner().plan(cls.surface, geometry, catalog)
        cls.parts = [(part, geometry.part(part.type), PictogramPartPictures().picture(part)) for part in cls.layout.parts]
        cls.text = SvgPerfboardDiagram().text(cls.surface, cls.parts)
        cls.root = ElementTree.fromstring(cls.text)

    def test_one_group_for_each_part_with_its_id(self):
        groups = [group.get("data-part") for group in self.root.iter(NS + "g") if group.get("class") == "part"]
        self.assertEqual(groups, ["board", "TactileButton", "LedRed5mm", "R1"])

    def test_one_dot_for_each_pin_at_its_pad_with_its_part_and_pin(self):
        dots = [dot for dot in face(self.root, "front").iter(NS + "circle") if dot.get("data-pin")]
        placed = {(part.id, pin): hole for part, _, _ in self.parts for pin, hole in part.holes.items()}
        self.assertEqual(len(dots), len(placed))
        self.assertEqual({(dot.get("data-part"), dot.get("data-pin")): (float(dot.get("cx")), float(dot.get("cy"))) for dot in dots},
                         {key: (round(hole.x, 3), round(hole.y, 3)) for key, hole in placed.items()})

    def test_the_back_face_has_one_solder_joint_on_each_pin_at_the_mirrored_pad_and_no_part_picture(self):
        back = face(self.root, "back")
        joints = [dot for dot in back.iter(NS + "circle") if dot.get("data-pin")]
        placed = {(part.id, pin): hole for part, _, _ in self.parts for pin, hole in part.holes.items()}
        diagram = SvgPerfboardDiagram()
        back_face = diagram.faces(self.surface)[1]
        self.assertEqual({(dot.get("data-part"), dot.get("data-pin")): (float(dot.get("cx")), float(dot.get("cy"))) for dot in joints},
                         {key: (back_face.x(hole.x), round(hole.y, 3)) for key, hole in placed.items()})
        self.assertEqual(len(joints), len(placed))
        self.assertEqual({dot.get("fill") for dot in joints}, {"#c9c9c9"})
        self.assertEqual([one for one in back.iter(NS + "g") if one.get("class") == "part"], [])

    def test_the_dots_come_after_the_parts_so_no_picture_covers_a_pin(self):
        document = list(face(self.root, "front").iter())
        last_part = max(index for index, element in enumerate(document) if element.get("class") == "part")
        first_dot = min(index for index, element in enumerate(document) if element.get("data-pin"))
        self.assertLess(last_part, first_dot)

    def test_it_still_holds_no_data_step_and_every_hole(self):
        self.assertNotIn("data-step", self.text)
        self.assertEqual(len(holes_of(self.root).findall(NS + "circle")), 1004)

    def test_with_no_part_the_bytes_are_the_bare_board_s(self):
        diagram = SvgPerfboardDiagram()
        self.assertEqual(diagram.text(self.surface, []), diagram.text(self.surface))

    def test_the_same_parts_give_the_same_bytes_and_the_picture_stays_small(self):
        self.assertEqual(SvgPerfboardDiagram().text(self.surface, self.parts), self.text)
        self.assertLess(len(self.text.encode()), 120_000)


class TheTrailsTest(unittest.TestCase):
    """P1501 S3a: a trail is drawn faintly under the parts, a `g.trail[data-step]` of one polyline over its pads."""

    @classmethod
    def setUpClass(cls):
        cls.surface = PerfboardSurfaceMaker().make(RECORD)
        pads = {hole.name: hole for hole in cls.surface.holes}
        cls.trail = Trail("bare-wire", tuple(pads[name] for name in ("a1", "a2", "b2")), ("A", "B"), 6)
        cls.root = ElementTree.fromstring(SvgPerfboardDiagram().text(cls.surface, (), (cls.trail,)))

    def test_a_trail_is_one_faint_polyline_over_its_pads_with_its_step(self):
        group, = [one for one in self.root.iter(NS + "g") if one.get("class") == "trail"]
        self.assertEqual((group.get("data-step"), float(group.get("opacity"))), ("6", 0.85))
        line, = group.findall(NS + "polyline")
        self.assertEqual((line.get("stroke-width"), line.get("stroke-dasharray")), ("2.4", "4.8 3.84"))
        self.assertEqual(line.get("points").split(" "), ["%s,%s" % (round(hole.x, 3), round(hole.y, 3)) for hole in self.trail.holes])

    def test_no_trail_gives_no_step_at_all(self):
        self.assertNotIn("data-step", SvgPerfboardDiagram().text(self.surface))


class TheJumpersTest(unittest.TestCase):
    """P1502 S3b, the PO's choice B: a jumper is drawn faint and dashed like a trail, in its own colour, as `g.jumper[data-step]`."""

    @classmethod
    def setUpClass(cls):
        cls.surface = PerfboardSurfaceMaker().make(RECORD)
        pads = {hole.name: hole for hole in cls.surface.holes}
        cls.trail = Trail("bridge", (pads["a1"], pads["a2"]), ("A", "B"), 6)
        cls.jumper = JumperWire("jumper", (pads["c3"], pads["f9"]), ("C", "D"), 7)
        cls.root = ElementTree.fromstring(SvgPerfboardDiagram().text(cls.surface, (), (cls.jumper, cls.trail)))

    def test_a_jumper_is_one_faint_dashed_line_from_joint_to_joint_with_its_step_and_its_colour(self):
        group, = [one for one in self.root.iter(NS + "g") if one.get("class") == "jumper"]
        self.assertEqual((group.get("data-step"), float(group.get("opacity"))), ("7", 0.85))
        line, = group.findall(NS + "polyline")
        self.assertEqual((line.get("stroke"), line.get("stroke-dasharray"), line.get("stroke-width")), ("#1668c7", "4.8 3.84", "2.4"))
        self.assertEqual(line.get("points").split(" "), ["%s,%s" % (round(hole.x, 3), round(hole.y, 3)) for hole in self.jumper.holes])

    def test_a_jumper_is_not_drawn_as_a_trail_and_a_trail_keeps_its_own_class_and_colour(self):
        self.assertEqual([one.get("data-step") for one in self.root.iter(NS + "g") if one.get("class") == "trail"], ["6"])
        trail, = [one for one in self.root.iter(NS + "g") if one.get("class") == "trail"]
        self.assertEqual(trail.find(NS + "polyline").get("stroke"), "#c9c9c9")

    def test_a_jumper_comes_after_the_trails(self):
        classes = [one.get("class") for one in self.root.iter(NS + "g") if one.get("class") in ("trail", "jumper")]
        self.assertEqual(classes, ["trail", "jumper"])


if __name__ == "__main__":
    unittest.main()
