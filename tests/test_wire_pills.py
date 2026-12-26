"""
The wire pills' places (P969, #1388): where each jumper's pill goes, made with no picture around it
(scripts/spark/breadboard/wire_pills.py).

    python3 -m unittest tests.test_wire_pills
"""

import collections
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from plug_towards_parts import setUpModule, tearDownModule  # noqa: E402,F401  the XIAO sheet these tests were written for
from spark.breadboard import board_marks, label_measure, part_captions, planned_layout, sheet, wire_pills, wire_routing  # noqa: E402
from spark.breadboard.spacing import BodyBox  # noqa: E402
from spark.layout.label_placer import Box  # noqa: E402
from test_breadboard_svg import NS, boxes_meet, caption_box, captions, pill_box, pill_of, segments, wires  # noqa: E402
from test_edit_layout import copied  # noqa: E402
from test_hole_and_step import edit_pin_a, shown  # noqa: E402

DATA = ROOT / "tests" / "data" / "breadboard"


def grown(one, other, by):
    """The box of the line from `one` to `other`, `by` px more on every side."""
    return BodyBox(min(one[0], other[0]) - by, min(one[1], other[1]) - by, max(one[0], other[0]) + by,
                   max(one[1], other[1]) + by)


class TheWirePillsTest(unittest.TestCase):
    def test_the_module_loads_with_no_picture_code(self):
        # the pills' places leave the SVG renderer: importing them loads no svg_diagram
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import spark.breadboard.wire_pills; "
                "print('spark.breadboard.svg_diagram' in sys.modules)")
        run = subprocess.run([sys.executable, "-c", code, str(ROOT / "scripts")], capture_output=True, text=True,
                             env={**os.environ, "SPARK_HOME": tempfile.mkdtemp()})
        self.assertEqual((run.stdout.strip(), run.returncode), ("False", 0), run.stderr)

    def test_the_wire_sizes_are_the_praised_pages_at_spark_s_pitch(self):
        self.assertEqual(tuple(wire_pills.WIRE_SIZES_PX), (4.0, 2.2, 3.0, 0.8))
        self.assertEqual(wire_pills.WIRE_SIZES_PX._fields, ("under_stroke", "stroke", "end_dot", "end_ring"))

    def test_the_wire_boxes_are_each_piece_grown_by_half_the_under_stroke_then_each_end_hole_by_its_dot(self):
        with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}):
            layout = sheet._plan_layout(sheet._read_build(DATA / "button-light-xiao" / "requirements.json"))
        bodies = [BodyBox.of(part, layout.geometry.part(part.type)) for part in layout.parts]
        marks = board_marks.BoardMarks(layout.geometry.surface, board_marks.BoardPalette.load().sizes,
                                       label_measure.PxLabelMeasure(7))
        paths = wire_routing.TrackJumperRouter().route(layout, marks.obstacles(bodies))
        pieces = [grown(a, b, 2.0) for path in paths.values() for a, b in zip(path.points, path.points[1:])
                  if a != b]
        dots = [grown((hole.x, hole.y), (hole.x, hole.y), 3.4) for jumper in layout.jumpers
                for hole in (jumper.one, jumper.other)]
        self.assertTrue(pieces and dots)
        self.assertEqual(wire_pills.wire_boxes(layout.jumpers, paths, {}), pieces + dots)


