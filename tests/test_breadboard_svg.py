"""
The breadboard as a picture (P268, #302): breadboard.svg beside the sheet, drawn by spark from the same layout as the
Wokwi diagram, with a dashed "no top view" box for a part no maker draws (P1450 L4).

    python3 -m unittest tests.test_breadboard_svg
"""

import hashlib
import json
import math
import os
import re
import shutil
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ElementTree
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401
from fakes import FakePartPictures, placed_part  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.breadboard import board_marks as board_marks_module, breadboard_scene, drawing, label_measure, part_captions, part_pictures, planned_layout, sheet, svg_diagram, wire_pills, wire_routing, wiring_steps  # noqa: E402
from spark.breadboard.spacing import BodyBox  # noqa: E402
from test_breadboard_layout import EPAPER, RECORD_BOARD, epaper_inputs, record_inputs  # noqa: E402

XIAO = ROOT / "tests" / "data" / "breadboard" / "button-light-xiao"
MOTOR = ROOT / "tests" / "data" / "breadboard" / "motor"
NS = {"svg": "http://www.w3.org/2000/svg"}


def in_store():
    return mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()})


def xiao_svg(pictures=None):
    with in_store():
        read = sheet._read_build(XIAO / "requirements.json")
        layout = sheet._plan_layout(read)
    return svg_diagram.SvgBreadboardDiagram().text(breadboard_scene.BreadboardSceneMaker(pictures=pictures).make(layout)), layout


class ThePictureTest(unittest.TestCase):
    def test_a_picture_s_first_title_is_its_credit_and_stays_out_of_its_markup(self):
        picture = part_pictures.read_picture('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 2 1"><title>by someone'
                                             '</title><rect width="2" height="1"/></svg>')
        self.assertEqual((picture.credit, "title" in picture.markup, picture.note), ("by someone", False, ""))


class TheFireBeetlePictureTest(unittest.TestCase):
    """P946: the FireBeetle drawn from the PO's old wiring page's group (MIT), turned a quarter into spark's frame."""

    BOARD = json.loads((ROOT / "boards" / "firebeetle2-esp32s3.json").read_text())
    ENTRY = BOARD["documents"]["top-view"]
    PATH = ROOT / "data" / "sources" / ENTRY["sha256"] / ENTRY["file"]

    def test_the_record_keeps_it_by_its_checksum(self):
        self.assertEqual(hashlib.sha256(self.PATH.read_bytes()).hexdigest(), self.ENTRY["sha256"])
        self.assertEqual(self.BOARD["pictures"]["breadboard-top"]["document"], "top-view")

    def test_it_is_turned_a_quarter_clockwise_never_mirrored(self):
        root = ElementTree.fromstring(self.PATH.read_text())
        group = root.find("svg:g", NS)
        a, b, c, d, e, f = [float(n) for n in re.findall(r"-?[\d.]+", group.get("transform"))]
        self.assertGreater(a * d - b * c, 0)
        self.assertEqual((a, d), (0.0, 0.0))
        self.assertGreater(b, 0)  # the old page's length (x) runs down spark's frame, toward the USB end

        def place(x, y):
            return (a * x + c * y + e, b * x + d * y + f)

        usb = next(rect for rect in group.findall("svg:rect", NS) if rect.get("fill") == "#b9c0c5")
        corners = [place(float(usb.get("x")) + dx, float(usb.get("y")) + dy)
                   for dx in (0, float(usb.get("width"))) for dy in (0, float(usb.get("height")))]
        self.assertGreater(min(y for _, y in corners), 50)
        outline = next(rect for rect in group.findall("svg:rect", NS) if rect.get("fill") == "#16202a")
        top_left = place(float(outline.get("x")), float(outline.get("y")) + float(outline.get("height")))
        self.assertAlmostEqual(top_left[0], 0, places=1)
        self.assertAlmostEqual(top_left[1], 0, places=1)

    def test_it_fits_its_frame_holds_no_pad_label_and_credits_the_po_s_page(self):
        from spark.breadboard import part_shape
        from spark.breadboard.picture_check import PictureCheck
        board = json.loads((ROOT / "boards" / "firebeetle2-esp32s3.json").read_text())
        self.assertEqual(PictureCheck(part_shape.RecordShapeSource().find_shape(board)).problems(self.PATH.read_bytes()), [])
        self.assertEqual(part_pictures.read_picture(self.PATH.read_text()).credit,
                         "FireBeetle 2 ESP32-S3: drawing from the PO's pixel-games wiring page (pixel-master/docs/wiring.html), MIT")

    def test_the_battery_socket_is_on_the_d10_edge_as_the_po_s_board_has_it(self):
        # The PO's bench look (2026-11-28, P1334): USB-C at the near edge, the 14-pin row with D10 on the left edge, BAT on the same edge
        root = ElementTree.fromstring(self.PATH.read_text())
        group = root.find("svg:g", NS)
        a, b, c, d, e, f = [float(n) for n in re.findall(r"-?[\d.]+", group.get("transform"))]
        bat = next(text for text in group.findall("svg:text", NS) if text.text == "BAT")
        x = a * float(bat.get("x")) + c * float(bat.get("y")) + e
        self.assertLess(x, 25.4 / 2)
        from spark.breadboard import part_shape
        board = json.loads((ROOT / "boards" / "firebeetle2-esp32s3.json").read_text())
        pins = part_shape.RecordShapeSource().find_shape(board).pins
        self.assertLess(pins["D10"][0], 25.4 / 2)
        self.assertGreater(pins["RX"][0], 25.4 / 2)


class TheSvgTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text, cls.layout = xiao_svg()
        cls.root = ElementTree.fromstring(cls.text)

    def test_it_is_svg_with_no_link_outside_and_small(self):
        self.assertEqual(self.root.tag, "{http://www.w3.org/2000/svg}svg")
        self.assertTrue(self.text.startswith('<svg xmlns="http://www.w3.org/2000/svg"'), self.text[:80])
        self.assertNotIn("ns0:", self.text)
        self.assertEqual(re.findall(r"https?://[^\"' ]+", self.text), ["http://www.w3.org/2000/svg"])
        self.assertLess(len(self.text.encode()), 30000)
        for attribute in ("width", "height", "viewBox"):
            self.assertTrue(self.root.get(attribute), attribute)

    def test_the_same_layout_gives_the_same_bytes(self):
        self.assertEqual(hashlib.sha256(self.text.encode()).hexdigest(),
                         hashlib.sha256(xiao_svg()[0].encode()).hexdigest())

    def test_the_bytes_are_the_ones_reviewed(self):
        # Seen in a render on 2026-10-16 (P268): a change to the picture is a decision, made by updating this number.
        # P949: the keys data-step and data-part, and the dot of each pin used or free, seen in a render on 2026-11-20.
        self.assertEqual(hashlib.sha256(self.text.encode()).hexdigest(),
                         "be077e88a158246ad475d9a280ff2ecf5a9675b1f77c69b76657f51c442c0364")  # Main's turned board, drawn with this branch's named captions (the bytes of the two joined; old pins: f9bb628e, ed1e6cae). The board lies the other way round, its plug away from the parts, seen in a render on 2026-12-26 (old pin: 5246b8da). P1955 and P2124: captions keep off the rail holes and pill 7 and its like keep off other rails, so only captions and pills move (old pin: d507bed3). P2056: no pill lies on a hole of a rail its wire does not end in, so pills 6 and 7 move (old pin: cd2b7708). P2039: pill 7 lies across inside the board's outline, and the picture is 267.515 px high, not 324.867 (old pin: 156b26f3). P2029: the wires lie inside the board where a track is free (old pin: 786ef67d). P1892: the body is the record's 82.1 x 53.0 mm, the numbers sit beside rows a and j, pills 7, 8 and 9 and the LED's caption keep clear of them (old pin: 4a1bbd1e). P1450 L4: the XIAO is the dashed "no top view" box, lightly filled, its note wrapped (old pin: 1a89575a; spark-main looked at the sheets on 2026-12-05 and asked for the fill and the wrap); P1482: the dots say the record's pin names (K, A, B), no other change; before it, P1464: data-pin on each pin dot, no other change (the goldens read with it removed equal the old ones); seen in Chrome by spark-main on 2026-11-30: step 4 one dot at 24b.g, step 9 nothing at 18b.g, step 10 R1 whole. Before it, P1404: the keys on caption, labels and dots. P1240: the 6 mm button over the gap in e12, e14, f12, f14, seen in Chrome on 2026-11-27. Before it, P953: the wires around the parts; ground through the - rail; PR 4a: a pill on each wire and the palette's hex, pill 7 clear of the rail signs; PR 4b: a caption per part outside its body, at its left edge (the review of PR #1379), seen in a render on 2026-11-20

    def test_no_jumper_bends_on_a_hole(self):
        # The refuter (P268): a bend on a hole of another group looks like a joint that is not there.
        holes = [(hole.x, hole.y) for hole in drawing.WokwiGeometry.load().surface.holes]
        paths = [path for under, color, _ in wires(self.root) for path in (under, color)]
        self.assertEqual(len(paths), 2 * len(self.layout.jumpers))
        for path in paths:
            numbers = [float(n) for n in re.findall(r"-?[\d.]+", path.get("d"))]
            for x, y in zip(numbers[2:-2:2], numbers[3:-2:2]):
                self.assertFalse(any(abs(x - hx) < 1 and abs(y - hy) < 1 for hx, hy in holes), (x, y))

    def test_each_jumper_runs_from_hole_center_to_hole_center_in_its_step_s_color(self):
        # The hole centers come from the data file here, not from the layout the renderer read.
        board = json.loads((ROOT / "data" / "wokwi-geometry.json").read_text())["breadboard"]

        def center(name):
            group, letter = name.split(".")
            if group in board["rails_y"]:  # P953: a rail hole, tp.3, counted along its rail in blocks
                number = int(letter) - 1
                return (board["first_rail_x"] + board["pitch"] * (number + number // board["rail_block"]),
                        board["rails_y"][group])
            return (board["first_column_x"] + board["pitch"] * (int(group[:-1]) - 1), board["letters_y"][letter])

        # each jumper has two paths on one route, the white under-stroke and its color (P947); the color one is read
        paths = [color for _, color, _ in wires(self.root)]
        self.assertEqual(len(paths), len(self.layout.jumpers))
        for path, jumper in zip(paths, self.layout.jumpers):
            numbers = [float(n) for n in re.findall(r"-?[\d.]+", path.get("d"))]
            self.assertAlmostEqual(numbers[0], center(jumper.one.name)[0], places=3)
            self.assertAlmostEqual(numbers[1], center(jumper.one.name)[1], places=3)
            self.assertAlmostEqual(numbers[-2], center(jumper.other.name)[0], places=3)
            self.assertAlmostEqual(numbers[-1], center(jumper.other.name)[1], places=3)
            self.assertEqual(path.get("stroke"), WIRE_HEX[wiring_steps.JumperColors().of(
                {one.step: one.role for one in self.layout.jumpers})[jumper.step]])  # P953: the word's hex

    def test_a_turned_part_turns_about_its_measured_center(self):
        board = next(part for part in self.layout.parts if part.id == wiring_steps.THE_BOARD)
        groups = [g for g in self.root.findall("svg:g", NS) if "rotate(270 34 44)" in (g.get("transform") or "")]
        self.assertEqual(len(groups), 1)
        self.assertEqual(board.rotate, 270)

    def test_another_pictures_source_changes_only_the_pictures(self):
        faked, _ = xiao_svg(FakePartPictures())
        self.assertIn("fake picture of wokwi-led", faked)
        self.assertEqual(without_pictures(faked), without_pictures(self.text))

    def test_a_picture_with_pins_is_placed_by_them_at_true_scale_and_one_without_keeps_the_fit(self):
        # P1450 L1: the led's picture holds pins, so its group is placed by them; every other part keeps today's fit
        class Pinned(FakePartPictures):
            def picture(self, part):
                picture = super().picture(part)
                return picture._replace(pins={"A": (0.0, 0.0), "C": (2.54, 0.0)}) if part.type == "wokwi-led" else picture

        text, layout = xiao_svg(Pinned())
        led = next(part for part in layout.parts if part.type == "wokwi-led")
        inners = {group.get("data-part"): next(child for child in group if child.tag.endswith("}g"))
                  for group in ElementTree.fromstring(text).findall("svg:g", NS) if group.get("class") == "part"}
        pinned = inners[led.id].get("transform")
        self.assertTrue(pinned.startswith("translate("), pinned)
        self.assertIn("scale(3.78 3.78)", pinned)
        self.assertIn("translate(-1.27 0)", pinned)
        self.assertTrue(all(inner.get("transform").startswith("scale(") for part, inner in inners.items() if part != led.id))


def lens_picture(color):
    """A picture with one radial gradient, whose own id is `lens` whatever its color."""
    return part_pictures.Picture('<circle cx="5" cy="5" r="4" fill="url(#lens)"/><radialGradient id="lens"><stop offset="0" '
                                 'stop-color="%s"/></radialGradient>' % color, (0.0, 0.0, 10.0, 10.0), "")


class TheGradientsTest(unittest.TestCase):
    """P1450 L2: each gradient of a part's picture stands once in the sheet's root `<defs>`, under its drawn id."""

    @staticmethod
    def drawn(by_type):
        class Gradients(FakePartPictures):
            def picture(self, part):
                return by_type.get(part.type) or super().picture(part)

        text, layout = xiao_svg(Gradients())
        return ElementTree.fromstring(text), text

    def test_two_pictures_with_one_own_id_get_two_gradients_and_each_fill_names_its_own(self):
        root, _ = self.drawn({"wokwi-led": lens_picture("#ff0000"), "wokwi-pushbutton-6mm": lens_picture("#0000ff")})
        defs = root.findall("svg:defs", NS)
        self.assertEqual(len(defs), 1)
        self.assertIs(root[0], defs[0])
        colors = {gradient.get("id"): gradient[0].get("stop-color") for gradient in defs[0]}
        self.assertEqual(sorted(colors.values()), ["#0000ff", "#ff0000"])
        fills = {group.get("data-part"): next(group.iter("{%s}circle" % NS["svg"])).get("fill")[5:-1]
                 for group in root.findall("svg:g", NS) if group.get("class") == "part"
                 and next(group.iter("{%s}circle" % NS["svg"]), None) is not None and "picture-" in next(group.iter("{%s}circle" % NS["svg"])).get("fill")}
        self.assertEqual(len(fills), 2)
        self.assertEqual(sorted(colors[fill] for fill in fills.values()), ["#0000ff", "#ff0000"])

    def test_one_picture_for_the_led_and_the_button_is_drawn_twice_and_its_gradient_written_once(self):
        # the refuter's R-3: the one GradientDefinitions of the drawing, reused by each part
        one = lens_picture("#00ff00")
        root, text = self.drawn({"wokwi-led": one, "wokwi-pushbutton-6mm": one})
        (defs,) = root.findall("svg:defs", NS)
        self.assertEqual(len(defs), 1)
        self.assertEqual(text.count('id="picture-'), 1)
        self.assertEqual(text.count("url(#%s)" % defs[0].get("id")), 2)

    def test_with_no_gradient_the_sheet_holds_no_defs_and_the_same_bytes_twice(self):
        first, _ = xiao_svg(FakePartPictures())
        self.assertNotIn("<defs", first)
        self.assertEqual(xiao_svg(FakePartPictures())[0], first)
        self.assertEqual(self.drawn({"wokwi-led": lens_picture("#f00")})[1], self.drawn({"wokwi-led": lens_picture("#f00")})[1])


def without_pictures(text):
    """The SVG with each part's picture and credit taken out: what no pictures source may change."""
    root = ElementTree.fromstring(text)
    for group in root.findall("svg:g", NS):
        for child in list(group):
            mark = group.get("class") == "part" and child.tag.endswith(("rect", "text"))  # the no top view mark is a picture too
            if child.tag.endswith("title") or (child.get("transform") or "").startswith("scale") or mark:
                group.remove(child)
    return ElementTree.tostring(root, encoding="unicode")


def record_svg():
    with in_store():
        read = sheet._read_build(RECORD_BOARD / "requirements.json")
    layout = drawing.BreadboardPlanner(*record_inputs(read)).plan(read.steps)
    return svg_diagram.SvgBreadboardDiagram().text(breadboard_scene.BreadboardSceneMaker(pictures=planned_layout.PART_PICTURES).make(layout)), layout


class TheRecordBoardSvgTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text, cls.layout = record_svg()
        cls.root = ElementTree.fromstring(cls.text)
        cls.texts = [element.text for element in cls.root.iter("{http://www.w3.org/2000/svg}text")]

    def test_every_pad_label_is_written_once_beside_its_pin(self):
        # P953 PR 4b: in the steps' words, so the S3's GND1, GND2 and GND3 are three labels GND
        board = self.layout.geometry.part(self.layout.parts[0].type)
        self.assertEqual(len(board["pins"]), 32)
        labels = [text.text for text, _ in pad_labels(self.root)]
        self.assertEqual(len(labels), 32)
        for pad in board["pins"]:
            word = "GND" if pad in ("GND1", "GND2", "GND3") else pad
            self.assertEqual(labels.count(word), 3 if word == "GND" else 1, pad)

    def test_a_doubtful_pad_has_a_dashed_ring_and_the_others_have_none(self):
        rings = [c for c in self.root.iter("{http://www.w3.org/2000/svg}circle") if c.get("stroke-dasharray")]
        self.assertEqual(len(rings), 2)

    def test_the_usb_end_is_marked_with_no_word_of_its_own(self):
        marks = [rect for rect in self.root.iter("{http://www.w3.org/2000/svg}rect") if rect.get("fill") == "#cfd8dc"]
        self.assertEqual(len(marks), 1)
        self.assertNotIn("USB-C", self.texts)

    def test_the_note_is_the_unverified_groups_of_the_board_once_and_the_board_keeps_its_ground_and_doubts(self):
        board = self.layout.geometry.part(self.layout.parts[0].type)
        self.assertEqual((board["ground"], board["doubtful"]), ("GND2", ["GND1", "GND3"]))
        # P953 PR 4b: one line for the board, its groups by their words after its caption's name
        self.assertEqual(self.texts.count("DFRobot FireBeetle 2 ESP32-S3: pads, USB end and the pads in a dashed ring not "
                                          "verified."), 1)

    def test_the_surface_has_63_columns_and_four_rails_of_50_holes(self):
        # P953: the full board got rails, a drawing convention as on the old page
        terminal, rails = [p.get("d") for p in self.root.findall("svg:path", NS)][:2]
        self.assertEqual(len(re.findall(r"M[\d.]+ [\d.]+h0", terminal)), 630)
        self.assertEqual(len(re.findall(r"M[\d.]+ [\d.]+h0", rails)), 200)
        self.assertEqual(len(self.root.findall("svg:line", NS)), 4)

    def test_the_same_layout_gives_the_same_bytes(self):
        self.assertEqual(self.text, svg_diagram.SvgBreadboardDiagram().text(
            breadboard_scene.BreadboardSceneMaker(pictures=planned_layout.PART_PICTURES).make(self.layout)))

    def test_the_picture_is_the_one_looked_at_on_2026_11_20(self):
        # rendered and looked at once (pad labels, rings, USB end, note); regenerate the hash only on purpose. P949: the keys,
        # and the dot of each pin used or free, seen in a render on 2026-11-20. P946: the FireBeetle drawn from the old
        # page's group (no glow, each word upright or sideways on the sheet), BAT then on the RX edge (P1334 moved RX to the other edge, 2026-11-28), and no "row side not verified" in the note, seen in a render on 2026-11-20.
        self.assertEqual(hashlib.sha256(self.text.encode()).hexdigest(),
                         "a0efdce63728c617704c36dfe8c758f19992cf5abd87e7cbad13b15cde3ba375")  # P1955 and P2124: only captions and pills move (old pin: 87f2597f). P2056: no pill lies on a hole of a rail its wire does not end in, only pills move (old pin: ad342eb5). P1450 L4: the FireBeetle is its kept top view, placed by its pins (old pin: ba9bad72); P1482: the dots say the record's pin names (K, A, B), no other change; before it, P1464: data-pin on each pin dot, no other change (the goldens read with it removed equal the old ones); seen in Chrome by spark-main on 2026-11-30: step 4 one dot at 24b.g, step 9 nothing at 18b.g, step 10 R1 whole. Before it, P1404: the keys on caption, labels and dots. P1351: the wires' ties break another way, wire 5 two tracks lower (y 94.2 to 113.4), seen in Chrome on 2026-11-29. Before it, P1334: the FireBeetle's 14-pin row and BAT on one edge, D10 farthest from USB-C, RX on the other, seen in Chrome on 2026-11-28. Before it, P1240: the 6 mm button over the gap in e30, e32, f30, f32, seen in Chrome on 2026-11-27. Before it, P953: the wires around the parts; ground through the - rail; PR 4a: a pill on each wire and the palette's hex; PR 4b: the pads in the steps' words read bottom to top, a caption per part and its note line, seen in a render on 2026-11-20

    def test_the_board_is_drawn_from_its_record_s_picture_with_its_credit(self):
        board = next(group for group in self.root.findall("svg:g", NS) if group.get("data-part") == wiring_steps.THE_BOARD and group.get("class") == "part")
        self.assertTrue(any(rect.get("fill") == "#16202a" for rect in board.iter("{http://www.w3.org/2000/svg}rect")))
        self.assertIn("pixel-master/docs/wiring.html", board.find("svg:title", NS).text)

    def test_the_xiao_has_none_of_it(self):
        text, _ = xiao_svg()
        self.assertNotIn("#cfd8dc", text)
        # no doubtful pad's dashed ring; P953: a wire that bends more than 4 times is dashed too, so the rings are counted
        self.assertEqual(len([circle for circle in svg_all(ElementTree.fromstring(text), "circle")
                              if circle.get("stroke-dasharray")]), 0)


class TheModuleSvgTest(unittest.TestCase):
    """P945: the e-paper drawn from its record beside the FireBeetle: its pads named into its body, no USB mark."""

    @classmethod
    def setUpClass(cls):
        with in_store():
            read = sheet._read_build(EPAPER / "requirements.json")
        geometry, catalog = epaper_inputs(read)
        cls.layout = drawing.BreadboardPlanner(geometry, catalog).plan(read.steps)
        cls.text = svg_diagram.SvgBreadboardDiagram().text(breadboard_scene.BreadboardSceneMaker().make(cls.layout))
        cls.root = ElementTree.fromstring(cls.text)
        cls.module = next(part for part in cls.layout.parts if part.id == "Epaper2in9BwrMhEtLive")
        cls.part_px = geometry.part(cls.module.type)

    def test_each_label_of_a_top_edge_row_sits_below_its_pad_within_half_a_pitch_turned_along_the_column(self):
        labels = {element.text: element for element in self.root.iter("{http://www.w3.org/2000/svg}text")
                  if element.text in self.part_px["pins"]}
        self.assertEqual(sorted(labels), sorted(["VCC", "GND", "SDI", "SCLK", "CS", "D/C", "Reset", "Busy"]))
        for pad, (x, y) in self.part_px["pins"].items():
            with self.subTest(pad=pad):
                label = labels[pad]
                self.assertLessEqual(abs(float(label.get("x")) - x), 4.8)
                self.assertGreater(float(label.get("y")), y)
                # P953 PR 4b: turned back a quarter, so it reads bottom to top
                self.assertTrue(label.get("transform").startswith("rotate(-90 "), label.get("transform"))

    def test_a_label_of_a_bottom_edge_row_sits_above_its_pad(self):
        # P953 PR 4b: it reads bottom to top, on a module turned by 0 or half round
        place = breadboard_scene.IntoBodyLabels(label_measure.PxLabelMeasure(7)).place(50, 160, {"center": [100, 83]}, 0)
        self.assertEqual((place.y < 160, abs(place.x - 50) <= 4.8, place.anchor, place.rotate), (True, True, "start", -90))
        place = breadboard_scene.IntoBodyLabels(label_measure.PxLabelMeasure(7)).place(50, 4.8, {"center": [100, 83]}, 0)
        self.assertEqual((place.y > 4.8, place.anchor), (True, "end"))
        place = breadboard_scene.IntoBodyLabels(label_measure.PxLabelMeasure(7)).place(50, 4.8, {"center": [100, 83]}, 180)
        self.assertEqual((place.y > 4.8, abs(place.x - 50) <= 4.8, place.anchor, (180 + place.rotate) % 360),
                         (True, True, "start", 270))

    def test_the_module_draws_no_usb_mark_and_the_board_keeps_its_one(self):
        marks = [rect for rect in self.root.iter("{http://www.w3.org/2000/svg}rect") if rect.get("fill") == "#cfd8dc"]
        self.assertEqual(len(marks), 1)

    def test_the_module_is_named_by_its_record_s_name(self):
        # P953 PR 4b: its caption, the record's name up to its first comma, in place of its short name in its body
        texts = [element.text for element in self.root.iter("{http://www.w3.org/2000/svg}text")]
        self.assertIn("MH-ET LIVE 2.9 Inch E-paper Module", texts)
        self.assertNotIn("Epaper2in9BwrMhEtLive", texts)

    def test_the_canvas_holds_the_module_that_hangs_below_the_holes(self):
        bottom = self.module.top + self.part_px["size"][1]
        self.assertGreater(bottom, max(hole.y for hole in self.layout.geometry.surface.holes))
        self.assertGreaterEqual(float(self.root.get("height")), bottom + svg_diagram.SvgBreadboardDiagram.MARGIN_PX)

    def test_the_canvas_holds_each_body_when_no_wire_or_caption_reaches_past_it(self):
        # P969 PR 3: the canvas reads each body of the scene; here the wires run round the module and its caption sits
        # below it, so the scene is drawn with no wire and each caption moved onto the board
        scene = breadboard_scene.BreadboardSceneMaker().make(self.layout)
        board = scene.marks.box()
        bare = scene._replace(jumpers=(), parts=tuple(part._replace(caption=part.caption._replace(
            x=board.left + 10, y=board.top + 10)) for part in scene.parts))
        # P969 revision 25: the extent is made once, before the scene, so a scene changed here gets its grid again
        bare = bare._replace(grid=breadboard_scene.SceneGrid.of(self.layout.geometry.surface, breadboard_scene.extent_of(
            bare.marks, bare.parts, (), ())))
        x, y, width, height = [float(n) for n in ElementTree.fromstring(
            svg_diagram.SvgBreadboardDiagram().text(bare)).get("viewBox").split()]
        self.assertGreater(max(part.body.bottom for part in scene.parts), board.bottom + 19.2)
        for part in scene.parts:
            with self.subTest(part.part.id):
                self.assertLessEqual(x, part.body.left - 19.2 + 0.01)
                self.assertLessEqual(y, part.body.top - 19.2 + 0.01)
                self.assertGreaterEqual(x + width, part.body.right + 19.2 - 0.01)
                self.assertGreaterEqual(y + height, part.body.bottom + 19.2 - 0.01)


WALK = ROOT / "tests" / "data" / "breadboard" / "walk-c6"


def walk_svg(palette=None):
    with in_store():
        layout = sheet._plan_layout(sheet._read_build(WALK / "requirements.json"))
    return svg_diagram.SvgBreadboardDiagram(palette=palette).text(breadboard_scene.BreadboardSceneMaker(palette=palette).make(layout)), layout


def svg_all(root, tag):
    return list(root.iter("{http://www.w3.org/2000/svg}%s" % tag))


class TheBoardLookTest(unittest.TestCase):
    """P953 (#1359): the breadboard in the old page's look (the README's wiring page): a white page, the board's warm body
    with its edge, the gap's band, square holes, four rails with their lines and signs, the letters and the numbers."""

    @classmethod
    def setUpClass(cls):
        cls.text, cls.layout = walk_svg()
        cls.root = ElementTree.fromstring(cls.text)
        cls.rects = svg_all(cls.root, "rect")
        cls.texts = svg_all(cls.root, "text")

    def test_the_page_is_white_and_covers_the_whole_view_box(self):
        x, y, width, height = [float(n) for n in self.root.get("viewBox").split()]
        page = self.rects[0]
        self.assertEqual(page.get("fill"), "#ffffff")
        self.assertEqual([float(page.get(key)) for key in ("x", "y", "width", "height")], [x, y, width, height])
        self.assertEqual((float(self.root.get("width")), float(self.root.get("height"))), (width, height))

    def test_the_board_has_its_body_edge_and_gap_band(self):
        board, gap = self.rects[1], self.rects[2]
        self.assertEqual((board.get("fill"), board.get("stroke"), board.get("rx")), ("#f4f1ea", "#c9c3b6", "4.3"))
        self.assertEqual(gap.get("fill"), "#e7e2d7")
        # the gap lies between row e (89.4) and row f (118.2), 24 px high, across the board's width
        self.assertEqual((float(gap.get("y")), float(gap.get("height"))), (91.8, 24))
        self.assertEqual((gap.get("x"), gap.get("width")), (board.get("x"), board.get("width")))
        surface = self.layout.geometry.surface
        left, top = float(board.get("x")), float(board.get("y"))
        self.assertEqual((left, top), (round(min(h.x for h in surface.holes) - 19.2, 3), round(min(h.y for h in surface.holes) - 19.2, 3)))

    def test_the_terminal_holes_are_square_and_8d969c_and_the_rail_holes_c2c0b8(self):
        terminal, rails = svg_all(self.root, "path")[:2]
        self.assertEqual((terminal.get("stroke"), terminal.get("stroke-width"), terminal.get("stroke-linecap")),
                         ("#8d969c", "2.7", "square"))
        self.assertEqual((rails.get("stroke"), rails.get("stroke-width"), rails.get("stroke-linecap")),
                         ("#c2c0b8", "2.35", "square"))
        self.assertEqual(len(re.findall(r"M[\d.]+ [\d.]+h0", terminal.get("d"))), 630)
        self.assertEqual(len(re.findall(r"M[\d.]+ [\d.]+h0", rails.get("d"))), 200)

    def test_there_are_four_rail_lines_and_four_signs_in_their_colours(self):
        lines = svg_all(self.root, "line")
        self.assertEqual([(line.get("stroke"), line.get("stroke-width"), line.get("stroke-opacity")) for line in lines],
                         [("#d0202a", "0.8", "0.6"), ("#1668c7", "0.8", "0.6")] * 2)
        # the lines frame each pair: red above the + rail, blue below the - rail, 0.4 pitch off the holes
        self.assertEqual([float(line.get("y1")) for line in lines], [8.76, 26.04, 181.56, 198.84])
        signs = [(text.text, text.get("fill")) for text in self.texts if text.text in ("+", "−")]
        self.assertEqual(signs, [("+", "#d0202a"), ("−", "#1668c7")] * 2)

    def test_the_letters_a_to_j_are_at_the_left_edge_once(self):
        letters = [text for text in self.texts if text.text and len(text.text) == 1 and text.text in "abcdefghij"]
        self.assertEqual([text.text for text in letters], list("abcdefghij"))
        self.assertEqual({(text.get("x"), text.get("fill"), text.get("font-size")) for text in letters},
                         {("16.4", "#6b7176", "5.9")})

    def test_the_numbers_are_1_and_every_5_above_and_below(self):
        numbers = [text for text in self.texts if text.text and text.text.isdigit() and text.get("fill") == "#6b7176"]
        said = ["1"] + [str(n) for n in range(5, 64, 5)]
        self.assertEqual([text.text for text in numbers], said + said)
        self.assertEqual({float(text.get("x")) for text in numbers[:2]}, {26, 64.4})
        top, bottom = {text.get("y") for text in numbers[:13]}, {text.get("y") for text in numbers[13:]}
        self.assertEqual((len(top), len(bottom)), (1, 1))
        self.assertLess(float(top.pop()), 12.6)
        self.assertGreater(float(bottom.pop()), 195)

    def test_the_same_layout_gives_the_same_bytes(self):
        self.assertTrue(self.text == svg_diagram.SvgBreadboardDiagram().text(breadboard_scene.BreadboardSceneMaker().make(self.layout)))

    def test_the_font_family_is_set_once_on_the_root(self):
        # a part's own picture may set its own font; every text spark writes takes the root's
        self.assertEqual(self.root.get("font-family"), "Helvetica,Arial,sans-serif")
        own = ElementTree.fromstring(self.text)
        for group in own.findall("svg:g[@class='part'][@data-part]", NS):
            own.remove(group)
        self.assertEqual(ElementTree.tostring(own, encoding="unicode").count("font-family="), 1)

    def test_another_palette_changes_only_the_colours(self):
        palette = svg_diagram.BoardPalette.load()
        other = palette._replace(colors=dict(palette.colors, board="#000001"))
        text, _ = walk_svg(other)
        self.assertEqual(text.count("#000001"), 1)
        self.assertTrue(text.replace("#000001", "#f4f1ea") == self.text)


def wires(root):
    """Each drawn jumper's group: (under-stroke path, color path, end dots), in the order they are drawn."""
    found = []
    for group in root.findall("svg:g[@class='wire']", NS):
        paths, dots = group.findall("svg:path", NS), group.findall("svg:circle", NS)
        found.append((paths[0], paths[1], dots))
    return found


def segments(path):
    """The straight pieces of a jumper's path, ((x1, y1), (x2, y2)) each."""
    numbers = [float(n) for n in re.findall(r"-?[\d.]+", path.get("d"))]
    points = list(zip(numbers[::2], numbers[1::2]))
    return list(zip(points, points[1:]))


def shared_lines(drawn):
    """Each pair of pieces of two jumpers that lie on one line and overlap by more than 0 px."""
    pieces = [(number, piece) for number, path in enumerate(drawn) for piece in segments(path)]
    shared = []
    for index, (one, ((ax1, ay1), (ax2, ay2))) in enumerate(pieces):
        for other, ((bx1, by1), (bx2, by2)) in pieces[index + 1:]:
            if one == other:
                continue
            if ay1 == ay2 and by1 == by2 and abs(ay1 - by1) < 0.01:
                overlap = min(max(ax1, ax2), max(bx1, bx2)) - max(min(ax1, ax2), min(bx1, bx2))
            elif ax1 == ax2 and bx1 == bx2 and abs(ax1 - bx1) < 0.01:
                overlap = min(max(ay1, ay2), max(by1, by2)) - max(min(ay1, ay2), min(by1, by2))
            else:
                continue
            if overlap > 0.01:
                shared.append((one, other, ax1, ay1, overlap))
    return shared


def golden_svgs():
    """{golden file: its breadboard.svg}, for every golden sheet that holds a picture."""
    found = {}
    for path in sorted((ROOT / "tests" / "golden-breadboard").glob("breadboard-ok-*.txt")):
        text = path.read_text()
        if "--- breadboard.svg ---\n" in text:
            found[path.name] = text.split("--- breadboard.svg ---\n", 1)[1].split("\n--- ", 1)[0]
    return found


def epaper_svg():
    with in_store():
        read = sheet._read_build(EPAPER / "requirements.json")
    layout = drawing.BreadboardPlanner(*epaper_inputs(read)).plan(read.steps)
    return svg_diagram.SvgBreadboardDiagram().text(breadboard_scene.BreadboardSceneMaker().make(layout)), layout


class TheWireStyleTest(unittest.TestCase):
    """P947, the praised page's wire: a white under-stroke, the color on the same path, and a dot at each end, the
    color by what the jumper carries."""

    @classmethod
    def setUpClass(cls):
        cls.text, cls.layout = epaper_svg()
        cls.root = ElementTree.fromstring(cls.text)

    def test_each_jumper_is_one_group_with_an_under_stroke_its_color_and_two_end_dots_at_its_holes(self):
        drawn = wires(self.root)
        self.assertEqual(len(drawn), len(self.layout.jumpers))
        for (under, color, dots), jumper in zip(drawn, self.layout.jumpers):
            with self.subTest(step=jumper.step):
                self.assertEqual((under.get("stroke"), under.get("d")), ("#ffffff", color.get("d")))
                self.assertGreater(float(under.get("stroke-width")), float(color.get("stroke-width")))
                self.assertEqual([(float(dot.get("cx")), float(dot.get("cy")), dot.get("fill")) for dot in dots],
                                 [(round(hole.x, 3), round(hole.y, 3), color.get("stroke"))
                                  for hole in (jumper.one, jumper.other)])
                self.assertEqual(segments(color)[0][0], (round(jumper.one.x, 3), round(jumper.one.y, 3)))
                self.assertEqual(segments(color)[-1][1], (round(jumper.other.x, 3), round(jumper.other.y, 3)))

    def test_3v3_is_red_gnd_is_black_and_no_signal_is_either(self):
        colors = {jumper.step: color.get("stroke") for (_, color, _), jumper in zip(wires(self.root), self.layout.jumpers)}
        # P953: power and ground go through the rails, so 3V3 has two jumpers (3, 4) and GND two (9, 10)
        # P953 PR 4a: red and black drawn in the palette's hex
        self.assertEqual((colors[3], colors[4], colors[9], colors[10]), ("#d0202a", "#d0202a", "#20262b", "#20262b"))
        self.assertFalse({"#d0202a", "#20262b"} & {colors[step] for step in colors if step not in (3, 4, 9, 10)})


#: The fixtures whose pictures the pill tests read with their layouts: the walk's and those of the golden sheets.
PILL_FIXTURES = ("walk-c6", "button-light-xiao", "button-light", "epaper")
#: The colour of each word a jumper's colour is named by (P953, the visual spec's palette; revision 8 keeps "cyan").
WIRE_HEX = {"red": "#d0202a", "black": "#20262b", "green": "#0b7a43", "blue": "#1668c7", "purple": "#7a3fc0",
            "orange": "#b85c00", "magenta": "#b0127a", "cyan": "#0b7fa8", "gray": "#5f6b73"}


def fixture_svg(fixture):
    """(the sheet's picture of one fixture, its layout), planned and drawn as a build draws it, with an empty store."""
    with in_store():
        layout = sheet._plan_layout(sheet._read_build(ROOT / "tests" / "data" / "breadboard" / fixture / "requirements.json"))
        renderer = next(one for one in sheet.DRAWING_RENDERERS if isinstance(one, svg_diagram.SvgBreadboardDiagram))
        return renderer.text(sheet.SCENE_MAKER.make(layout)), layout


def pill_of(group):
    """The pill group inside one jumper's group."""
    return group.find("svg:g[@class='pill']", NS)


def pill_box(pill):
    """(left, top, right, bottom) of a pill as drawn: its rect, turned about its centre when its group turns it."""
    rect = pill.find("svg:rect", NS)
    x, y, width, height = (float(rect.get(key)) for key in ("x", "y", "width", "height"))
    turn = re.search(r"rotate\((-?[\d.]+) (-?[\d.]+) (-?[\d.]+)\)", pill.get("transform") or "")
    if not turn:
        return x, y, x + width, y + height
    angle, cx, cy = (float(n) for n in turn.groups())
    cos, sin = round(math.cos(math.radians(angle))), round(math.sin(math.radians(angle)))
    corners = [(cx + (px - cx) * cos - (py - cy) * sin, cy + (px - cx) * sin + (py - cy) * cos)
               for px in (x, x + width) for py in (y, y + height)]
    return (min(px for px, _ in corners), min(py for _, py in corners), max(px for px, _ in corners),
            max(py for _, py in corners))


def board_marks(root):
    """(text, box) of each mark printed on the board itself, the root's own centred texts (a caption and a note line
    start at their x): each row letter, column number and rail sign, its box 0.6 of its size wide a character, from 0.75
    of its size above its baseline to 0.25 below, about its x."""
    marks = []
    for text in root.findall("svg:text", NS):
        if text.get("text-anchor") == "middle":
            x, y, size = float(text.get("x")), float(text.get("y")), float(text.get("font-size"))
            half = 0.3 * size * len(text.text)
            marks.append((text.text, (x - half, y - 0.75 * size, x + half, y + 0.25 * size)))
    return marks


def boxes_meet(one, other, by=0):
    """True when two boxes (left, top, right, bottom) overlap or come closer than `by`."""
    return (one[0] - by <= other[2] and other[0] - by <= one[2] and one[1] - by <= other[3] and other[1] - by <= one[3])


class ThePillsTest(unittest.TestCase):
    """P953 PR 4a: every jumper carries one pill, the PO's "7  SDI to D11": its step's number in a white disc, then the
    two pads it joins, the board's last; on its wire, clear of every body, end dot, other wire and other pill."""

    @classmethod
    def setUpClass(cls):
        cls.drawn = {fixture: fixture_svg(fixture) for fixture in PILL_FIXTURES}
        cls.pictures = dict(golden_svgs(), **{fixture: text for fixture, (text, _) in cls.drawn.items()})

    def test_each_jumper_has_exactly_one_pill_inside_its_group(self):
        dashed = 0
        for name, text in self.pictures.items():
            with self.subTest(name):
                root = ElementTree.fromstring(text)
                groups = root.findall(".//svg:g[@class='wire']", NS)
                self.assertGreaterEqual(len(groups), 2)
                for group in groups:
                    self.assertEqual(len(group.findall("svg:g[@class='pill']", NS)), 1, group.get("data-step"))
                    self.assertEqual(pill_of(group).findall("svg:text", NS)[0].text, group.get("data-step"))
                    dashed += bool(group.findall("svg:path", NS)[1].get("stroke-dasharray"))
                self.assertEqual(len(root.findall(".//svg:g[@class='pill']", NS)), len(groups))
        self.assertGreaterEqual(dashed, 4)  # a dashed wire (the walk's 7, 10 and 11) carries its pill too

    def test_the_walk_s_pills_read_as_the_po_said(self):
        # read from the walk's sheet: 3 board 3V3 to a free + rail, 6 board D3 to the row of e-paper CS, 8 board GND to a
        # free - rail, 10 board MOSI to the row of e-paper SDI, ...
        root = ElementTree.fromstring(self.drawn["walk-c6"][0])
        words = {int(group.get("data-step")): pill_of(group).findall("svg:text", NS)[1].text
                 for group in root.findall(".//svg:g[@class='wire']", NS)}
        self.assertEqual(words, {3: "3V3 to + rail", 4: "3V3_2 to + rail", 5: "VCC to + rail", 6: "CS to D3",
                                 7: "D/C to D7", 8: "Reset to D11", 9: "GND to - rail", 10: "GND to - rail",
                                 11: "Busy to MISO", 12: "SDI to MOSI", 13: "SCLK to SCK"})

    def test_the_number_is_in_the_disc_before_the_words(self):
        for name, text in self.pictures.items():
            with self.subTest(name):
                for group in ElementTree.fromstring(text).findall(".//svg:g[@class='wire']", NS):
                    color = group.findall("svg:path", NS)[1].get("stroke")
                    pill = pill_of(group)
                    rect, disc = pill.find("svg:rect", NS), pill.find("svg:circle", NS)
                    number, words = pill.findall("svg:text", NS)
                    self.assertEqual((rect.get("height"), rect.get("rx"), rect.get("fill"), rect.get("stroke"),
                                      rect.get("stroke-width")), ("9.6", "4.8", color, "#ffffff", "0.53"))
                    self.assertEqual((disc.get("r"), disc.get("fill")), ("3.4", "#ffffff"))
                    self.assertAlmostEqual(float(disc.get("cx")) - float(rect.get("x")), 4.8, places=2)
                    self.assertEqual((number.get("x"), number.get("text-anchor"), number.get("font-size"),
                                      number.get("font-weight"), number.get("fill")),
                                     (disc.get("cx"), "middle", "5.3", "800", color))
                    self.assertGreaterEqual(float(words.get("x")), float(disc.get("cx")) + 3.4 + 1.6 - 0.01)
                    self.assertEqual((words.get("font-size"), words.get("font-weight"), words.get("fill")),
                                     ("6.1", "700", "#ffffff"))
                    self.assertAlmostEqual(float(rect.get("width")), 9.6 + 3.6 + 3.57 * len(words.text), places=2)

    def test_no_two_pill_boxes_touch(self):
        for name, text in self.pictures.items():
            with self.subTest(name):
                boxes = [(group.get("data-step"), pill_box(pill_of(group)))
                         for group in ElementTree.fromstring(text).findall(".//svg:g[@class='wire']", NS)]
                self.assertGreaterEqual(len(boxes), 2)
                self.assertEqual([(one, other) for index, (one, a) in enumerate(boxes) for other, b in boxes[index + 1:]
                                  if boxes_meet(a, b)], [])

    def test_no_pill_touches_a_body_an_end_dot_or_another_wire(self):
        for fixture, (text, layout) in self.drawn.items():
            with self.subTest(fixture):
                groups = ElementTree.fromstring(text).findall(".//svg:g[@class='wire']", NS)
                bodies = [(box.left, box.top, box.right, box.bottom) for box in (
                    BodyBox.of(part, layout.geometry.part(part.type)) for part in layout.parts)]
                dots = [(float(dot.get("cx")), float(dot.get("cy")), float(dot.get("r")) + float(dot.get("stroke-width")) / 2)
                        for group in groups for dot in group.findall("svg:circle", NS)]
                self.assertEqual(len(dots), 2 * len(layout.jumpers))
                for group in groups:
                    box = pill_box(pill_of(group))
                    with self.subTest(step=group.get("data-step")):
                        self.assertFalse([body for body in bodies if boxes_meet(box, body)])
                        self.assertFalse([dot for dot in dots if boxes_meet(box, (dot[0], dot[1], dot[0], dot[1]), dot[2])])
                        for other in groups:
                            if other is group:
                                continue
                            under, color = other.findall("svg:path", NS)[:2]
                            half = float(under.get("stroke-width")) / 2
                            near = [piece for piece in segments(color) if boxes_meet(box, (
                                min(piece[0][0], piece[1][0]), min(piece[0][1], piece[1][1]),
                                max(piece[0][0], piece[1][0]), max(piece[0][1], piece[1][1])), half)]
                            self.assertEqual(near, [], other.get("data-step"))
        # the review of PR #1377: no pill meets a printed mark of the board, a row letter, a column number or a rail's
        # sign, on every fixture and every golden picture (the rebuild's too); PR 4b: nor a part's caption
        for name, text in self.pictures.items():
            with self.subTest(name):
                root = ElementTree.fromstring(text)
                marks = board_marks(root) + [(words, caption_box(caption)) for words, caption in captions(root).items()]
                self.assertGreaterEqual(len([mark for mark, _ in marks if mark in ("+", "−")]), 2)
                self.assertGreaterEqual(len(captions(root)), 2)
                for group in root.findall(".//svg:g[@class='wire']", NS):
                    box = pill_box(pill_of(group))
                    self.assertEqual([mark for mark, other in marks if boxes_meet(box, other)], [], group.get("data-step"))

    def test_no_pill_meets_another_wire_on_any_golden_sheet(self):
        # P1512: the guard over every golden sheet and every drawn fixture, not only PILL_FIXTURES
        for name, text in self.pictures.items():
            with self.subTest(name):
                groups = ElementTree.fromstring(text).findall(".//svg:g[@class='wire']", NS)
                self.assertGreaterEqual(len(groups), 2)
                for group in groups:
                    box = pill_box(pill_of(group))
                    for other in groups:
                        if other is not group:
                            under, color = other.findall("svg:path", NS)[:2]
                            self.assertEqual([piece for piece in segments(color) if boxes_meet(box, (
                                min(piece[0][0], piece[1][0]), min(piece[0][1], piece[1][1]),
                                max(piece[0][0], piece[1][0]), max(piece[0][1], piece[1][1])),
                                float(under.get("stroke-width")) / 2)], [], (group.get("data-step"), other.get("data-step")))

    def test_every_pill_finds_a_free_place_on_every_fixture(self):
        # no pill falls back to its longest run's middle: each sits on a straight piece of its own wire, centred across
        # it, or, on a stub too short to hold it (a jumper into a rail), beside it or past its end, within 6 px of it
        for fixture, (_, layout) in self.drawn.items():
            with self.subTest(fixture):
                bodies = [BodyBox.of(part, layout.geometry.part(part.type)) for part in layout.parts]
                marks = board_marks_module.BoardMarks(layout.geometry.surface, board_marks_module.BoardPalette.load().sizes,
                                                      label_measure.PxLabelMeasure(7))
                obstacles = marks.obstacles(bodies)
                paths = wire_routing.TrackJumperRouter().route(layout, obstacles)
                signs = marks.sign_boxes()
                self.assertEqual(len(signs), 4)
                pills = wire_pills.PillLayout(4.0, 3.4, label_measure.PxLabelMeasure(7)).place(layout.jumpers, paths,
                                                                                                  obstacles._replace(marks=obstacles.marks + signs), marks.bounds(),
                                                                                                  marks.rail_hole_boxes())
                self.assertEqual(sorted(pills), sorted(jumper.step for jumper in layout.jumpers))
                for step, pill in pills.items():
                    box = pill.box()
                    pieces = list(zip(paths[step].points, paths[step].points[1:]))
                    on = [piece for piece in pieces if
                          (piece[0][1] == piece[1][1] == pill.y and not pill.turned
                           and min(piece[0][0], piece[1][0]) < box.left and box.right < max(piece[0][0], piece[1][0])) or
                          (piece[0][0] == piece[1][0] == pill.x and pill.turned
                           and min(piece[0][1], piece[1][1]) < box.top and box.bottom < max(piece[0][1], piece[1][1]))]
                    # P2124 (#3006): on one-pass pill 7 of the xiao sheet lies off bp by the wider pass, up to nine pitches (FAR) from its wire
                    reach = wire_pills.PillLayout.FAR + 2 if (fixture, step) in (("button-light-xiao", 7), ("button-light-xiao", 9)) else 6
                    beside = [piece for piece in pieces if boxes_meet(
                        (box.left, box.top, box.right, box.bottom), (min(piece[0][0], piece[1][0]), min(piece[0][1], piece[1][1]),
                                                                     max(piece[0][0], piece[1][0]), max(piece[0][1], piece[1][1])), reach)]
                    self.assertEqual((pill.free, bool(on or beside)), (True, True), (step, pill))

    def test_no_pill_and_no_caption_of_the_half_board_meets_a_number(self):
        # P1892: the half board's numbers sit inside its body, out of the wire obstacles, and a pill and a caption keep clear
        with in_store():
            made = breadboard_scene.BreadboardSceneMaker().make(sheet._plan_layout(sheet._read_build(XIAO / "requirements.json")))
        numbers = made.marks.number_boxes()
        self.assertEqual(len(numbers), 14)
        placed = [("pill", one.jumper.step, one.pill.box()) for one in made.jumpers] + [("caption", part.part.id, part.caption.box()) for part in made.parts]
        self.assertEqual([(kind, name) for kind, name, box in placed for number in numbers
                          if boxes_meet((box.left, box.top, box.right, box.bottom), tuple(number), 0)], [])


def affine(transform):
    """The matrix (a, b, c, d, e, f) of an SVG transform list: translate, rotate about a point, scale and matrix."""
    matrix = (1, 0, 0, 1, 0, 0)
    for name, numbers in re.findall(r"(\w+)\(([^)]*)\)", transform or ""):
        n = [float(one) for one in re.findall(r"-?[\d.]+(?:e-?\d+)?", numbers)]
        if name == "translate":
            step = (1, 0, 0, 1, n[0], n[1] if len(n) > 1 else 0)
        elif name == "scale":
            step = (n[0], 0, 0, n[1] if len(n) > 1 else n[0], 0, 0)
        elif name == "matrix":
            step = tuple(n)
        else:
            cos, sin = math.cos(math.radians(n[0])), math.sin(math.radians(n[0]))
            cx, cy = (n[1], n[2]) if len(n) > 1 else (0, 0)
            step = (cos, sin, -sin, cos, cx - cos * cx + sin * cy, cy - sin * cx - cos * cy)
        matrix = compose(matrix, step)
    return matrix


def compose(one, other):
    """The matrix that applies `other`, then `one`."""
    a, b, c, d, e, f = one
    p, q, r, s, t, u = other
    return (a * p + c * q, b * p + d * q, a * r + c * s, b * r + d * s, a * t + c * u + e, b * t + d * u + f)


TEXT = "{http://www.w3.org/2000/svg}text"


def sheet_texts(root):
    """(text element, the matrix that puts it on the sheet) of every text: its ancestors' transforms and its own."""
    found = []

    def walk(element, matrix):
        matrix = compose(matrix, affine(element.get("transform")))
        if element.tag == "{http://www.w3.org/2000/svg}text":
            found.append((element, matrix))
        for child in element:
            walk(child, matrix)

    walk(root, (1, 0, 0, 1, 0, 0))
    return found


def turn_of(matrix):
    """The turn of a matrix on the sheet, in degrees from 0 to 360."""
    return round(math.degrees(math.atan2(matrix[1], matrix[0]))) % 360


def text_box(text, matrix):
    """(left, top, right, bottom) of a text on the sheet: 0.6 of its size wide a character, from 0.75 of its size above
    its baseline to 0.25 below, by its anchor, turned by its matrix."""
    x, y, size = float(text.get("x")), float(text.get("y")), float(text.get("font-size"))
    width = 0.6 * size * len(text.text)
    left = x - {"middle": width / 2, "end": width}.get(text.get("text-anchor"), 0)
    corners = [(matrix[0] * px + matrix[2] * py + matrix[4], matrix[1] * px + matrix[3] * py + matrix[5])
               for px in (left, left + width) for py in (y - 0.75 * size, y + 0.25 * size)]
    return (min(px for px, _ in corners), min(py for _, py in corners), max(px for px, _ in corners),
            max(py for _, py in corners))


def caption_box(text):
    """(left, top, right, bottom) of a caption: 0.55 of its size wide a character plus half its size (Chrome draws the
    fixtures' names 0.50 to 0.54), from 0.75 of its size above its baseline to 0.25 below."""
    x, y, size = float(text.get("x")), float(text.get("y")), float(text.get("font-size"))
    return x, y - 0.75 * size, x + (0.55 * len(text.text) + 0.5) * size, y + 0.25 * size


def captions(root):
    """{words: text element} of each part's caption."""
    return {text.text: text for text in root.findall("svg:text[@class='caption']", NS)}


def pad_labels(root):
    """(text element, its matrix on the sheet) of each pad label of every part drawn from its record."""
    labels = {id(text) for group in root.iter("{http://www.w3.org/2000/svg}g") if group.get("class") == "pad-labels"
              for text in group.findall("svg:text", NS)}
    return [(text, matrix) for text, matrix in sheet_texts(root) if id(text) in labels]


class TheLabelsTest(unittest.TestCase):
    """P953 PR 4b: a pad's label says the steps' word for it, every turned text reads bottom to top, and each part has one
    caption outside its body with its human name, where no wire runs."""

    @classmethod
    def setUpClass(cls):
        cls.drawn = {fixture: fixture_svg(fixture) for fixture in PILL_FIXTURES}
        cls.pictures = dict(golden_svgs(), **{fixture: text for fixture, (text, _) in cls.drawn.items()})
        cls.walk = ElementTree.fromstring(cls.drawn["walk-c6"][0])

    def test_a_ground_pad_reads_gnd_and_an_nc_pad_reads_nc_muted(self):
        # the steps' function: the C6's GND1 and GND2 are "board GND" in the walk's sheet, its NC1 to NC5 no end at all
        self.assertEqual([wiring_steps.pad_word(pad) for pad in ("GND1", "GND2", "GND", "NC5", "NC12", "ENC1", "D3")],
                         ["GND", "GND", "GND", "NC", "NC", "ENC1", "D3"])
        board = [text for text, _ in pad_labels(self.walk) if text.text not in
                 ("VCC", "SDI", "SCLK", "CS", "D/C", "Reset", "Busy")]  # the e-paper's own, but its GND
        words = [text.text for text in board]
        self.assertEqual((len(words), words.count("GND"), words.count("NC")), (33, 3, 5))  # the C6's 32 and the e-paper's GND
        self.assertEqual({text.get("fill") for text in board if text.text == "NC"}, {"#8d969c"})
        for name, text in self.pictures.items():
            with self.subTest(name):
                self.assertEqual([one.text for one, _ in pad_labels(ElementTree.fromstring(text))
                                  if re.fullmatch(r"(GND|NC)\d+", one.text)], [])

    def test_3v3_2_stays_as_the_steps_say_it(self):
        golden = (ROOT / "tests" / "golden-breadboard" / "breadboard-ok-c6.txt").read_text()
        self.assertIn("4. Run a jumper from board 3V3_2 to the 3V3 rail.", golden)
        words = [text.text for text, _ in pad_labels(self.walk)]
        self.assertEqual((words.count("3V3_2"), words.count("3V3")), (1, 1))

    def test_a_used_pad_reads_bold_yellow_and_the_others_dim_each_with_a_dark_outline(self):
        # read from the walk's sheet: the board's ends are 3V3, 3V3_2, D3, D7, D11, GND, MISO, MOSI and SCK (P2111: the walk built again); every e-paper pad
        labels = [text for text, _ in pad_labels(self.walk)]
        used = sorted(text.text for text in labels if text.get("fill") == "#ffd34d")
        self.assertEqual(used, sorted(["3V3", "3V3_2", "D3", "D7", "D11", "GND", "MISO", "MOSI", "SCK", "VCC", "GND", "SDI",
                                       "SCLK", "CS", "D/C", "Reset", "Busy"]))
        for text in labels:
            with self.subTest(text.text):
                bold = text.get("fill") == "#ffd34d"
                self.assertEqual((text.get("font-size"), text.get("font-weight")), ("5.2", "700") if bold else ("5", None))
                self.assertIn(text.get("fill"), ("#ffd34d", "#b8c2ca", "#8d969c"))
                self.assertEqual((text.get("stroke"), text.get("stroke-width"), text.get("paint-order")),
                                 ("#121820", "1.3", "stroke"))

    def test_every_turned_text_reads_bottom_to_top(self):
        # replaces the record board's check that no word reads upside down: one way only, 0 or -90 on the sheet, for
        # the pad labels, the pills, the parts' own pictures and the board's marks
        turned = 0
        for name, text in self.pictures.items():
            with self.subTest(name):
                root = ElementTree.fromstring(text)
                # P1719: the silkscreen inside a kept picture is the real board's, and a board turned USB-C right reads top to
                # bottom: it cannot obey the rule, so the picture's own group (a part's child with a scale) is left out
                inside = {id(one) for group in root.iter("{http://www.w3.org/2000/svg}g") if "class" in group.attrib
                          and group.get("class") == "part" for child in group
                          if "scale(" in (child.get("transform") or "") for one in child.iter(TEXT)}
                for element, matrix in sheet_texts(root):
                    if id(element) in inside:
                        continue
                    self.assertIn(turn_of(matrix), (0, 270), element.text)
                    turned += turn_of(matrix) == 270
        self.assertGreaterEqual(turned, 100)

    def test_no_wire_touches_a_label_or_a_caption(self):
        for name, text in self.pictures.items():
            with self.subTest(name):
                root = ElementTree.fromstring(text)
                boxes = [(one.text, text_box(one, matrix)) for one, matrix in pad_labels(root)] + [
                    (words, caption_box(one)) for words, one in captions(root).items()]
                self.assertGreaterEqual(len(boxes), 2)
                for under, color, _ in wires(root):
                    half = float(under.get("stroke-width")) / 2
                    for (x1, y1), (x2, y2) in segments(color):
                        piece = (min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))
                        self.assertEqual([words for words, box in boxes if boxes_meet(box, piece, half)], [],
                                         (x1, y1, x2, y2))

    def test_each_part_has_one_caption_outside_its_body_with_its_human_name(self):
        expected = {"walk-c6": ["DFRobot FireBeetle 2 ESP32-C6", "MH-ET LIVE 2.9 Inch E-paper Module"],
                    "button-light-xiao": ["Seeed Studio XIAO ESP32-C6", "6x6 mm tactile push button",
                                          "Kingbright L-7113ID 5 mm red LED", "R1"],
                    "button-light": ["DFRobot FireBeetle 2 ESP32-S3", "6x6 mm tactile push button",
                                     "Kingbright L-7113ID 5 mm red LED", "R1"],
                    "epaper": ["DFRobot FireBeetle 2 ESP32-S3", "MH-ET LIVE 2.9 Inch E-paper Module"]}
        for fixture, (text, layout) in self.drawn.items():
            with self.subTest(fixture):
                root = ElementTree.fromstring(text)
                found = captions(root)
                self.assertEqual(len(root.findall("svg:text[@class='caption']", NS)), len(layout.parts))
                self.assertEqual(sorted(found), sorted(expected[fixture]))
                self.assertEqual({one.get("opacity") for one in root.findall("svg:text[@class='caption']", NS)}, {"0"})  # hidden until a viewer shows it
                bodies = [BodyBox.of(part, layout.geometry.part(part.type)) for part in layout.parts]
                for words, caption in found.items():
                    self.assertFalse([body for body in bodies if boxes_meet(caption_box(caption), body)], words)
                    self.assertEqual((caption.get("font-size"), caption.get("font-weight")), ("7", "600"))
                    if words != "R1":
                        self.assertEqual(caption.get("fill"), "#20262b")
                for words in ("board", "Epaper2in9BwrMhEtLive", "firebeetle2-esp32c6", "epaper-2in9-bwr-mh-et-live"):
                    self.assertNotIn(">%s<" % words, text)

    def test_the_walk_s_board_caption_sits_at_its_body_s_left_edge_inside_the_canvas(self):
        # the review of PR #1379: slid right along the board it sat under pill 12 and read as that pill's words
        _, layout = self.drawn["walk-c6"]
        board = next(part for part in layout.parts if part.id == wiring_steps.THE_BOARD)
        body = BodyBox.of(board, layout.geometry.part(board.type))
        caption = captions(self.walk)["DFRobot FireBeetle 2 ESP32-C6"]
        self.assertAlmostEqual(float(caption.get("x")), body.left, places=2)
        self.assertLessEqual(caption_box(caption)[3], body.top)
        left, top = (float(n) for n in self.walk.get("viewBox").split()[:2])
        self.assertGreater(caption_box(caption)[1], top)
        self.assertGreaterEqual(caption_box(caption)[0], left)

    def test_a_part_with_no_name_is_captioned_by_its_id_muted(self):
        self.assertEqual(captions(ElementTree.fromstring(self.drawn["button-light-xiao"][0]))["R1"].get("fill"), "#6b7176")

        def part(record):
            return drawing.PlacedPart("LedRed5mm", "wokwi-led", {}, 0, 0, 0, {}, record)

        self.assertEqual([part_captions.PartCaption.words(part(record)) for record in (
            {"id": "led-x", "name": "Maker LED, red, 5 mm"}, {"id": "led-x", "name": ""}, {"id": "led-x"}, None, {"name": 7})],
            [("Maker LED", True), ("led-x", False), ("led-x", False), ("LedRed5mm", False), ("LedRed5mm", False)])


