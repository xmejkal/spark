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
from spark.breadboard.pixels import round_px  # noqa: E402
from spark.breadboard.part_pictures import DRAWN_ID, GRADIENT_URL, Picture, PartPictures  # noqa: E402
from spark.perfboard.part_labels import PartLabels  # noqa: E402
from spark.perfboard.perfboard_planner import PerfboardPlanner  # noqa: E402
from spark.perfboard.perfboard_surface import PerfboardSurfaceMaker  # noqa: E402
from spark.perfboard.svg_perfboard import COLORS, LOOKS, SvgPerfboardDiagram, look_name  # noqa: E402
from spark.perfboard.trail_router import JumperWire, Trail  # noqa: E402

RECORD = json.loads((ROOT / "parts" / "dfrobot-fit0193.json").read_text())
NS = "{http://www.w3.org/2000/svg}"
PX_PER_MM = 9.6 / 2.54


def face(root, name):
    """The group of one face of the board (P1385): `front` or `back`, a direct child of the root."""
    found = [group for group in root.findall(NS + "g") if group.get("data-face") == name]
    assert len(found) == 1, "%d groups of the %s face" % (len(found), name)
    return found[0]


def body_of(root, name="front"):
    return next(rect for rect in face(root, name).iter(NS + "rect") if rect.get("data-board") == "body")


SOLDER_STOPS = [("0", "#FBFCFD"), ("0.22", "#E2E6EA"), ("0.58", "#AEB5BC"), ("0.86", "#7E868E"), ("1", "#9AA1A8")]


def solder_gradient(root):
    """The solder's radial gradient (P1530): the one in the root's one `<defs>` whose id ends in `-solder`."""
    found = [gradient for defs in root.findall(NS + "defs") for gradient in defs if gradient.get("id").endswith("-solder")]
    assert len(found) == 1, "%d solder gradients" % len(found)
    return found[0]


def holes_of(root, name="front", look="black"):
    """The group of hole circles of a face, a direct child of the face's group, found by the hole colour of `look` (P1522)."""
    return next(group for group in face(root, name).findall(NS + "g") if group.get("fill") == LOOKS[look].hole)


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

    def test_a_bare_board_holds_no_defs_and_no_id(self):
        self.assertNotIn("<defs", self.text)
        self.assertNotIn(" id=", self.text)

    def test_the_picture_is_small(self):
        self.assertLess(len(self.text.encode()), 110_000)  # P1636: was 102_000; data-hole on 1,004 back pads adds 15,812 bytes (91,949 to 107,761)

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
        self.assertEqual((left, top), (-margin, -(margin + self.diagram.TITLE_ROW_PX)))
        self.assertGreaterEqual(left + width, self.left + self.width + margin - 0.001)
        self.assertGreaterEqual(top + height, self.surface.body.height + margin)

    def test_each_back_pad_circle_names_its_hole_and_no_front_circle_does(self):
        """P1636: the App reads each pad's place on the back face from `data-hole`."""
        named = [c.get("data-hole") for c in holes_of(self.root, "back").iter(NS + "circle")]
        self.assertEqual(named, [hole.name for hole in self.surface.holes])
        self.assertEqual([c.get("data-hole") for c in holes_of(self.root, "front").iter(NS + "circle")], [None] * len(self.surface.holes))

    def test_the_two_faces_hold_the_same_marks(self):
        def marks(name):
            return sorted(text.text for text in face(self.root, name).iter(NS + "text") if text.text not in ("Front face", "Back face, turned over"))
        self.assertEqual(marks("front"), marks("back"))