class TheLabelsStayOffOtherWiresTest(unittest.TestCase):
    """P1512 (#2151): after one move of the LED's pin A in a copy of button-light-xiao, no pill and no caption lies over
    a wire that is not its own, a pill lies near its own wire, and a pill with no clear place lies across."""

    #: The holes of the pin where, on origin/main 6e30bd7d, a pill covers another wire (9b.f to 19t.a) or a caption does (11t.a to 19t.b).
    PILLS = ("9b.f", "10b.f", "11b.f", "11b.i", "17t.c", "19t.a")
    CAPTIONS = ("11t.a", "17t.b", "19t.b")

    def covers(self, hole):
        project = copied("button-light-xiao")
        self.assertEqual(edit_pin_a(project, hole), 0, hole)
        root = ElementTree.fromstring(shown(project)["svg"])
        drawn, found = wires(root), []
        for group in root.findall("svg:g[@class='wire']", NS):
            box = pill_box(pill_of(group))
            for other, (under, color, _) in zip(root.findall("svg:g[@class='wire']", NS), drawn):
                if other is not group and any(boxes_meet(box, (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])),
                                                         float(under.get("stroke-width")) / 2) for a, b in segments(color)):
                    found.append(("pill", group.get("data-step"), other.get("data-step")))
        for words, caption in captions(root).items():
            for (under, color, _), group in zip(drawn, root.findall("svg:g[@class='wire']", NS)):
                if any(boxes_meet(caption_box(caption), (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])),
                                  float(under.get("stroke-width")) / 2) for a, b in segments(color)):
                    found.append(("caption", words, group.get("data-step")))
        return root, found

    def test_no_pill_and_no_caption_covers_another_wire_after_a_move(self):
        for hole in self.PILLS + self.CAPTIONS:
            with self.subTest(hole):
                self.assertEqual(self.covers(hole)[1], [])

    def test_each_pill_is_within_three_pitches_of_its_own_wire(self):
        for hole in self.PILLS:
            with self.subTest(hole):
                root, _ = self.covers(hole)
                for group, (_, color, _) in zip(root.findall("svg:g[@class='wire']", NS), wires(root)):
                    box = pill_box(pill_of(group))
                    # three pitches (28.8 px) and 2 px for the wire's half stroke and the pill's clearance; nine (86.4 px) for the two pills that
                    # P2124 (#3006) moves off another net's rail by the wider pass (PillLayout.FAR): 11b.i pill 8 and 17t.c pill 9
                    reach = 88.4 if (hole, group.get("data-step")) in (("11b.i", "8"), ("17t.c", "9")) else 30.8
                    self.assertTrue(any(boxes_meet(box, (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])), reach)
                                        for a, b in segments(color)), (hole, group.get("data-step")))

    def test_the_gnd_and_k_pills_of_the_pin_at_11b_i_lie_across(self):
        root, _ = self.covers("11b.i")
        turned = {group.get("data-step"): "rotate" in (pill_of(group).get("transform") or "")
                  for group in root.findall("svg:g[@class='wire']", NS)}
        # a pin of the look: P2029 had both turned, (True, True); with the outline as their bounds (P2039) they lie across again
        self.assertEqual((turned["7"], turned["8"]), (False, False))


class TheLabelsLieInsideTheOutlineTest(unittest.TestCase):
    """P2039 (#2896): on a board with a record, every pill and caption lies inside the board's outline, on the PO's LED
    project and the library's, in each member of breadboard-track-routing, and after a move of the LED's pin A."""

    def assertInside(self, box, outline, what):
        self.assertTrue(outline[0] <= box[0] and outline[1] <= box[1] and box[2] <= outline[2] and box[3] <= outline[3], (what, box, outline))

    def test_every_pill_and_caption_of_the_half_board_lies_inside_its_outline(self):
        for fixture in ("button-light-xiao", "button-light-xiao-library"):
            layout = planned(fixture)
            for member in planned_layout.TRACK_ROUTINGS:
                with self.subTest(fixture=fixture, routing=member):
                    scene = planned_layout.scene_maker_for(member).make(layout)
                    outline = tuple(scene.marks.box())
                    for jumper in scene.jumpers:
                        self.assertInside(tuple(jumper.pill.box()), outline, jumper.pill.words)
                    for part in scene.parts:
                        self.assertInside(tuple(part.caption.box()), outline, part.caption.words)

    def test_the_gnd_pill_lies_inside_on_the_led_sheet(self):
        # the PO's LED sheet: on main after P2029, pill 7 stood turned below the board, from y 201.7 to 261.3
        scene = planned_layout.scene_maker_for("rail-crossing").make(planned("button-light-xiao"))  # the sheet's routing
        pill = next(jumper.pill for jumper in scene.jumpers if jumper.pill.step == 7)
        self.assertEqual((pill.words, pill.free, pill.turned), ("GND to - rail", True, False))
        self.assertLessEqual(pill.box().bottom, scene.marks.box().bottom)

    def test_every_pill_and_caption_lies_inside_after_a_move_of_pin_a(self):
        # 9b.f: pill 5 would lie off the left edge (the plan refuter's R2); 11b.f: the button's caption would lie outside
        for hole in ("9b.f", "11b.f"):
            with self.subTest(hole):
                project = copied("button-light-xiao")
                self.assertEqual(edit_pin_a(project, hole), 0)
                data = shown(project)
                left, top, width, height = data["surface"]["outline"]
                outline, root = (left, top, left + width, top + height), ElementTree.fromstring(data["svg"])
                for group in root.findall(".//svg:g[@class='wire']", NS):
                    self.assertInside(pill_box(pill_of(group)), outline, group.get("data-step"))
                for words, caption in captions(root).items():
                    self.assertInside(caption_box(caption), outline, words)