class TheNoteTest(unittest.TestCase):
    """P953 PR 4b: the note under the picture, one line per part with its human name and no record id."""

    def test_one_line_per_part_with_its_human_name_and_no_record_id(self):
        lines = {}
        for fixture in ("walk-c6", "button-light"):
            root = ElementTree.fromstring(fixture_svg(fixture)[0])
            notes = root.findall("svg:text[@class='note']", NS)
            self.assertEqual({(note.get("font-size"), note.get("fill")) for note in notes}, {("6", "#6b7176")})
            lines[fixture] = [note.text for note in notes]
        self.assertEqual(lines, {
            "walk-c6": ["DFRobot FireBeetle 2 ESP32-C6: pads, row side and USB end not verified.",
                        "MH-ET LIVE 2.9 Inch E-paper Module: pads and header side not verified. MH-ET LIVE 2.9 Inch E-paper Module: no top view "
                        "(pictures.breadboard-top: parts.py --keep-picture FILE --part",
                        "epaper-2in9-bwr-mh-et-live --made-by WORD --likeness near --credit LINE --project .)",  # wraps at the sheet's width (L1); P1719: the command that runs; P2111: the walk built again, so it wraps one word later
                        "wires 12 and 13 bend more than 4 times to go around the parts and are drawn dashed"],
            "button-light": ["DFRobot FireBeetle 2 ESP32-S3: pads, USB end and the pads in a dashed ring not verified."]})

    def test_a_long_note_line_wraps_inside_the_sheet_and_says_the_part_by_its_shown_name(self):
        # P1450 L4, the look check: the XIAO's line ran past the right edge; it starts with the caption's name, not the record id
        text, layout = fixture_svg("button-light-xiao")
        root = ElementTree.fromstring(text)
        notes = [note.text for note in root.findall("svg:text[@class='note']", NS)]
        self.assertGreater(len(notes), 1)
        self.assertTrue(notes[0].startswith("Seeed Studio XIAO ESP32-C6: no top view ("), notes[0])
        left, _, width, _ = [float(number) for number in root.get("viewBox").split()]
        for note in root.findall("svg:text[@class='note']", NS):
            self.assertLessEqual(len(note.text) * 0.55 * float(note.get("font-size")), width, note.text)

    def test_a_part_names_its_id_only_when_its_record_has_no_name(self):
        # the review of PR #1379: the note follows the caption's rule, so a record id shows only where no name is
        class Geometry:
            def part(self, part_type):
                return {"notes": [{"words": "pads"}, {"words": "header side"}]}

        parts = [drawing.PlacedPart(part_id, "spark-module-x", {}, 0, 0, 0, {}, record) for part_id, record in (
            ("Named", {"id": "named-module", "name": "Maker Module, rev 2"}), ("Nameless", {"id": "nameless-module"}),
            ("NoRecord", None))]
        layout = drawing.BreadboardLayout(None, parts, [], Geometry())
        pictures = {part.id: part_pictures.Picture("", (0, 0, 1, 1), "") for part in parts}
        self.assertEqual([part_captions.PartNotes.line(part, layout.geometry.part(part.type), pictures[part.id])
                          for part in layout.parts], [
            "Maker Module: pads and header side not verified.", "nameless-module: pads and header side not verified.",
            "NoRecord: pads and header side not verified."])


