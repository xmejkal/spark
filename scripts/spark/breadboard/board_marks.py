"""
What the breadboard prints on itself (P969, #1388): `BoardPalette`, the picture's look as data, and `BoardMarks`, the
board's body, its gap band, its rail holes, its row letters, its column numbers, each rail's line and each rail's + or -
sign, each with its place and its box in px, and each mark's baseline from the drop of the scene's label measure
(`label_measure`). The facts are made from the surface, the sizes and the measure alone, with no picture drawn, so the
router, the pills and any other view read the marks one way. `svg_diagram` draws them; `wire_routing` keeps its wires clear of them.
"""

import collections
import json
from pathlib import Path

from spark.breadboard import wire_routing
from spark.breadboard.drawing import BREADBOARDS_FILE
from spark.breadboard.spacing import BodyBox
from spark.layout.surface_record import PX_PER_MM


class BoardPalette(collections.namedtuple("BoardPalette", "colors sizes")):
    """Value: the breadboard picture's look (P953): `colors`, {what: hex}, and `sizes`, {what: px}, the `palette` and
    `sizes_px` of data/breadboards.json. Another look is another file, with no code."""

    @classmethod
    def load(cls, path=BREADBOARDS_FILE):
        data = json.loads(Path(path).read_text())
        return cls(data["palette"], data["sizes_px"])


