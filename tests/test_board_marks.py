"""
The board's printed marks (P969, #1388): the row letters, the column numbers, the rail lines and the rail signs as
facts with their boxes, made with no picture around them (scripts/spark/breadboard/board_marks.py).

    python3 -m unittest tests.test_board_marks
"""

import os
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ElementTree
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.breadboard import board_marks, breadboard_scene, label_measure, sheet, svg_diagram  # noqa: E402

WALK = ROOT / "tests" / "data" / "breadboard" / "walk-c6"
#: Wokwi's half board, which stands for the record pololu-4000 (P1892).
XIAO = ROOT / "tests" / "data" / "breadboard" / "button-light-xiao"
NS = {"svg": "http://www.w3.org/2000/svg"}
#: What the SVG's text rounding can move a box edge by, in px.
SLACK = 0.01


def walk_layout():
    return planned(WALK)


def planned(fixture):
    with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}):
        return sheet._plan_layout(sheet._read_build(fixture / "requirements.json"))


def marks_of(layout):
    return board_marks.BoardMarks(layout.geometry.surface, board_marks.BoardPalette.load().sizes, label_measure.PxLabelMeasure(7))


def centred_texts(root):
    """(text, left, top, right, bottom) of the glyphs of each centred text printed on the board itself, the root's own
    (a caption and a note line start at their x): 0.6 of its size wide a character, its middle 0.35 of its size above
    its baseline, 0.8 of its size high."""
    found = []
    for text in root.findall("svg:text", NS):
        if text.get("text-anchor") == "middle":
            x, base, size = float(text.get("x")), float(text.get("y")), float(text.get("font-size"))
            half = 0.3 * size * len(text.text)
            found.append((text.text, x - half, base - 0.35 * size - 0.4 * size, x + half, base - 0.35 * size + 0.4 * size))
    return found


def holds(box, glyphs):
    return (box.left - SLACK <= glyphs[0] and box.top - SLACK <= glyphs[1] and
            glyphs[2] <= box.right + SLACK and glyphs[3] <= box.bottom + SLACK)


class TheBoardMarksTest(unittest.TestCase):
    def test_the_module_loads_with_no_picture_code(self):
        # (a) the printed marks leave the SVG renderer: importing them loads no svg_diagram
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import spark.breadboard.board_marks; "
                "print('spark.breadboard.svg_diagram' in sys.modules)")
        run = subprocess.run([sys.executable, "-c", code, str(ROOT / "scripts")], capture_output=True, text=True,
                             env={**os.environ, "SPARK_HOME": tempfile.mkdtemp()})
        self.assertEqual((run.stdout.strip(), run.returncode), ("False", 0), run.stderr)

    def test_every_printed_text_of_the_walk_lies_in_a_mark_box_or_a_sign_box(self):
        # (b) the walk's SVG prints each letter, number and sign inside a box that the marks give the router and the pills
        self.every_printed_text_lies_in_a_box(walk_layout())

    def test_every_printed_text_of_the_half_board_lies_in_a_mark_box_a_number_box_or_a_sign_box(self):
        # P1892: on a board with a record the numbers leave the wire obstacles for number_boxes
        self.every_printed_text_lies_in_a_box(planned(XIAO))

    def every_printed_text_lies_in_a_box(self, layout):
        marks = marks_of(layout)
        boxes = list(marks.obstacles(()).marks) + list(marks.number_boxes()) + list(marks.sign_boxes())
        root = ElementTree.fromstring(svg_diagram.SvgBreadboardDiagram().text(breadboard_scene.BreadboardSceneMaker().make(layout)))
        texts = centred_texts(root)
        self.assertGreater(len(texts), 20)
        self.assertGreaterEqual(len([text for text, *_ in texts if text in ("+", "−")]), 4)
        for text, *glyphs in texts:
            with self.subTest(text=text, glyphs=glyphs):
                self.assertTrue([box for box in boxes if holds(box, glyphs)])