def contrast(one, other):
    """The WCAG contrast ratio of two #rrggbb colours."""
    def luminance(color):
        channels = [int(color[index:index + 2], 16) / 255 for index in (1, 3, 5)]
        linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]
    high, low = sorted((luminance(one), luminance(other)), reverse=True)
    return (high + 0.05) / (low + 0.05)


class TheWirePaletteTest(unittest.TestCase):
    """P953 PR 4a: the wires in the visual spec's palette (data/breadboards.json's palette.wires), the sheet's words
    unchanged, and the wire's sizes of the old page at spark's pitch."""

    @classmethod
    def setUpClass(cls):
        cls.text, cls.layout = fixture_svg("walk-c6")
        cls.root = ElementTree.fromstring(cls.text)

    def test_each_word_draws_its_hex(self):
        self.assertEqual(svg_diagram.BoardPalette.load().colors["wires"], WIRE_HEX)
        words = wiring_steps.JumperColors().of({jumper.step: jumper.role for jumper in self.layout.jumpers})
        drawn = {int(group.get("data-step")): group.findall("svg:path", NS)[1].get("stroke")
                 for group in self.root.findall(".//svg:g[@class='wire']", NS)}
        self.assertEqual(drawn, {step: WIRE_HEX[word] for step, word in words.items()})
        self.assertEqual(len(set(drawn.values())), 8)  # red, black and the six signals

    def test_the_sixth_signal_keeps_its_word_cyan_on_the_sheet_and_draws_0b7fa8(self):
        # revision 8: no rename to teal; the sheet's word names the wire in hand, the picture draws it darker. The walk's
        # golden sheet holds both: its colour line, then its picture
        golden = (ROOT / "tests" / "golden-breadboard" / "breadboard-ok-c6.txt").read_text()
        self.assertIn("12 magenta, 13 cyan.", golden)
        root = ElementTree.fromstring(golden_svgs()["breadboard-ok-c6.txt"])
        group = next(one for one in root.findall(".//svg:g[@class='wire']", NS) if one.get("data-step") == "13")
        self.assertEqual(group.findall("svg:path", NS)[1].get("stroke"), "#0b7fa8")
        self.assertNotIn('"cyan"', golden_svgs()["breadboard-ok-c6.txt"])

    def test_every_wire_colour_has_4_5_to_1_on_white_and_3_to_1_on_the_board(self):
        # 4.5:1 (WCAG 1.4.3): a pill's white words on the wire's colour, its number in that colour on the white disc;
        # 3:1 (WCAG 1.4.11): the wire on the board's body
        palette = svg_diagram.BoardPalette.load().colors
        for word, color in palette["wires"].items():
            with self.subTest(word):
                self.assertGreaterEqual(contrast(color, "#ffffff"), 4.5)
                self.assertGreaterEqual(contrast(color, palette["board"]), 3.0)

    def test_the_wire_is_2_2_on_a_4_white_under_stroke_and_its_end_dot_3_with_a_0_8_ring(self):
        for group in self.root.findall(".//svg:g[@class='wire']", NS):
            under, color = group.findall("svg:path", NS)[:2]
            self.assertEqual((float(under.get("stroke-width")), float(color.get("stroke-width"))), (4.0, 2.2))
            for dot in group.findall("svg:circle", NS):
                self.assertEqual((float(dot.get("r")), dot.get("stroke"), float(dot.get("stroke-width"))), (3.0, "#ffffff", 0.8))