class TheFaceBoxTest(unittest.TestCase):
    """P1524: each face group carries its own box (`data-box`) and its name for a screen reader (`aria-label`), so a viewer shows one face with no geometry."""

    @classmethod
    def setUpClass(cls):
        cls.surface = PerfboardSurfaceMaker().make(RECORD)
        cls.diagram = SvgPerfboardDiagram()
        cls.root = ElementTree.fromstring(cls.diagram.text(cls.surface))

    def box(self, name):
        return [float(number) for number in face(self.root, name).get("data-box").split()]

    def test_each_face_group_carries_a_box_of_four_numbers(self):
        for name in ("front", "back"):
            self.assertEqual(len(self.box(name)), 4)

    def test_the_front_box_is_the_margin_the_title_row_and_the_body(self):
        margin, row = self.diagram.MARGIN_PX, self.diagram.TITLE_ROW_PX
        width, height = self.surface.body
        self.assertEqual(self.box("front"), [-margin, -(margin + row), round_px(width + 2 * margin), round_px(height + margin + margin + row + PartLabels.lane_height(self.surface.pitch))])  # P1537: the lane under the board for the labels with no free pad

    def test_the_back_box_starts_where_the_front_box_ends_with_the_same_size(self):
        (left, top, width, height), back = self.box("front"), self.box("back")
        self.assertAlmostEqual(back[0], left + width, delta=0.001)
        self.assertEqual((back[1], back[2], back[3]), (top, width, height))

    def test_the_two_boxes_side_by_side_are_the_root_s_view_box(self):
        (left, top, width, height), back = self.box("front"), self.box("back")
        whole = [float(number) for number in self.root.get("viewBox").split()]
        self.assertEqual(whole[:2], [left, top])
        self.assertAlmostEqual(whole[2], width + back[2], delta=0.001)
        self.assertEqual(whole[3], height)
        self.assertEqual(list(self.diagram.view_box(self.surface)), whole)

    def test_each_body_hole_and_label_lies_inside_its_own_box(self):
        for name in ("front", "back"):
            left, top, width, height = self.box(name)
            group = face(self.root, name)
            body = body_of(self.root, name)
            x, y = float(body.get("x")), float(body.get("y"))
            self.assertGreaterEqual(x, left)
            self.assertLessEqual(x + float(body.get("width")), left + width)
            self.assertGreaterEqual(y, top)
            self.assertLessEqual(y + float(body.get("height")), top + height)
            for circle in group.iter(NS + "circle"):
                self.assertTrue(left <= float(circle.get("cx")) <= left + width and top <= float(circle.get("cy")) <= top + height)
            for text in group.iter(NS + "text"):
                self.assertTrue(left <= float(text.get("x")) <= left + width and top <= float(text.get("y")) <= top + height, text.text)

    def test_each_face_group_is_a_group_named_by_its_visible_label(self):
        for name, words in (("front", "Front face"), ("back", "Back face, turned over")):
            group = face(self.root, name)
            self.assertEqual(group.get("aria-label"), words)
            self.assertEqual(group.get("role"), "group")
            self.assertIn(words, [text.text for text in group.iter(NS + "text")])

    def test_the_front_group_comes_before_the_back_group(self):
        self.assertEqual([group.get("data-face") for group in self.root.findall(NS + "g") if group.get("data-face")], ["front", "back"])


def lens(color):
    return Picture('<circle cx="5" cy="5" r="4" fill="url(#lens)"/><radialGradient id="lens"><stop offset="0" stop-color="%s"/>'
                   '</radialGradient>' % color, (0.0, 0.0, 10.0, 10.0), "")


class TheGradientsTest(unittest.TestCase):
    """P1450 L2: two pictures with one gradient id never clash on a perfboard: the gradients stand in the root's one defs."""

    @classmethod
    def setUpClass(cls):
        read = planned_layout.read_build(ROOT / "tests" / "data" / "breadboard" / "button-light" / "requirements.json")
        geometry, catalog = planned_layout.load_part_inputs(read)
        cls.surface = PerfboardSurfaceMaker().make(RECORD)
        layout = PerfboardPlanner().plan(cls.surface, geometry, catalog)
        cls.plain = [(part, geometry.part(part.type), PartPictures().picture(part)) for part in layout.parts]
        colors = {"LedRed5mm": "#ff0000", "TactileButton": "#0000ff"}
        cls.parts = [(part, px, lens(colors[part.id]) if part.id in colors else picture) for part, px, picture in cls.plain]
        cls.text = SvgPerfboardDiagram().text(cls.surface, cls.parts)
        cls.root = ElementTree.fromstring(cls.text)

    def test_the_root_holds_one_defs_first_with_one_gradient_for_each_picture(self):
        defs = self.root.findall(NS + "defs")
        self.assertEqual(len(defs), 1)
        self.assertIs(self.root[0], defs[0])
        lenses = [gradient for gradient in defs[0] if not gradient.get("id").endswith("-solder")]  # P1530: the solder's gradient is the third
        self.assertEqual(sorted(gradient[0].get("stop-color") for gradient in lenses), ["#0000ff", "#ff0000"])
        self.assertEqual(len({gradient.get("id") for gradient in defs[0]}), 3)

    def test_no_face_group_holds_a_defs_or_a_gradient_and_each_fill_names_its_own(self):
        front = face(self.root, "front")
        self.assertEqual([element for element in front.iter() if element.tag in (NS + "defs", NS + "radialGradient")], [])
        colors = {gradient.get("id"): gradient[0].get("stop-color") for gradient in self.root.find(NS + "defs") if not gradient.get("id").endswith("-solder")}
        painted = {group.get("data-part"): colors[next(group.iter(NS + "circle")).get("fill")[5:-1]]
                   for group in front.iter(NS + "g") if group.get("data-part") in ("LedRed5mm", "TactileButton")
                   and group.get("class") == "part"}
        self.assertEqual(painted, {"LedRed5mm": "#ff0000", "TactileButton": "#0000ff"})

    def test_with_no_top_view_marks_the_defs_hold_only_the_solder_gradient(self):
        defs, = ElementTree.fromstring(SvgPerfboardDiagram().text(self.surface, self.plain)).findall(NS + "defs")
        self.assertEqual([gradient.get("id")[-7:] for gradient in defs], ["-solder"])