class BoardMarks(collections.namedtuple("BoardMarks", "surface sizes measure")):
    """Value: the marks printed on one breadboard `surface`, at the `sizes` of a BoardPalette (px): the body, the gap
    band between its halves, the rail holes and which rail is +, the row letters and column numbers (`texts`), each
    rail's line (`rail_lines`) and its sign (`signs`), each rail hole's box (`rail_hole_boxes`), each mark's baseline
    through the drop of the `measure` (a `label_measure.LabelMeasure`), and the boxes that a wire (`obstacles`) and a pill (`sign_boxes`, `number_boxes`)
    keep clear of. It draws nothing."""

    def box(self):
        """The board's body. On a surface with a record (P1892), the record's body in px, centred on the terminal holes:
        its x middle is the columns' middle and its y middle the gap's. The centring is a derivation: the record's drawing
        gives no hole place it rests on. With no record, every hole and `board_pad` round them."""
        record = self.surface.record
        if record:
            columns = [hole.x for hole in self.surface.terminal]
            centre, middle = (min(columns) + max(columns)) / 2, self._gap_middle()
            half_width, half_height = record.width_mm * PX_PER_MM / 2, record.height_mm * PX_PER_MM / 2
            return BodyBox(centre - half_width, middle - half_height, centre + half_width, middle + half_height)
        holes, pad = self.surface.holes, self.sizes["board_pad"]
        return BodyBox(min(hole.x for hole in holes) - pad, min(hole.y for hole in holes) - pad,
                       max(hole.x for hole in holes) + pad, max(hole.y for hole in holes) + pad)

    def bounds(self):
        """The outline that a pill and a caption lie inside (P2039), passed to their placers as `bounds`. None on a
        surface with no record, whose box is a drawing convention."""
        return self.box() if self.surface.record else None

    def _gap_middle(self):
        """The y of the middle between the last top row and the first bottom row."""
        surface = self.surface
        top, bottom = surface.top_letters, [letter for letter in surface.letters_y if letter not in surface.top_letters]
        return (surface.letters_y[top[-1]] + surface.letters_y[bottom[0]]) / 2

    def gap_band(self):
        """The band across the board's body between its two halves, `gap_band` high, about the gap's middle."""
        box, half = self.box(), self.sizes["gap_band"] / 2
        return BodyBox(box.left, self._gap_middle() - half, box.right, self._gap_middle() + half)

    def rail_holes(self):
        """The holes of the rails: those in no column."""
        return [hole for hole in self.surface.holes if not hole.column]

    def rail_hole_boxes(self):
        """(its rail, its box) of each rail hole, `rail_hole` px wide, the square the picture draws about it, which a pill
        keeps clear of unless its wire ends in that rail (P2056). A rail hole's group is its rail's name on a breadboard
        surface."""
        half = self.sizes["rail_hole"] / 2
        return tuple((hole.group, BodyBox(hole.x - half, hole.y - half, hole.x + half, hole.y + half)) for hole in self.rail_holes())

    @staticmethod
    def plus(rail):
        """True for a + rail (its name ends in p: tp, bp)."""
        return rail.endswith("p")

    def baseline(self, middle, size):
        """The baseline, a y, of a mark `size` px high whose letters' middle lies at `middle`: the measure's drop below
        it."""
        return middle + self.measure.mark_drop(size)

    def texts(self):
        """(text, x, y of its middle, font size) of each row letter, then each column number: `letters` + `numbers`."""
        return self.letters() + self.numbers()

    def letters(self):
        """(text, x, y of its middle, font size) of each row letter, at the left edge."""
        surface = self.surface
        left = min(hole.x for hole in surface.terminal) - surface.pitch
        return [(letter, left, y, self.sizes["letters"]) for letter, y in surface.letters_y.items()]

    def numbers(self):
        """(text, x, y of its middle, font size) of each column number (1 and every `numbers_every`). On a surface with a
        record (P1892), one pitch outside the terminal strip, beside rows a and j, as the record's drawing prints them, so
        they lie inside its body; with none, one pitch past the outer rails (the code before P1892)."""
        surface, sizes = self.surface, self.sizes
        columns = sorted({hole.column: hole.x for hole in surface.terminal}.items())
        said = [(column, x) for column, x in columns if column == 1 or column % sizes["numbers_every"] == 0]
        if surface.record:
            rows = (min(hole.y for hole in surface.terminal) - surface.pitch, max(hole.y for hole in surface.terminal) + surface.pitch)
        else:
            rows = (min(hole.y for hole in surface.holes) - surface.pitch, max(hole.y for hole in surface.holes) + surface.pitch)
        return [(str(column), x, y, sizes["numbers"]) for y in rows for column, x in said]

    def rail_lines(self):
        """(its rail, its holes' y, its line's y, left, right) of each rail: the line lies on the side of its holes away
        from the other rail of its pair."""
        rail_holes, found = self.rail_holes(), []
        for rail in self.surface.rails:
            row = [hole for hole in rail_holes if hole.group == rail]
            partner = next((hole.y for hole in rail_holes if hole.group != rail and hole.group[0] == rail[0]), None)
            away = (1 if row[0].y > partner else -1) if partner is not None else (-1 if self.plus(rail) else 1)
            found.append((rail, row[0].y, row[0].y + away * self.sizes["rail_line_off"],
                          min(hole.x for hole in row), max(hole.x for hole in row)))
        return found

    def signs(self):
        """(its rail, x, baseline) of each rail's sign, at the rail's left end, its letters' middle on its holes."""
        size = self.sizes["rail_sign"]
        return [(rail, left - self.surface.pitch, self.baseline(row_y, size)) for rail, row_y, _, left, _ in self.rail_lines()]

    @staticmethod
    def _text_box(text, x, y, size):
        """A printed text's box: 0.6 of its size wide a character, 0.8 of it high, about its middle."""
        return BodyBox(x - 0.3 * size * len(text), y - 0.4 * size, x + 0.3 * size * len(text), y + 0.4 * size)

    def obstacles(self, bodies):
        """The Obstacles a wire keeps clear of: the board, the `bodies`, each letter's box and, on a surface with no
        record, each number's box (`_text_box`), and each rail's line. On a surface with a record the numbers lie between
        a rail and its row, so a wire may cross them, as it crosses a sign (P1892, `number_boxes`)."""
        marks = [self._text_box(*text) for text in self.letters() + ([] if self.surface.record else self.numbers())]
        return wire_routing.Obstacles(self.box(), tuple(bodies), tuple(marks),
                                      tuple((y, left, right) for _, _, y, left, right in self.rail_lines()))

    def sign_boxes(self):
        """The box of each rail's + or - sign, which a pill keeps clear of (a wire may pass it, so `obstacles` leaves
        it out): 0.6 of its size wide, from 0.4 of its size above the middle of its letters, its rail's holes, to 0.6
        below, whatever the measure's drop."""
        size = self.sizes["rail_sign"]
        return tuple(BodyBox(x - 0.3 * size, middle - 0.4 * size, x + 0.3 * size, middle + 0.6 * size)
                     for (_, middle, *_), (_, x, _) in zip(self.rail_lines(), self.signs()))

    def rail_line_boxes(self):
        """The box of each rail's line, `rail_line` px high, which a caption lies on only when no clear place is left
        (P1955)."""
        half = self.sizes["rail_line"] / 2
        return tuple(BodyBox(left, y - half, right, y + half) for _, _, y, left, right in self.rail_lines())

    def number_boxes(self):
        """The box of each column number on a surface with a record, which a pill, a caption and a move's tag keep clear
        of (a wire may pass it, so `obstacles` leaves it out, P1892); none on a surface with no record, whose numbers are
        in `obstacles`."""
        return tuple(self._text_box(*text) for text in self.numbers()) if self.surface.record else ()