class TheJumperLanesTest(unittest.TestCase):
    """P947: one lane per jumper, so no two jumpers share a drawn line (P953: no two pills touch, ThePillsTest), on the walk's
    e-paper sheet and on every golden sheet with a picture."""

    @classmethod
    def setUpClass(cls):
        text, cls.layout = epaper_svg()
        cls.pictures = dict(golden_svgs(), epaper=text)

    def test_every_golden_sheet_with_a_picture_is_read(self):
        # P1237 L3: the tenth golden, button-light with one kept layout edit, has a picture too
        self.assertEqual(sorted(self.pictures), ["breadboard-ok-c6.txt", "breadboard-ok-firebeetle-edit.txt",
                                                 "breadboard-ok-firebeetle.txt", "breadboard-ok-module.txt",
                                                 "breadboard-ok-rebuild.txt", "breadboard-ok-xiao-library.txt", "breadboard-ok-xiao.txt",
                                                 "epaper"])

    def test_no_two_jumpers_share_a_drawn_line(self):
        for name, text in self.pictures.items():
            with self.subTest(name):
                drawn = [color for _, color, _ in wires(ElementTree.fromstring(text))]
                self.assertGreaterEqual(len(drawn), 2)
                self.assertEqual(shared_lines(drawn), [])

    def test_each_run_lies_at_least_half_a_pitch_off_every_row_of_holes(self):
        rows = sorted({hole.y for hole in self.layout.geometry.surface.terminal})
        half = self.layout.geometry.surface.pitch / 2
        for (_, color, _) in wires(ElementTree.fromstring(self.pictures["epaper"])):
            runs = [y1 for (x1, y1), (x2, y2) in segments(color) if y1 == y2 and x1 != x2]
            for y in runs:
                self.assertGreaterEqual(min(abs(y - row) for row in rows), half - 0.01, y)

    def test_the_e_paper_s_eight_runs_take_eight_lines(self):
        # P953: the picture's wires go around the parts on tracks (tests/test_wire_routing.py); the lanes stay a Strategy
        lines = wire_routing.LaneJumperRouter().lines(self.layout.jumpers, self.layout.geometry.surface.pitch)
        self.assertEqual(len(set(lines.values())), 8)

    def test_overlapping_spans_take_lines_one_pitch_apart_toward_their_first_end_the_shorter_first(self):
        def hole(column, y):
            return drawing.Hole("%d" % column, 10 * column, y, "%d" % column, column)
        long_up = drawing.Jumper(hole(1, 150), hole(9, 50), 4)
        short_up = drawing.Jumper(hole(3, 150), hole(6, 50), 5)
        down = drawing.Jumper(hole(4, 50), hole(7, 150), 6)
        lines = wire_routing.LaneJumperRouter().lines([long_up, short_up, down], 10)
        self.assertEqual(lines, {5: 55, 4: 65, 6: 145})

    def test_spans_more_than_a_pitch_apart_share_a_line(self):
        def hole(column, y):
            return drawing.Hole("%d" % column, 10 * column, y, "%d" % column, column)
        lines = wire_routing.LaneJumperRouter().lines([drawing.Jumper(hole(1, 150), hole(3, 50), 1),
                                                 drawing.Jumper(hole(5, 150), hole(7, 50), 2)], 10)
        self.assertEqual(lines, {1: 55, 2: 55})

    def test_two_legs_never_share_a_column(self):
        # The review: jumpers 1a to 5j and 1j to 8a both have a leg in column 1; the second runs past the first one's end.
        def hole(column, y):
            return drawing.Hole("%d" % column, 10 * column, y, "%d" % column, column)
        jumpers = [drawing.Jumper(hole(1, 50), hole(5, 150), 1), drawing.Jumper(hole(1, 150), hole(8, 50), 2)]
        lines = wire_routing.LaneJumperRouter().lines(jumpers, 10)
        legs = [sorted((50, lines[1])), sorted((150, lines[2]))]
        self.assertLessEqual(min(legs[0][1], legs[1][1]) - max(legs[0][0], legs[1][0]), 0, lines)
        self.assertEqual(lines, {1: 145, 2: 155})

    def test_spans_less_than_a_pitch_apart_take_two_lines(self):
        def hole(column, y):
            return drawing.Hole("%d" % column, 10 * column, y, "%d" % column, column)
        lines = wire_routing.LaneJumperRouter().lines([drawing.Jumper(hole(1, 150), hole(3, 50), 1),
                                                 drawing.Jumper(hole(4, 150), hole(6, 50), 2)], 10)
        self.assertEqual(lines, {1: 55, 2: 65})