class ThePartsTest(unittest.TestCase):
    """P1359 S2 PR 2: the parts on the pads, each through `SvgPartPicture`, and a dot on each pin."""

    @classmethod
    def setUpClass(cls):
        read = planned_layout.read_build(ROOT / "tests" / "data" / "breadboard" / "button-light" / "requirements.json")
        geometry, catalog = planned_layout.load_part_inputs(read)
        cls.surface = PerfboardSurfaceMaker().make(RECORD)
        cls.layout = PerfboardPlanner().plan(cls.surface, geometry, catalog)
        cls.parts = [(part, geometry.part(part.type), PartPictures().picture(part)) for part in cls.layout.parts]
        cls.text = SvgPerfboardDiagram().text(cls.surface, cls.parts)
        cls.root = ElementTree.fromstring(cls.text)

    def test_one_group_for_each_part_with_its_id(self):
        groups = [group.get("data-part") for group in self.root.iter(NS + "g") if group.get("class") == "part"]
        self.assertEqual(groups, ["board", "TactileButton", "LedRed5mm", "R1"])

    def test_one_dot_for_each_pin_at_its_pad_with_its_part_and_pin(self):
        dots = [dot for dot in face(self.root, "front").iter(NS + "circle") if dot.get("data-pin")]
        placed = {(part.id, part.name_of(pin)): hole for part, _, _ in self.parts for pin, hole in part.holes.items()}
        self.assertEqual(len(dots), len(placed))
        self.assertEqual({(dot.get("data-part"), dot.get("data-pin")): (float(dot.get("cx")), float(dot.get("cy"))) for dot in dots},
                         {key: (round(hole.x, 3), round(hole.y, 3)) for key, hole in placed.items()})

    def test_the_back_face_has_one_solder_joint_on_each_pin_at_the_mirrored_pad_and_no_part_picture(self):
        back = face(self.root, "back")
        joints = [dot for dot in back.iter(NS + "circle") if dot.get("data-pin")]
        placed = {(part.id, part.name_of(pin)): hole for part, _, _ in self.parts for pin, hole in part.holes.items()}
        diagram = SvgPerfboardDiagram()
        back_face = diagram.faces(self.surface)[1]
        self.assertEqual({(dot.get("data-part"), dot.get("data-pin")): (float(dot.get("cx")), float(dot.get("cy"))) for dot in joints},
                         {key: (back_face.x(hole.x), round(hole.y, 3)) for key, hole in placed.items()})
        self.assertEqual(len(joints), len(placed))
        self.assertEqual({dot.get("fill") for dot in joints}, {"url(#%s)" % solder_gradient(self.root).get("id")})
        self.assertEqual([one for one in back.iter(NS + "g") if one.get("class") == "part"], [])

    def test_the_solder_gradient_is_the_canvas_s_five_stops_in_the_roots_one_defs_under_a_drawn_id(self):
        gradient = solder_gradient(self.root)
        self.assertEqual(len(self.root.findall(NS + "defs")), 1)
        self.assertRegex(gradient.get("id"), DRAWN_ID.pattern)
        self.assertEqual(gradient.tag, NS + "radialGradient")
        self.assertEqual((gradient.get("cx"), gradient.get("cy"), gradient.get("r")), ("0.42", "0.38", "0.62"))
        self.assertEqual([(stop.get("offset"), stop.get("stop-color")) for stop in gradient], SOLDER_STOPS)

    def test_every_id_is_a_drawn_id_and_every_url_names_a_gradient_in_the_defs(self):
        ids = [element.get("id") for element in self.root.iter() if element.get("id") is not None]
        self.assertTrue(ids and all(DRAWN_ID.fullmatch(one) for one in ids), ids)
        defs, = self.root.findall(NS + "defs")
        self.assertEqual(set(ids), {gradient.get("id") for gradient in defs})
        named = {GRADIENT_URL.fullmatch(element.get(name)).group(1) for element in self.root.iter() for name in ("fill", "stroke")
                 if element.get(name, "").startswith("url(")}
        self.assertTrue(named and named <= set(ids), named)

    def test_a_back_joint_is_0_31_pitch_wide_with_a_dark_rim_of_0_04_pitch(self):
        pitch = self.surface.pitch
        for dot in (dot for dot in face(self.root, "back").iter(NS + "circle") if dot.get("data-pin")):
            self.assertEqual((float(dot.get("r")), dot.get("stroke"), dot.get("stroke-opacity"), float(dot.get("stroke-width"))),
                             (round(0.31 * pitch, 3), "#2a3036", "0.7", round(0.04 * pitch, 3)))

    def test_the_front_dots_keep_their_look(self):
        for dot in (dot for dot in face(self.root, "front").iter(NS + "circle") if dot.get("data-pin")):
            self.assertEqual((dot.get("r"), dot.get("fill"), dot.get("stroke"), dot.get("stroke-width")), ("2.5", "#f2c94c", "#20262b", "0.6"))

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
        self.assertLess(len(self.text.encode()), 125_000)