class TheCaptionInsideTheOutlineTest(unittest.TestCase):
    """P2039: a caption takes a place inside the bounds it is given, and the scene maker gives it the board's outline."""

    class Seven:
        """A label measure whose every caption is size 7 and 30 px wide."""

        @staticmethod
        def caption(words):
            return 7, 30

    def test_a_caption_whose_place_above_lies_outside_goes_below_its_body(self):
        part, body = CaptionedPart("LED", {"name": "LED"}), BodyBox(100, 100, 140, 120)
        free = part_captions.PartCaption(self.Seven(), 9.6).place([part], [body], [])["LED"].box()
        bounded = part_captions.PartCaption(self.Seven(), 9.6).place([part], [body], [], Box(0, 100, 300, 300))["LED"].box()
        self.assertEqual((free.bottom < body.top, bounded.top > body.bottom), (True, True))


CaptionedPart = collections.namedtuple("CaptionedPart", "id record")


def planned(fixture):
    with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}):
        return sheet._plan_layout(sheet._read_build(DATA / fixture / "requirements.json"))


Hole = collections.namedtuple("Hole", "x y group", defaults=("",))
Jumper = collections.namedtuple("Jumper", "step pill_words one other")
Way = collections.namedtuple("Way", "points")
Room = collections.namedtuple("Room", "bodies marks")


class Twenty:
    """A label measure whose every pill is 20 px wide and 10 high."""

    @staticmethod
    def pill(words):
        return 20, 10


class TheNearPillTest(unittest.TestCase):
    """P1512: a stub of 6 px is boxed in by a body 120 px wide and 40 high; its pill lies across at the nearest free place within
    28.8 px of it."""

    BODY = Box(40, -20, 160, 20)

    def placed(self, marks=(), wire_two=False, bounds=None):
        jumpers = [Jumper(1, "a", Hole(100, 0), Hole(100, 6))] + ([Jumper(2, "b", Hole(0, 27), Hole(200, 27))] if wire_two else [])
        paths = {1: Way([(100, 0), (100, 6)])} | ({2: Way([(0, 27), (200, 27)])} if wire_two else {})
        return wire_pills.PillLayout(4.0, 3.4, Twenty()).place(jumpers, paths, Room([self.BODY], list(marks)), bounds)[1]

    def test_a_pill_with_bounds_takes_the_free_place_inside_them(self):
        # P2039: with no bounds it lies below the body (the first test); bounds that end at y 25 leave only the place above
        pill = self.placed(bounds=Box(0, -40, 200, 25))
        self.assertEqual((pill.free, tuple(round(value, 6) for value in pill.box())), (True, (80, -34, 100, -24)))

    def test_a_pill_with_no_free_place_inside_lies_just_inside_not_free(self):
        # P2039: bounds that hold no free place leave the fallback on the stub, turned, centred (100, 3), clamped on both axes
        pill = self.placed(bounds=Box(98, -20, 160, 8))
        self.assertEqual((pill.free, tuple(round(value, 6) for value in pill.box())), (False, (98, -12, 108, 8)))

    def test_it_lies_across_at_the_nearer_of_two_free_places(self):
        pill = self.placed()
        # below the body its top is 21 and 15 px from the stub's end, above it its bottom is -21 and 21 px from the stub's start
        self.assertEqual((pill.free, pill.turned, pill.y > 20), (True, False, True))

    def test_it_lies_over_a_mark_when_no_place_is_clear_but_never_over_a_wire(self):
        marks = [Box(40, 20, 160, 50), Box(40, -50, 160, -20)]
        below = self.placed(marks)
        self.assertEqual((below.free, below.y > 20), (True, True))
        above = self.placed(marks, wire_two=True)  # a wire at 27 crosses the mark below
        self.assertEqual((above.free, above.turned, above.y < -20), (True, False, True))