class TheKeysTest(unittest.TestCase):
    """P949: a player finds each jumper by its step and each part by its id, as data attributes, never as an id."""

    @classmethod
    def setUpClass(cls):
        cls.drawn = {"xiao": xiao_svg(), "epaper": epaper_svg()}

    def test_each_jumper_is_one_group_keyed_by_its_step_once(self):
        for name, (text, layout) in self.drawn.items():
            with self.subTest(name):
                groups = ElementTree.fromstring(text).findall(".//*[@data-step]")
                self.assertEqual(sorted(int(group.get("data-step")) for group in groups),
                                 sorted(jumper.step for jumper in layout.jumpers))
                self.assertGreaterEqual(len(groups), 2)
                jumpers = {jumper.step: jumper for jumper in layout.jumpers}
                for group in groups:
                    jumper = jumpers[int(group.get("data-step"))]
                    color = group.findall("svg:path", NS)[1]
                    self.assertEqual((segments(color)[0][0], segments(color)[-1][1]),
                                     ((round(jumper.one.x, 3), round(jumper.one.y, 3)),
                                      (round(jumper.other.x, 3), round(jumper.other.y, 3))))

    def test_each_part_is_one_group_keyed_by_its_id_once(self):
        for name, (text, layout) in self.drawn.items():
            with self.subTest(name):
                groups = ElementTree.fromstring(text).findall(".//svg:g[@class='part'][@data-part]", NS)
                self.assertEqual(sorted(group.get("data-part") for group in groups),
                                 sorted(part.id for part in layout.parts))
                self.assertGreaterEqual(len(groups), 2)
        board = [group for group in ElementTree.fromstring(self.drawn["xiao"][0]).findall(".//svg:g[@class='part'][@data-part]", NS)
                 if group.get("data-part") == wiring_steps.THE_BOARD]
        self.assertEqual(len(board), 1)
        self.assertIn("rotate(270 34 44)", board[0].get("transform"))

    def test_a_part_s_caption_pad_labels_and_pin_dots_carry_its_key(self):
        # P1404: drawn after the wires, so keyed one by one, not in one group per part
        keyed_labels = 0
        for name, (text, layout) in dict(self.drawn, record=record_svg()).items():
            with self.subTest(name):
                root = ElementTree.fromstring(text)
                ids = sorted(part.id for part in layout.parts)
                captions = root.findall(".//svg:text[@class='caption']", NS)
                self.assertEqual(sorted(caption.get("data-part") for caption in captions), ids)
                labels = root.findall(".//svg:g[@class='pad-labels']", NS)
                self.assertEqual(sorted(group.get("data-part") for group in labels),
                                 sorted(part.part.id for part in breadboard_scene.BreadboardSceneMaker().make(layout).parts
                                         if part.labels))
                keyed_labels += len(labels)
                dots = root.findall(".//svg:circle[@data-pad]", NS)
                self.assertEqual(sorted(dot.get("data-part") for dot in dots),
                                 sorted(part.id for part in layout.parts for _pin in part.holes))
                # P1464: each dot also holds its pin, so a player shows it from its pin's step
                self.assertEqual(sorted((dot.get("data-part"), dot.get("data-pin")) for dot in dots),
                                 sorted((part.id, part.name_of(pin)) for part in layout.parts for pin in part.holes))
        self.assertGreaterEqual(keyed_labels, 1)

    def test_no_key_is_an_id(self):
        for name, (text, _layout) in self.drawn.items():
            with self.subTest(name):
                self.assertNotIn(" id=", text)