def groups_of(root, name, kind):
    """The `g.trail` or `g.jumper` groups of one face, in the order they are drawn."""
    return [one for one in face(root, name).findall(NS + "g") if one.get("class") == kind]


def arc_of(group):
    """The three points of a back jumper's `path`, `M a Q c b`, as floats."""
    path, = group.findall(NS + "path")
    numbers = [float(one) for one in path.get("d").replace("M", " ").replace("Q", " ").replace(",", " ").split()]
    return (numbers[0], numbers[1]), (numbers[2], numbers[3]), (numbers[4], numbers[5])


class TheTrailsTest(unittest.TestCase):
    """P1501 S3a: a trail is drawn faintly under the parts, a `g.trail[data-step]` of one polyline over its pads. P1385: and
    on the back face as a silver solder trail with beads, over the mirrored pads."""

    @classmethod
    def setUpClass(cls):
        cls.surface = PerfboardSurfaceMaker().make(RECORD)
        pads = {hole.name: hole for hole in cls.surface.holes}
        cls.trail = Trail("bare-wire", tuple(pads[name] for name in ("a1", "a2", "b2")), ("A", "B"), 6)
        cls.diagram = SvgPerfboardDiagram()
        cls.root = ElementTree.fromstring(cls.diagram.text(cls.surface, (), (cls.trail,)))
        cls.back = cls.diagram.faces(cls.surface)[1]
        cls.bridge = Trail("bridge", tuple(pads[name] for name in ("a1", "a2", "a3", "a4")), ("A", "B"), 8)  # four pads: the most a solder-only trail has
        cls.bridge_root = ElementTree.fromstring(cls.diagram.text(cls.surface, (), (cls.bridge,)))

    def test_a_trail_is_one_faint_polyline_over_its_pads_with_its_step_on_the_front_face(self):
        group, = groups_of(self.root, "front", "trail")
        self.assertEqual((group.get("data-step"), float(group.get("opacity"))), ("6", 0.85))
        line, = group.findall(NS + "polyline")
        self.assertEqual((line.get("stroke"), line.get("stroke-width"), line.get("stroke-dasharray")), ("#c9c9c9", "2.4", "4.8 3.84"))
        self.assertEqual(line.get("points").split(" "), ["%s,%s" % (round(hole.x, 3), round(hole.y, 3)) for hole in self.trail.holes])

    def test_each_trail_group_holds_its_ends_on_both_faces_for_a_player_to_find_it_by_when_the_steps_move(self):
        """P1552: `data-ends` is the trail's ends as the edit's subject says them."""
        for face in ("front", "back"):
            self.assertEqual([one.get("data-ends") for one in groups_of(self.root, face, "trail")], ["A to B"])

    def test_each_trail_has_one_group_on_each_face_with_the_same_step(self):
        self.assertEqual([one.get("data-step") for one in groups_of(self.root, "front", "trail")], ["6"])
        self.assertEqual([one.get("data-step") for one in groups_of(self.root, "back", "trail")], ["6"])

    def test_the_back_trail_is_a_silver_trail_at_full_opacity_over_the_mirrored_pads(self):
        group, = groups_of(self.root, "back", "trail")
        self.assertEqual(float(group.get("opacity")), 1)
        self.assertEqual([one.tag for one in group], [NS + "polyline"] * 3 + [NS + "g"])
        edge, body, wire, beads = group
        pitch = self.surface.pitch
        for line, color, width in ((edge, "#8e969e", 0.625), (body, "#c7cdd3", 0.525)):
            self.assertEqual((line.get("stroke"), float(line.get("stroke-width")), line.get("stroke-linecap"), line.get("stroke-linejoin"), line.get("fill"), line.get("stroke-dasharray")),
                             (color, round(width * pitch, 3), "round", "round", "none", None))
            self.assertEqual(line.get("points").split(" "), ["%s,%s" % (self.back.x(hole.x), round(hole.y, 3)) for hole in self.trail.holes])

    def test_a_trail_over_a_tinned_wire_shows_the_wire_as_a_light_line_down_its_middle(self):
        wire = groups_of(self.root, "back", "trail")[0][2]
        self.assertEqual((wire.get("stroke"), float(wire.get("stroke-width")), float(wire.get("opacity")), wire.get("stroke-linecap")),
                         ("#f4f6f8", round(0.12 * self.surface.pitch, 3), 0.9, "round"))
        self.assertEqual(wire.get("points").split(" "), ["%s,%s" % (self.back.x(hole.x), round(hole.y, 3)) for hole in self.trail.holes])

    def test_a_solder_only_trail_has_a_thin_highlight_moved_up_and_left_on_the_screen_on_each_face_alike(self):
        highlight = groups_of(self.bridge_root, "back", "trail")[0][2]
        pitch = self.surface.pitch
        self.assertEqual((highlight.get("stroke"), float(highlight.get("stroke-width")), float(highlight.get("opacity")), highlight.get("stroke-linecap")),
                         ("#f4f6f8", round(0.15 * pitch, 3), 0.55, "round"))
        want = ["%s,%s" % (round_px(self.back.x(hole.x) - 0.06 * pitch), round_px(hole.y - 0.09 * pitch)) for hole in self.bridge.holes]
        self.assertEqual(highlight.get("points").split(" "), want)  # up and left on the screen, not mirrored with the board

    def test_a_bead_of_solder_sits_on_each_pad_of_the_trail_ends_included_with_the_gradient_on_their_group(self):
        for root, trail in ((self.root, self.trail), (self.bridge_root, self.bridge)):
            beads = groups_of(root, "back", "trail")[0][3]
            self.assertEqual(beads.get("fill"), "url(#%s)" % solder_gradient(root).get("id"))
            circles = beads.findall(NS + "circle")
            self.assertEqual([(float(one.get("cx")), float(one.get("cy")), float(one.get("r"))) for one in circles],
                             [(self.back.x(hole.x), round(hole.y, 3), round(0.33 * self.surface.pitch, 3)) for hole in trail.holes])
            self.assertTrue(all(one.get("fill") is None for one in circles))

    def test_the_solder_stands_in_the_roots_one_defs_and_not_on_the_front_face(self):
        self.assertEqual(len(self.root.findall(NS + "defs")), 1)
        solder_gradient(self.root)
        self.assertEqual([element for element in face(self.root, "front").iter() if element.tag in (NS + "defs", NS + "radialGradient")], [])
        self.assertEqual([one.tag for one in groups_of(self.root, "front", "trail")[0]], [NS + "polyline"])

    def test_no_trail_gives_no_step_at_all(self):
        self.assertNotIn("data-step", SvgPerfboardDiagram().text(self.surface))