class TheRailBoxesTest(unittest.TestCase):
    """P2056 (#2919): a pill never lies on a rail hole unless its own wire ends in that rail; when no such place is
    free, it is placed again without the rail boxes and is not free if it lies on one."""

    BODY = Box(40, -20, 160, 20)

    def placed(self, rail_boxes=(), ends=("", ""), bounds=None):
        jumper = Jumper(1, "a", Hole(100, 0, ends[0]), Hole(100, 6, ends[1]))
        return wire_pills.PillLayout(4.0, 3.4, Twenty()).place([jumper], {1: Way([(100, 0), (100, 6)])}, Room([self.BODY], []),
                                                               bounds, rail_boxes)[1]

    def test_a_pill_moves_off_the_hole_of_another_rail_but_keeps_one_of_its_own(self):
        home = self.placed()
        on_it = (("bp", Box(home.x - 1, home.y - 1, home.x + 1, home.y + 1)),)
        away, own = self.placed(on_it), self.placed(on_it, ends=("", "bp"))
        self.assertEqual((away.free, away.box().meets(on_it[0][1], 0), (own.x, own.y, own.free)), (True, False, (home.x, home.y, True)))

    def test_a_pill_with_no_place_off_the_rails_keeps_its_old_place_and_is_not_free(self):
        home = self.placed()
        walled = (("bp", Box(-1000, -1000, 1000, 1000)),)
        kept = self.placed(walled)
        self.assertEqual((kept.x, kept.y, kept.free), (home.x, home.y, False))

    def test_a_rail_box_far_from_the_pill_leaves_it_free(self):
        # a rail box far from the stub changes nothing
        home = self.placed()
        near = (("bp", Box(home.x + 200, home.y, home.x + 202, home.y + 2)),)
        self.assertEqual(self.placed(near).free, True)


def scene_after_a_move(hole, member):
    """(layout, scene) of the LED sheet after pin A moves to `hole`, drawn with the routing `member`."""
    project = copied("button-light-xiao")
    assert edit_pin_a(project, hole) == 0
    with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}):
        layout = planned_layout.plan_in(planned_layout.read_build(project / "requirements.json"), project).planned.layout
    return layout, planned_layout.scene_maker_for(member).make(layout)


def on_other_rails(jumpers, pills, rail_boxes):
    """[(step, rail, free)] of each pill that lies on a hole of a rail that its wire does not end in."""
    own = {jumper.step: (jumper.one.group, jumper.other.group) for jumper in jumpers}
    return sorted({(step, rail, pill.free) for step, pill in pills.items() for rail, box in rail_boxes
                   if rail not in own[step] and pill.box().meets(box, 0)})