def pad_states(text, layout):
    """{(part id, pin): the data-pad of the dot drawn on its hole}."""
    dots = {(float(dot.get("cx")), float(dot.get("cy"))): dot.get("data-pad")
            for dot in ElementTree.fromstring(text).iter("{http://www.w3.org/2000/svg}circle") if dot.get("data-pad")}
    return {(part.id, pin): dots.get((round(hole.x, 3), round(hole.y, 3)))
            for part in layout.parts for pin, hole in part.holes.items()}


class ThePadStatesTest(unittest.TestCase):
    """P949: the dot on each pin says whether its row joins a wire or another part (in use) or nothing (free)."""

    def test_a_pin_is_used_when_its_row_joins_a_jumper_or_another_part_and_free_otherwise(self):
        text, layout = xiao_svg()
        # read from the fixture's steps: jumpers 5 to 8 end on D8, D10, GND, the button's 1.l and 2.l, the LED's C and R1's
        # 1; the LED's A shares its row with R1's 2
        used = {("board", "D8"), ("board", "D10"), ("board", "GND"), ("TactileButton", "1.l"), ("TactileButton", "2.l"),
                ("LedRed5mm", "A"), ("LedRed5mm", "C"), ("R1", "1"), ("R1", "2")}
        states = pad_states(text, layout)
        self.assertEqual(len(states), 22)
        self.assertEqual({pin for pin, state in states.items() if state == "used"}, used)
        self.assertEqual({pin for pin, state in states.items() if state == "free"}, set(states) - used)
        fills = {dot.get("data-pad"): dot.get("fill") for dot in ElementTree.fromstring(text).iter(
            "{http://www.w3.org/2000/svg}circle") if dot.get("data-pad")}
        self.assertEqual(fills, {"used": "#ffd34d", "free": "#c9a24b"})

    def test_no_pin_is_drawn_held(self):
        # held needs the board record's onboard roles, which the breadboard does not read yet (P950)
        for name, (text, layout) in {"xiao": xiao_svg(), "epaper": epaper_svg(), "record": record_svg()}.items():
            with self.subTest(name):
                states = pad_states(text, layout)
                self.assertGreaterEqual(len(states), 10)
                self.assertEqual(set(states.values()), {"used", "free"})
                self.assertNotIn("#5bc0eb", text)


class TheSheetShowsItTest(unittest.TestCase):
    def test_the_sheet_s_picture_is_the_file_written_beside_it(self):
        project = Path(tempfile.mkdtemp()) / "xiao"
        shutil.copytree(XIAO, project)
        with in_store():
            sheet.write(project / "requirements.json", project / "breadboard.md")
        link = re.search(r"!\[[^\]]*\]\(([^)]+)\)", (project / "breadboard.md").read_text()).group(1)
        self.assertTrue((project / link).is_file())

    def test_a_sheet_with_no_drawing_shows_no_picture(self):
        project = Path(tempfile.mkdtemp()) / "motor"
        shutil.copytree(MOTOR, project)
        (project / "breadboard.svg").write_text("<svg/>")
        with in_store():
            sheet.write(project / "requirements.json", project / "breadboard.md")
        self.assertNotIn("![", (project / "breadboard.md").read_text())
        self.assertIn("breadboard.json and breadboard.svg not written: ", (project / "breadboard.md").read_text())
        self.assertFalse((project / "breadboard.svg").exists())


class TheViewBoxTest(unittest.TestCase):
    """P1237 (F2): `view_box(scene)` is the picture's viewBox, public for show-layout's `--svg`, and it counts the note's
    lines under the board itself."""

    def test_the_view_box_is_the_svg_s_view_box_on_a_scene_with_notes(self):
        from test_breadboard_scene import walk_scene
        scene = walk_scene()
        self.assertTrue(scene.notes())
        diagram = svg_diagram.SvgBreadboardDiagram()
        drawn = [float(number) for number in ElementTree.fromstring(diagram.text(scene)).get("viewBox").split()]
        self.assertEqual([float(number) for number in diagram.view_box(scene)], drawn)