class TheJumpersTest(unittest.TestCase):
    """P1502 S3b, the PO's choice B: a jumper is drawn faint and dashed like a trail on the front face, in its own colour, as
    `g.jumper[data-step]`. P1385: on the back face it is whole, an arc with a silver tip on each joint, after the joints."""

    @classmethod
    def setUpClass(cls):
        cls.surface = PerfboardSurfaceMaker().make(RECORD)
        cls.pads = {hole.name: hole for hole in cls.surface.holes}
        cls.trail = Trail("bridge", (cls.pads["a1"], cls.pads["a2"]), ("A", "B"), 6)
        cls.jumper = JumperWire("jumper", (cls.pads["c3"], cls.pads["f9"]), ("C", "D"), 7)
        cls.diagram = SvgPerfboardDiagram()
        cls.root = ElementTree.fromstring(cls.diagram.text(cls.surface, (), (cls.jumper, cls.trail)))
        cls.back = cls.diagram.faces(cls.surface)[1]

    def draw(self, first, second):
        """The back face's jumper group between two pads."""
        root = ElementTree.fromstring(self.diagram.text(self.surface, (), (JumperWire("jumper", (self.pads[first], self.pads[second]), ("C", "D"), 7),)))
        group, = groups_of(root, "back", "jumper")
        return group

    def test_a_jumper_is_one_faint_dashed_line_from_joint_to_joint_with_its_step_and_its_colour_on_the_front_face(self):
        group, = groups_of(self.root, "front", "jumper")
        self.assertEqual((group.get("data-step"), float(group.get("opacity"))), ("7", 0.85))
        line, = group.findall(NS + "polyline")
        self.assertEqual((line.get("stroke"), line.get("stroke-dasharray"), line.get("stroke-width")), ("#1668c7", "4.8 3.84", "2.4"))
        self.assertEqual(line.get("points").split(" "), ["%s,%s" % (round(hole.x, 3), round(hole.y, 3)) for hole in self.jumper.holes])

    def test_a_jumper_is_not_drawn_as_a_trail_and_a_trail_keeps_its_own_class_and_colour(self):
        self.assertEqual([one.get("data-step") for one in groups_of(self.root, "front", "trail")], ["6"])
        trail, = groups_of(self.root, "front", "trail")
        self.assertEqual(trail.find(NS + "polyline").get("stroke"), "#c9c9c9")

    def test_a_jumper_comes_after_the_trails_on_each_face(self):
        for name in ("front", "back"):
            classes = [one.get("class") for one in face(self.root, name).findall(NS + "g") if one.get("class") in ("trail", "jumper")]
            self.assertEqual(classes, ["trail", "jumper"], name)

    def test_the_jumper_has_one_group_on_each_face_with_the_same_step(self):
        self.assertEqual([one.get("data-step") for one in groups_of(self.root, "front", "jumper")], ["7"])
        self.assertEqual([one.get("data-step") for one in groups_of(self.root, "back", "jumper")], ["7"])

    def test_the_back_jumper_is_one_blue_arc_0_3_pitch_wide_with_round_caps(self):
        group, = groups_of(self.root, "back", "jumper")
        path, = group.findall(NS + "path")
        self.assertEqual((path.get("stroke"), path.get("stroke-width"), path.get("stroke-linecap"), path.get("fill")), ("#1668c7", "2.88", "round", "none"))
        self.assertIsNone(path.get("stroke-dasharray"))
        self.assertEqual(group.findall(NS + "polyline"), [])

    def test_the_arc_bulges_off_the_straight_line_by_a_fifth_of_its_length_to_its_left_on_the_screen(self):
        start, control, end = arc_of(self.draw("c3", "f9"))
        self.assertEqual((start, end), ((self.back.x(self.pads["c3"].x), round(self.pads["c3"].y, 3)), (self.back.x(self.pads["f9"].x), round(self.pads["f9"].y, 3))))
        length = ((end[0] - start[0]) ** 2 + (end[1] - start[1]) ** 2) ** 0.5
        peak = ((start[0] + 2 * control[0] + end[0]) / 4, (start[1] + 2 * control[1] + end[1]) / 4)  # the curve at its middle
        middle = ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2)
        offset = ((peak[0] - middle[0]) ** 2 + (peak[1] - middle[1]) ** 2) ** 0.5
        self.assertAlmostEqual(offset, 0.2 * length, places=1)
        cross = (end[0] - start[0]) * (peak[1] - middle[1]) - (end[1] - start[1]) * (peak[0] - middle[0])
        self.assertLess(cross, 0)  # a negative cross product is the left of the line, as the screen shows it (y down)

    def test_the_arc_bulges_to_the_left_of_its_first_end_so_the_order_of_the_ends_sets_the_side(self):
        one, other = arc_of(self.draw("c3", "f9")), arc_of(self.draw("f9", "c3"))
        self.assertEqual(one[0], other[2])
        self.assertNotEqual(one[1], other[1])  # the left of the first end: the other order bulges to the other side

    def test_an_arc_by_the_edge_of_the_board_stays_on_its_body_with_its_stroke(self):
        half = 0.3 * self.surface.pitch / 2  # half the wire's width
        for first, second in (("a1", "z36"), ("a36", "z1"), ("a36", "a1"), ("a1", "a36"), ("z1", "z36"), ("a1", "z1"), ("a18", "z18")):
            start, control, end = arc_of(self.draw(first, second))
            low = [self.back.left + half, half]
            high = [self.back.left + self.back.width - half, self.surface.body.height - half]
            for axis in (0, 1):
                for step in range(101):
                    t = step / 100
                    value = (1 - t) ** 2 * start[axis] + 2 * t * (1 - t) * control[axis] + t * t * end[axis]
                    self.assertTrue(low[axis] - 0.01 <= value <= high[axis] + 0.01, (first, second, t, value))

    def test_a_silver_tip_starts_on_each_joint_of_the_jumper_as_wide_as_the_wire_and_as_long_as_0_4_pitch_along_the_arc(self):
        group, = groups_of(self.root, "back", "jumper")
        tips = group.findall(NS + "line")
        self.assertEqual([(float(one.get("x1")), float(one.get("y1")), one.get("stroke"), one.get("stroke-width")) for one in tips],
                         [(self.back.x(hole.x), round(hole.y, 3), "#e6e9ec", "2.88") for hole in self.jumper.holes])
        for tip in tips:
            length = ((float(tip.get("x2")) - float(tip.get("x1"))) ** 2 + (float(tip.get("y2")) - float(tip.get("y1"))) ** 2) ** 0.5
            self.assertAlmostEqual(length, 0.4 * self.surface.pitch, places=1)

    def test_the_back_jumper_comes_after_the_joints_so_no_joint_hides_its_tip(self):
        read = planned_layout.read_build(ROOT / "tests" / "data" / "breadboard" / "button-light" / "requirements.json")
        geometry, catalog = planned_layout.load_part_inputs(read)
        layout = PerfboardPlanner().plan(self.surface, geometry, catalog)
        parts = [(part, geometry.part(part.type), PartPictures().picture(part)) for part in layout.parts]
        root = ElementTree.fromstring(self.diagram.text(self.surface, parts, (self.jumper, self.trail)))
        document = list(face(root, "back").iter())
        joints = [index for index, element in enumerate(document) if element.get("data-pin")]
        jumper = next(index for index, element in enumerate(document) if element.get("class") == "jumper")
        trail = next(index for index, element in enumerate(document) if element.get("class") == "trail")
        self.assertTrue(joints and max(joints) < jumper)
        self.assertLess(trail, min(joints))

    def test_a_jumper_ending_on_a_pin_that_ends_a_trail_is_drawn_after_the_bead_and_the_joint_with_its_tip_on_top(self):
        read = planned_layout.read_build(ROOT / "tests" / "data" / "breadboard" / "button-light" / "requirements.json")
        geometry, catalog = planned_layout.load_part_inputs(read)
        layout = PerfboardPlanner().plan(self.surface, geometry, catalog)
        parts = [(part, geometry.part(part.type), PartPictures().picture(part)) for part in layout.parts]
        pin = next(hole for part, _, _ in parts for hole in part.holes.values())  # a pad of a pin, the end of the trail and of the jumper
        other = next(hole for hole in self.surface.holes if hole.column and hole.y == pin.y and hole.column == pin.column + 1)
        trail = Trail("bridge", (pin, other), ("A", "B"), 6)
        jumper = JumperWire("jumper", (pin, self.pads["f9"]), ("C", "D"), 7)
        root = ElementTree.fromstring(self.diagram.text(self.surface, parts, (jumper, trail)))
        document = list(face(root, "back").iter())
        at = (str(self.back.x(pin.x)), str(round(pin.y, 3)))
        bead_r = str(round(0.33 * self.surface.pitch, 3))
        bead = max(index for index, one in enumerate(document) if one.get("r") == bead_r and (one.get("cx"), one.get("cy")) == at)
        joint = min(index for index, one in enumerate(document) if one.get("data-pin") and (one.get("cx"), one.get("cy")) == at)
        tip = min(index for index, one in enumerate(document) if one.tag == NS + "line")
        self.assertLess(bead, joint)
        self.assertLess(joint, tip)