class TheBodyOfARecordTest(unittest.TestCase):
    """P1892: on Wokwi's half board, which stands for pololu-4000, the body is the record's 82.1 x 53.0 mm centred on the
    terminal holes, and the column numbers sit beside rows a and j; the 63-column board, with no record, is as it was."""

    def test_the_half_board_s_body_is_the_record_s_size_about_the_columns_and_the_gap(self):
        box = marks_of(planned(XIAO)).box()
        for got, want in zip(box, (10.05, 3.64, 320.35, 203.96)):
            self.assertAlmostEqual(got, want, delta=0.01)

    def test_the_half_board_s_numbers_sit_one_pitch_outside_rows_a_and_j(self):
        marks = marks_of(planned(XIAO))
        self.assertEqual(sorted({round(y, 6) for _, _, y, _ in marks.numbers()}), [41.4, 166.2])
        self.assertEqual(len(marks.number_boxes()), len(marks.numbers()))

    def test_bounds_are_the_outline_with_a_record_and_none_without(self):
        # P2039: the pills and captions lie inside the outline of a board with a record; with none, box() is a drawing convention
        marks = marks_of(planned(XIAO))
        self.assertEqual(marks.bounds(), marks.box())
        self.assertIsNone(marks_of(walk_layout()).bounds())

    def test_a_pin_the_63_column_board_keeps_its_body_and_its_numbers(self):
        # a pin, which passed before P1892: the board with no record keeps board_pad and the numbers past the rails
        marks = marks_of(walk_layout())
        for got, want in zip(marks.box(), (6.8, -6.6, 640.4, 214.2)):
            self.assertAlmostEqual(got, want, delta=0.01)
        self.assertEqual(sorted({round(y, 6) for _, _, y, _ in marks.numbers()}), [3.0, 204.6])
        self.assertEqual(marks.number_boxes(), ())


class NoDrop(label_measure.PxLabelMeasure):
    """The SVG's measure, but a mark's baseline on the middle of its letters (no drop), as a view in characters writes
    it."""

    def mark_drop(self, size):
        return 0


class TheMarksSayWhatTheBackgroundDrewTest(unittest.TestCase):
    """P969 PR 4b: what the picture's background read from the surface itself comes from the marks: the rail holes,
    which rail is +, the gap band's place, and a mark's baseline through the label measure."""

    @classmethod
    def setUpClass(cls):
        cls.surface = walk_layout().geometry.surface
        cls.sizes = board_marks.BoardPalette.load().sizes
        cls.marks = board_marks.BoardMarks(cls.surface, cls.sizes, label_measure.PxLabelMeasure(cls.sizes["caption"]))

    def test_the_rail_holes_and_the_plus_rails_come_from_the_marks(self):
        holes = self.marks.rail_holes()
        self.assertEqual(len(holes), len(self.surface.holes) - len(self.surface.terminal))
        self.assertEqual({hole.group for hole in holes}, {"tp", "tn", "bp", "bn"})
        self.assertEqual({rail: self.marks.plus(rail) for rail in self.surface.rails},
                         {"tp": True, "tn": False, "bp": True, "bn": False})

    def test_the_gap_band_lies_between_the_two_halves_across_the_board(self):
        band, box = self.marks.gap_band(), self.marks.box()
        self.assertEqual((band.left, band.right), (box.left, box.right))
        self.assertAlmostEqual((band.top + band.bottom) / 2, (89.4 + 118.2) / 2)  # rows e and f of the full board
        self.assertAlmostEqual(band.bottom - band.top, 24)

    def test_a_mark_s_baseline_comes_from_the_measure(self):
        middle = board_marks.BoardMarks(self.surface, self.sizes, NoDrop(7))
        for (_, row_y, *_), (_, _, baseline) in zip(middle.rail_lines(), middle.signs()):
            self.assertEqual(baseline, row_y)
        for (_, row_y, *_), (_, _, baseline) in zip(self.marks.rail_lines(), self.marks.signs()):
            self.assertAlmostEqual(baseline - row_y, 0.35 * 8.5)  # the palette's rail sign, 8.5 px
        self.assertAlmostEqual(self.marks.baseline(100, 10), 103.5)
        self.assertAlmostEqual(label_measure.PxLabelMeasure(7).mark_drop(10), 3.5)

    def test_a_sign_s_box_lies_about_its_rail_s_middle_whatever_the_drop(self):
        # revision 22: the box a pill keeps clear of comes from the rail's middle, not from the measure's baseline
        for marks in (self.marks, board_marks.BoardMarks(self.surface, self.sizes, NoDrop(7))):
            for (_, row_y, *_), box in zip(marks.rail_lines(), marks.sign_boxes()):
                with self.subTest(drop=marks.measure.mark_drop(8.5), row=row_y):
                    self.assertAlmostEqual(box.top, row_y - 0.4 * 8.5)
                    self.assertAlmostEqual(box.bottom, row_y + 0.6 * 8.5)

    def test_a_rail_hole_s_box_is_the_square_the_svg_draws_about_its_hole(self):
        # P2056: one (rail, box) for each rail hole, rail_hole px wide, centred on the hole, the rail its group's name
        holes, boxes, half = self.marks.rail_holes(), self.marks.rail_hole_boxes(), self.sizes["rail_hole"] / 2
        self.assertEqual(len(boxes), len(holes))
        for hole, (rail, box) in zip(holes, boxes):
            self.assertEqual((rail, tuple(box)), (hole.group, (hole.x - half, hole.y - half, hole.x + half, hole.y + half)))


if __name__ == "__main__":
    unittest.main()