class ThePillsOffOtherRailsTest(unittest.TestCase):
    """P2056 (#2919): on the PO's LED project and the library's, in each member of breadboard-track-routing, no pill lies
    on a hole of a rail its wire does not end in; and after the two moves of pin A that leave one no such place, that pill
    is not free (rows p2056)."""

    def test_no_pill_of_the_led_sheet_lies_on_another_rail(self):
        # P2124 (#3006): the second, wider pass (FAR) leaves one-pass pill 7 of the xiao sheet off bp too, which rows p2039 row 10 and
        # p2056 rows 5 and 10 had pinned as the bug
        for fixture in ("button-light-xiao", "button-light-xiao-library"):
            layout = planned(fixture)
            for member in planned_layout.TRACK_ROUTINGS:
                with self.subTest(fixture=fixture, routing=member):
                    scene = planned_layout.scene_maker_for(member).make(layout)
                    pills = {jumper.pill.step: jumper.pill for jumper in scene.jumpers}
                    self.assertEqual(on_other_rails(layout.jumpers, pills, scene.marks.rail_hole_boxes()), [])

    def pills_after_a_move(self, hole, member="rail-crossing"):
        layout, scene = scene_after_a_move(hole, member)
        return on_other_rails(layout.jumpers, {jumper.pill.step: jumper.pill for jumper in scene.jumpers}, scene.marks.rail_hole_boxes())

    def test_after_a_move_of_pin_a_no_pill_lies_on_another_rail(self):
        # P2124 (#3006): 11b.i in each routing and 17t.b one-pass left a pill on another rail (rows p2056 rows 4, 10); 17t.c has none
        for hole, member in (("11b.i", "one-pass"), ("11b.i", "rail-crossing"), ("11b.i", "bus-together"), ("17t.b", "one-pass"),
                             ("17t.c", "rail-crossing")):
            with self.subTest(hole=hole, routing=member):
                self.assertEqual(self.pills_after_a_move(hole, member), [])


class TheCaptionsOffTheRailsTest(unittest.TestCase):
    """P1955 (#2784): no caption lies on a hole of a rail, in each member of breadboard-track-routing, on the LED sheets and
    after two moves of pin A (rows p1955)."""

    def assertOffRailHoles(self, scene):
        holes = [box for _, box in scene.marks.rail_hole_boxes()]
        for part in scene.parts:
            self.assertEqual([box for box in holes if part.caption.box().meets(box, 0)], [], part.caption.words)

    def test_no_caption_lies_on_a_rail_hole(self):
        for fixture in ("button-light-xiao", "button-light-xiao-library", "button-light"):
            layout = planned(fixture)
            for member in planned_layout.TRACK_ROUTINGS:
                with self.subTest(fixture=fixture, routing=member):
                    self.assertOffRailHoles(planned_layout.scene_maker_for(member).make(layout))

    def test_no_caption_lies_on_a_rail_hole_after_a_move_of_pin_a(self):
        for hole in ("17t.a", "11b.i"):
            for member in planned_layout.TRACK_ROUTINGS:
                with self.subTest(hole=hole, routing=member):
                    self.assertOffRailHoles(scene_after_a_move(hole, member)[1])

    def test_the_led_caption_of_the_led_sheet_lies_on_a_rail_line_inside_the_outline_and_is_not_free(self):
        # no clear place is left for "Kingbright L-7113ID 5 mm red LED" in rail-crossing and bus-together: inside, off every hole, on the tn line
        for fixture in ("button-light-xiao", "button-light-xiao-library"):
            scene = planned_layout.scene_maker_for("rail-crossing").make(planned(fixture))
            caption = next(part.caption for part in scene.parts if part.caption.words.endswith("red LED"))
            bounds, box = scene.marks.bounds(), caption.box()
            with self.subTest(fixture):
                self.assertEqual((bounds.left <= box.left and bounds.top <= box.top and box.right <= bounds.right and box.bottom <= bounds.bottom,
                                  [rail for rail, hole in scene.marks.rail_hole_boxes() if box.meets(hole, 0)],
                                  any(box.meets(line, 0) for line in scene.marks.rail_line_boxes()), caption.free), (True, [], True, False))

    def test_a_caption_walled_in_by_a_rail_box_sits_above_its_body_and_is_not_free(self):
        part, body = CaptionedPart("LED", {"name": "LED"}), BodyBox(100, 100, 140, 120)
        wall = Box(0, 0, 300, 300)
        caption = part_captions.PartCaption(TheCaptionInsideTheOutlineTest.Seven(), 9.6).place([part], [body], [], None, part_captions.RailBoxes([wall], []))["LED"]
        self.assertEqual((caption.y < body.top, caption.free), (True, False))
