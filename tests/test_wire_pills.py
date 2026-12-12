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

from spark.breadboard import board_marks, label_measure, sheet, wire_pills, wire_routing  # noqa: E402
from spark.breadboard.spacing import BodyBox  # noqa: E402
from spark.layout.label_placer import Box  # noqa: E402
from test_breadboard_svg import NS, boxes_meet, caption_box, captions, pill_box, pill_of, segments, wires  # noqa: E402
from test_edit_layout import copied  # noqa: E402
from test_hole_and_step import edit_pin_a, run_cli, shown  # noqa: E402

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
    #: P2029: the rails lie where the drawing puts them and no wire leaves the body, so a wire has no way inside the body from
    #: these holes: the move is refused with join_no_way and writes nothing, and there is no picture of it to look at.
    REFUSED = ("11b.i", "17t.c", "19t.a", "11t.a", "17t.b", "19t.b")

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
            if hole in self.REFUSED:
                continue
            with self.subTest(hole):
                self.assertEqual(self.covers(hole)[1], [])

    def test_a_move_that_leaves_a_wire_no_way_inside_the_body_is_refused(self):
        project = copied("button-light-xiao")
        for hole in self.REFUSED:
            with self.subTest(hole):
                code, answer = run_cli(["edit", "--project", str(project), "--part", "LedRed5mm", "--pin", "A", "--hole", hole])
                self.assertEqual((code, [one["code"] for one in answer["problems"]]), (1, ["join_no_way"]))

    def test_each_pill_is_within_three_pitches_of_its_own_wire(self):
        for hole in self.PILLS:
            if hole in self.REFUSED:
                continue
            with self.subTest(hole):
                root, _ = self.covers(hole)
                for group, (_, color, _) in zip(root.findall("svg:g[@class='wire']", NS), wires(root)):
                    box = pill_box(pill_of(group))
                    # three pitches (28.8 px) and 2 px for the wire's half stroke and the pill's clearance
                    self.assertTrue(any(boxes_meet(box, (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])), 30.8)
                                        for a, b in segments(color)), (hole, group.get("data-step")))

    def test_the_gnd_and_k_pills_of_the_pin_at_11b_i_lie_across(self):
        # P2029: 11b.i is refused now (REFUSED), so its picture does not exist; the pills of 11b.f, the nearest hole that is kept
        root, _ = self.covers("11b.f")
        turned = {group.get("data-step"): "rotate" in (pill_of(group).get("transform") or "")
                  for group in root.findall("svg:g[@class='wire']", NS)}
        self.assertEqual((turned["7"], turned["8"]), (False, False))


Hole = collections.namedtuple("Hole", "x y")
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

    def placed(self, marks=(), wire_two=False):
        jumpers = [Jumper(1, "a", Hole(100, 0), Hole(100, 6))] + ([Jumper(2, "b", Hole(0, 27), Hole(200, 27))] if wire_two else [])
        paths = {1: Way([(100, 0), (100, 6)])} | ({2: Way([(0, 27), (200, 27)])} if wire_two else {})
        return wire_pills.PillLayout(4.0, 3.4, Twenty()).place(jumpers, paths, Room([self.BODY], list(marks)))[1]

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