def without_colour():
    record = json.loads(json.dumps(RECORD))
    del record["facts"]["board_colour"]
    return record


class TheLookTest(unittest.TestCase):
    """P1522: the board is drawn in the look its record's `facts.board_colour` names; a record without it, or with a colour spark has no look for, is drawn green."""

    def drawn(self, record):
        return ElementTree.fromstring(SvgPerfboardDiagram().text(PerfboardSurfaceMaker().make(record)))

    def test_the_fit0193_is_black_on_both_faces_the_body_the_rim_and_the_holes(self):
        root = self.drawn(RECORD)
        for name in ("front", "back"):
            body = body_of(root, name)
            self.assertEqual((body.get("fill"), body.get("stroke")), ("#17181a", "#5c5646"))
            self.assertEqual(holes_of(root, name).get("fill"), "#0b0c0e")
            self.assertEqual(holes_of(root, name).get("stroke"), COLORS["copper"])  # the pads keep their gold ring

    def test_a_record_without_the_fact_is_drawn_green_as_before(self):
        root = self.drawn(without_colour())
        for name in ("front", "back"):
            body = body_of(root, name)
            self.assertEqual((body.get("fill"), body.get("stroke")), ("#2b7a4b", "#1d5a37"))
            self.assertEqual(holes_of(root, name, "green").get("fill"), "#14301f")

    def test_the_look_is_the_first_word_without_its_punctuation_in_lower_case(self):
        for words, name in (("Black", "black"), ("black solder mask", "black"), ("black, matte", "black"), ("BLACK.", "black"), (" green mask", "green")):
            with self.subTest(words=words):
                record = json.loads(json.dumps(RECORD))
                record["facts"]["board_colour"]["value"] = words
                self.assertEqual(body_of(self.drawn(record)).get("fill"), LOOKS[name].board)

    def test_look_name_gives_the_look_and_whether_it_was_assumed(self):
        for colour, expected in ((7, ("green", True)), (None, ("green", True)), ({}, ("green", True)), ("", ("green", True)), ("   ", ("green", True)),
                                 ("Black", ("black", False)), ("black, matte", ("black", False)), ("matte black", ("green", True)),
                                 ("red solder mask", ("green", True)), ("green", ("green", False)), ("...", ("green", True))):
            with self.subTest(colour=colour):
                self.assertEqual(look_name(colour), expected)

    def test_a_colour_with_no_look_is_drawn_green(self):
        for words in ("red solder mask", "matte black", 7, ""):
            with self.subTest(words=words):
                record = json.loads(json.dumps(RECORD))
                record["facts"]["board_colour"]["value"] = words
                self.assertEqual(body_of(self.drawn(record)).get("fill"), LOOKS["green"].board)

    def test_the_diagram_names_the_look_of_a_surface(self):
        diagram = SvgPerfboardDiagram()
        self.assertIs(diagram.look(PerfboardSurfaceMaker().make(RECORD)), LOOKS["black"])
        self.assertIs(diagram.look(PerfboardSurfaceMaker().make(without_colour())), LOOKS["green"])