class TheResistorIsDrawnAtTrueScaleTest(unittest.TestCase):
    """P1467 F1 #2093: button-light-xiao as the build draws it (the real chain, an empty store): R1 is spark's drawing of a
    330 ohm resistor of its family, 96 px to the inch, each lead on its hole; the other parts keep their pictures."""

    @classmethod
    def setUpClass(cls):
        text, cls.layout = fixture_svg("button-light-xiao")
        cls.root = ElementTree.fromstring(text)
        cls.group = next(group for group in cls.root.findall("svg:g", NS) if group.get("data-part") == "R1" and group.get("class") == "part")
        cls.inner = next(child for child in cls.group if child.tag == "{%s}g" % NS["svg"])

    def test_r1_is_placed_by_its_pins_at_3_78_px_per_mm_and_the_board_is_not(self):
        self.assertTrue(self.inner.get("transform").startswith("translate("), self.inner.get("transform"))
        self.assertIn("scale(3.78 3.78)", self.inner.get("transform"))
        others = [group for group in self.root.findall("svg:g", NS)
                  if group.get("class") == "part" and group.get("data-part") not in ("R1", "LedRed5mm", "TactileButton")]
        self.assertEqual([group.get("data-part") for group in others], ["board"])
        for group in others:
            self.assertEqual([child.tag.rsplit("}", 1)[-1] for child in group], ["rect", "text"], group.get("data-part"))  # the no top view mark: no picture at all

    def test_its_markup_is_what_the_family_maker_gives_for_330(self):
        from spark.breadboard import picture_makers
        made = picture_makers.FamilyPictureMaker().make(picture_makers.PictureRequest(
            None, "breadboard-top", None, {"value": "330"}, picture_makers.FamilyChoice(picture_makers.FamilyPictureMaker.RESISTOR_FAMILY, {"ohms": "330"}, assumed=True)))
        fills = [element.get("fill") for element in self.inner.iter("{%s}rect" % NS["svg"])]
        self.assertEqual(fills, ["#d6c094", "#ff6600", "#ff6600", "#993300", "#ffcc99"])
        expected = [element.get("fill") for element in ElementTree.fromstring("<g xmlns='http://www.w3.org/2000/svg'>%s</g>" % made.markup)
                    .iter("{%s}rect" % NS["svg"])]
        self.assertEqual(fills, expected)

    def test_each_pin_lands_within_a_millimetre_of_its_pin_dot_and_the_leads_are_six_holes_apart(self):
        from test_picture_transform import on_the_sheet
        shape = part_shape_of_family()
        move = re.match(r"translate\(([-\d.]+) ([-\d.]+)\) rotate\(([-\d.]+) ([-\d.]+) ([-\d.]+)\)", self.group.get("transform"))
        left, top, turn, cx, cy = (float(number) for number in move.groups())
        part = placed_part("x", left=left, top=top, rotate=int(turn))
        dots = {dot.get("data-pin"): (float(dot.get("cx")), float(dot.get("cy"))) for dot in self.root.iter("{%s}circle" % NS["svg"])
                if dot.get("data-part") == "R1"}
        self.assertEqual(set(dots), {"1", "2"})
        for name, (x, y) in shape.pins.items():
            landed = on_the_sheet(self.inner.get("transform"), part, x, y, (cx, cy))
            self.assertLess(math.hypot(landed[0] - dots[name][0], landed[1] - dots[name][1]) / (96 / 25.4), 1.0, name)
        self.assertAlmostEqual(math.hypot(dots["1"][0] - dots["2"][0], dots["1"][1] - dots["2"][1]) / (96 / 25.4), 15.24, delta=0.1)

    def test_its_title_says_330_ohm(self):
        self.assertIn("330 ohm", self.group.findtext(".//svg:title", namespaces=NS))


class TheLedIsDrawnAtTrueScaleTest(unittest.TestCase):
    """P1467 F2 #2093: button-light-xiao as the build draws it: the LED is spark's drawing of the 5 mm LED of its record's
    family (flange with its flat, a lens with a radial gradient), 96 px to the inch, each lead on its hole."""

    @classmethod
    def setUpClass(cls):
        text, cls.layout = fixture_svg("button-light-xiao")
        cls.root = ElementTree.fromstring(text)
        cls.group = next(group for group in cls.root.findall("svg:g", NS) if group.get("data-part") == "LedRed5mm" and group.get("class") == "part")
        cls.inner = next(child for child in cls.group if child.tag == "{%s}g" % NS["svg"])

    def test_the_led_is_placed_by_its_pins_at_3_78_px_per_mm(self):
        self.assertIn("scale(3.78 3.78)", self.inner.get("transform"))

    def test_its_markup_is_the_family_makers_with_the_lens_filled_by_its_drawn_gradient(self):
        from spark.breadboard import picture_makers
        record = {"id": "led-red-5mm", "family": {"id": "led-round-5mm", "parameters": {"lens_color": "red"}}}
        made = picture_makers.FamilyPictureMaker().make(picture_makers.PictureRequest(record, "breadboard-top", None, None))
        expected = ElementTree.fromstring("<g xmlns='http://www.w3.org/2000/svg'>%s</g>" % made.markup)

        def shapes(root):
            return [(e.tag, e.get("r"), e.get("d"), e.get("x")) for e in root.iter()
                    if e.tag.rsplit("}", 1)[-1] in ("circle", "path", "rect", "ellipse")]

        self.assertEqual(shapes(self.inner), shapes(expected))
        lens = next(self.inner.iter("{%s}circle" % NS["svg"]))
        self.assertRegex(lens.get("fill"), r"^url\(#picture-[0-9a-f]{12}-lens\)$")

    def test_the_root_holds_one_defs_as_its_first_child_with_one_lens_gradient(self):
        defs = [child for child in self.root if child.tag == "{%s}defs" % NS["svg"]]
        self.assertEqual(len(defs), 1)
        self.assertIs(self.root[0], defs[0])
        gradients = list(defs[0])
        self.assertEqual(len(gradients), 1)
        self.assertTrue(gradients[0].get("id").endswith("-lens"), gradients[0].get("id"))
        self.assertTrue(lens_fill_names(self.inner, gradients[0].get("id")))

    def test_pin_a_lands_within_a_millimetre_of_hole_17t_e_and_pin_c_of_18t_e(self):
        from test_picture_transform import on_the_sheet
        shape = part_shape_of_led()
        move = re.match(r"translate\(([-\d.]+) ([-\d.]+)\) rotate\(([-\d.]+) ([-\d.]+) ([-\d.]+)\)", self.group.get("transform"))
        left, top, turn, cx, cy = (float(number) for number in move.groups())
        part = placed_part("x", left=left, top=top, rotate=int(turn))
        dots = {dot.get("data-pin"): (float(dot.get("cx")), float(dot.get("cy"))) for dot in self.root.iter("{%s}circle" % NS["svg"])
                if dot.get("data-part") == "LedRed5mm"}
        self.assertEqual(set(dots), {"A", "K"})
        # The holes the planner chose, in px: A in 17t.e and K (the cathode, Wokwi's C) in 18t.e, which lies 9.6 px to its right.
        self.assertAlmostEqual(dots["K"][0] - dots["A"][0], 2.54 * 96 / 25.4, delta=0.5)
        self.assertGreater(dots["K"][0], dots["A"][0])
        for name, source in (("A", "A"), ("K", "K")):
            x, y = shape.pins[source]
            landed = on_the_sheet(self.inner.get("transform"), part, x, y, (cx, cy))
            self.assertLess(math.hypot(landed[0] - dots[name][0], landed[1] - dots[name][1]) / (96 / 25.4), 1.0, name)

    def test_its_title_names_the_kingbright_datasheet(self):
        self.assertIn("Kingbright L-7113ID", self.group.findtext(".//svg:title", namespaces=NS))


class TheButtonIsDrawnAtTrueScaleTest(unittest.TestCase):
    """P1467 F3 #2093: button-light-xiao as the build draws it: the button is spark's drawing of the 6 mm tactile button of its
    record's family (the Omron B3F-1000), 96 px to the inch. Its legs lie 0.63 mm off their holes, as a real one bends in."""

    @classmethod
    def setUpClass(cls):
        text, cls.layout = fixture_svg("button-light-xiao")
        cls.root = ElementTree.fromstring(text)
        cls.group = next(group for group in cls.root.findall("svg:g", NS) if group.get("data-part") == "TactileButton" and group.get("class") == "part")
        cls.inner = next(child for child in cls.group if child.tag == "{%s}g" % NS["svg"])

    def test_the_button_is_placed_by_its_pins_at_3_78_px_per_mm(self):
        self.assertIn("scale(3.78 3.78)", self.inner.get("transform"))

    def test_its_shapes_are_the_family_makers_for_its_record(self):
        from spark.breadboard import picture_makers
        record = {"id": "tactile-button", "family": {"id": "tactile-button-6mm", "parameters": {}}}
        made = picture_makers.FamilyPictureMaker().make(picture_makers.PictureRequest(record, "breadboard-top", None, None))
        expected = ElementTree.fromstring("<g xmlns='http://www.w3.org/2000/svg'>%s</g>" % made.markup)

        def shapes(root):
            return [(e.tag, e.get("r"), e.get("x"), e.get("y"), e.get("fill")) for e in root.iter()
                    if e.tag.rsplit("}", 1)[-1] in ("circle", "rect")]

        self.assertEqual(shapes(self.inner), shapes(expected))
        self.assertIn("#e9e2cf", [shape[4] for shape in shapes(self.inner)])

    def test_each_pin_lands_within_a_millimetre_of_its_dot_and_more_than_half_a_millimetre_from_it(self):
        from test_picture_transform import on_the_sheet
        from spark.breadboard import family_drawings
        from spark.sourcing import part_families
        shape = family_drawings.TactileButtonDrawing().svg(part_families.read_families()["tactile-button-6mm"], {})[1]
        move = re.match(r"translate\(([-\d.]+) ([-\d.]+)\) rotate\(([-\d.]+) ([-\d.]+) ([-\d.]+)\)", self.group.get("transform"))
        left, top, turn, cx, cy = (float(number) for number in move.groups())
        part = placed_part("x", left=left, top=top, rotate=int(turn))
        dots = {dot.get("data-pin"): (float(dot.get("cx")), float(dot.get("cy"))) for dot in self.root.iter("{%s}circle" % NS["svg"])
                if dot.get("data-part") == "TactileButton"}
        self.assertEqual(set(dots), {"A", "1.r", "B", "2.r"})
        for name, source in (("A", "4"), ("1.r", "3"), ("B", "2"), ("2.r", "1")):
            x, y = shape.pins[source]
            landed = on_the_sheet(self.inner.get("transform"), part, x, y, (cx, cy))
            away = math.hypot(landed[0] - dots[name][0], landed[1] - dots[name][1]) / (96 / 25.4)
            self.assertLess(away, 1.0, name)
            self.assertGreater(away, 0.5, name)

    def test_its_title_names_the_omron_datasheet(self):
        self.assertIn("Omron B3F-1000", self.group.findtext(".//svg:title", namespaces=NS))


def lens_fill_names(inner, gradient_id):
    """Whether a circle of `inner` is filled by the gradient `gradient_id`."""
    return any(element.get("fill") == "url(#%s)" % gradient_id for element in inner.iter("{%s}circle" % NS["svg"]))


def part_shape_of_led():
    """The frame the LED's drawing is made in."""
    from spark.breadboard import family_drawings
    from spark.sourcing import part_families
    return family_drawings.RoundLedDrawing().svg(part_families.read_families()["led-round-5mm"], {"lens_color": "red"})[1]


def part_shape_of_family():
    """The frame the resistor's drawing is made in."""
    from spark.breadboard import family_drawings
    from spark.sourcing import part_families
    return family_drawings.AxialResistorDrawing().svg(part_families.read_families()["resistor-axial-quarter-watt"], {"ohms": "330"})[1]


if __name__ == "__main__":
    unittest.main()