class TheOutlineTest(unittest.TestCase):
    """P1522 R-1 to R-3: on the front face of a black board, the board and the parts drawn from their record get a light outline,
    a rect over the part's box inside its `g.part`, before its title; a part placed by its pins gets none; a green board gets none."""

    @classmethod
    def setUpClass(cls):
        read = planned_layout.read_build(ROOT / "tests" / "data" / "breadboard" / "button-light" / "requirements.json")
        geometry, catalog = planned_layout.load_part_inputs(read)
        cls.surface = PerfboardSurfaceMaker().make(RECORD)
        cls.layout = PerfboardPlanner().plan(cls.surface, geometry, catalog)
        cls.geometry = geometry
        cls.parts = [(part, geometry.part(part.type), PartPictures().picture(part)) for part in cls.layout.parts]

    def groups(self, surface=None, parts=None):
        root = ElementTree.fromstring(SvgPerfboardDiagram().text(surface or self.surface, parts or self.parts))
        return root, {group.get("data-part"): group for group in face(root, "front").iter(NS + "g") if group.get("class") == "part"}

    @staticmethod
    def outlines(group):
        return [child for child in group if child.tag == NS + "rect" and not child.get("stroke-dasharray")]  # the no top view mark's box is dashed

    def test_the_board_is_outlined_and_the_parts_not_drawn_from_a_record_are_not(self):
        _, groups = self.groups()
        self.assertEqual(sorted(name for name, group in groups.items() if self.outlines(group)), ["board"])

    def test_the_outline_is_the_canvas_s_light_grey_hairline_over_the_part_s_box_with_no_fill(self):
        _, groups = self.groups()
        rect, = self.outlines(groups["board"])
        width, height = self.geometry.part(self.layout.parts[0].type)["size"]
        self.assertEqual((rect.get("x"), rect.get("y"), rect.get("width"), rect.get("height")), ("0", "0", str(round_px(width)), str(round_px(height))))
        self.assertEqual((rect.get("fill"), rect.get("stroke"), rect.get("stroke-opacity")), ("none", "#8E969E", "0.85"))
        self.assertEqual(rect.get("stroke-width"), str(round_px(0.3 * 9.6 / 2.54)))

    def test_the_outline_stands_inside_the_part_s_group_after_its_picture_and_before_its_title(self):
        part, part_px, _ = self.parts[0]
        _, groups = self.groups(parts=[(part, part_px, Picture("<rect/>", (0, 0, 1, 1), "by someone"))])
        board = groups["board"]
        self.assertEqual([child.tag.replace(NS, "") for child in board], ["g", "rect", "title"])
        ids = [index for index, child in enumerate(board) if child.tag == NS + "rect"]
        self.assertEqual(ids, [1])

    def test_a_board_with_no_top_view_keeps_its_outline_and_its_mark(self):
        _, groups = self.groups()
        board = groups["board"]
        self.assertEqual([child.tag.replace(NS, "") for child in board], ["rect", "rect", "text"])  # the dashed box, the outline, the words
        self.assertEqual(len(self.outlines(board)), 1)

    def test_the_corner_is_the_record_s_corner_radius_in_px_and_none_when_it_states_none(self):
        part, part_px, picture = self.parts[0]
        for radius, expected in ((None, None), (0, None), (1.5, str(round_px(1.5 * 9.6 / 2.54))), (True, None), ("2", None)):
            with self.subTest(radius=radius):
                record = json.loads(json.dumps(part.record))
                record["physical"]["corner_radius_mm"] = radius
                _, groups = self.groups(parts=[(part._replace(record=record), part_px, picture)])
                self.assertEqual(self.outlines(groups["board"])[0].get("rx"), expected)

    def test_a_part_drawn_from_its_record_is_outlined_too_and_one_with_no_record_is_not(self):
        part, part_px, picture = self.parts[0]
        module = part._replace(id="Module1", type="spark-module-some-record")
        _, groups = self.groups(parts=[(module, part_px, picture)])
        self.assertEqual(len(self.outlines(groups["Module1"])), 1)
        other = part._replace(id="Other", type="wokwi-other")
        _, groups = self.groups(parts=[(other, part_px, picture)])
        self.assertEqual(self.outlines(groups["Other"]), [])

    def test_a_picture_placed_by_its_pins_is_never_outlined_even_a_module(self):
        part, part_px, picture = self.parts[0]
        module = part._replace(id="Module1", type="spark-module-some-record")
        _, groups = self.groups(parts=[(module, part_px, Picture("<rect/>", (0, 0, 1, 1), "", "", {"1": [0, 0]}))])
        self.assertEqual(self.outlines(groups["Module1"]), [])

    def test_the_back_face_holds_no_outline_and_no_part(self):
        root, _ = self.groups()
        self.assertEqual([rect for rect in face(root, "back").iter(NS + "rect") if rect.get("data-board") != "body"], [])

    def test_a_green_board_has_no_outline_on_any_part(self):
        surface = PerfboardSurfaceMaker().make(without_colour())
        _, groups = self.groups(surface)
        self.assertEqual([name for name, group in groups.items() if self.outlines(group)], [])


if __name__ == "__main__":
    unittest.main()
