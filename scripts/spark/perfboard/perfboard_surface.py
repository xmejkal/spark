"""
The surface of a perfboard (P1500): `PerfboardSurface` is a `layout.surface.Surface` whose holes are the pads a1 to z36,
each its own group, and the rail holes +1 to +34 and -1 to -34, which are holes and take no pin. `PerfboardSurfaceMaker`
makes it from the board's part record, at the breadboard's pitch in px, so that a part's picture fits later. It keeps the words
of the record's `facts.board_colour` (P1522), the mask's colour, which the renderer turns into a look.
"""

import collections

from platform_base.core.errors import SparkError
from spark.layout.surface import Hole, Surface
from spark.layout.surface_record import PX_PER_MM
from spark.perfboard import perfboard_codes as words
from spark.sourcing import part_records

# --- MVP ---
#: The pitch in px that every board of holes draws at (the breadboard's): 2.54 mm at the one PX_PER_MM (P1892).
PITCH_PX, PITCH_MM = 9.6, 2.54
#: The most rows a perfboard may have: the letters a to z name them.
MOST_ROWS = 26


#: Value: the pads' `columns` and `rows`.
PadGrid = collections.namedtuple("PadGrid", "columns rows")
#: Value: the board's body in px, `width` and `height`.
BodySize = collections.namedtuple("BodySize", "width height")


class PerfboardSurface(Surface):
    """Value: a perfboard's holes in px from the board's top left, `pitch` in px (`PITCH_PX`), the `record` id and `name` of the
    board it was made from, the `columns` and `rows` of its pads (from `grid`), the `body` it is cut from (a BodySize in px) and the
    `board_colour`, the words of the record's fact of that name (None when it holds none, or none that is a string), which the maker sets after it builds the surface."""

    def __init__(self, holes, record, name, grid, body):
        super().__init__(holes, pin_holes=[hole for hole in holes if hole.column])  # a rail hole takes no pin
        self.pitch, self.record, self.name, self.body = PITCH_PX, record, name, body
        self.columns, self.rows = grid
        self.title = name  # set by the maker to the record's short name (P1539)
        self.board_colour = None  # set by the maker, which reads the record's fact

    @property
    def hole_words(self):
        """What the fix of `hole_unknown` says of the pads' names: a rail hole takes no pin, so none is named."""
        return "the pads are a1 to %s%d: rows a to %s from the top, columns 1 to %d" % (
            chr(ord("a") + self.rows - 1), self.columns, chr(ord("a") + self.rows - 1), self.columns)

    @property
    def grid(self):
        return PadGrid(self.columns, self.rows)


class PerfboardSurfaceMaker:
    """Service: a maker, `make(record)` gives the PerfboardSurface of a perfboard's part record, or a SparkError with NO_HOLE_FACTS
    (could-not-run) when it lacks `facts.hole_pitch_mm` or `facts.holes.value.grid`."""

    def make(self, record):
        grid, rails, pitch_mm = self._facts(record)
        rows = [(words.PAD_NAME % (chr(ord("a") + row), column + 1), column + 1,
                 grid["first_mm"][0] + column * pitch_mm, grid["first_mm"][1] + row * pitch_mm)
                for row in range(grid["rows"]) for column in range(grid["columns"])]
        rows += [(words.RAIL_HOLE_NAME % (rail["name"], number), 0, rail["first_x_mm"] + (number - 1) * pitch_mm, rail["row_y_mm"])
                 for rail in rails for number in range(1, rail["holes"] + 1)]
        least_x, least_y = min(x for _, _, x, _ in rows), min(y for _, _, _, y in rows)
        holes = [Hole(name, x * PX_PER_MM, y * PX_PER_MM, name, column,
                      (round((x - least_x) / pitch_mm), round((y - least_y) / pitch_mm)))
                 for name, column, x, y in rows]
        surface = PerfboardSurface(holes, record["id"], record.get("name", record["id"]), PadGrid(grid["columns"], grid["rows"]),
                                   self._body(record, holes, (least_x, least_y)))
        surface.title = part_records.short_name_of(record)
        surface.board_colour = self._board_colour(record)
        return surface

    @classmethod
    def _board_colour(cls, record):
        """The words of `facts.board_colour`, as the record gives them, or None when the fact holds no string."""
        value = cls._value(record.get("facts"), "board_colour")
        return value if isinstance(value, str) else None

    @classmethod
    def _body(cls, record, holes, margins_mm):
        """The body in px: the record's `body_mm`, or, when it has none, the holes' extent with the first hole's margins (left, top) at the right and the bottom."""
        body = record.get("body_mm")
        if isinstance(body, dict) and cls._is_number(body.get("width")) and cls._is_number(body.get("height")):
            return BodySize(body["width"] * PX_PER_MM, body["height"] * PX_PER_MM)
        right, bottom = (margin * PX_PER_MM for margin in margins_mm)
        return BodySize(max(hole.x for hole in holes) + right, max(hole.y for hole in holes) + bottom)

    @classmethod
    def _facts(cls, record):
        """(grid, rails, pitch in mm) of the record, or the refusal: every key and type the maker reads is checked, so a gap
        is NO_HOLE_FACTS and never a crash."""
        facts = record.get("facts")
        pitch = cls._value(facts, "hole_pitch_mm")
        holes = cls._value(facts, "holes")
        grid = holes.get("grid") if isinstance(holes, dict) else None
        rails = holes.get("rails", []) if isinstance(holes, dict) else None
        sound = (cls._is_number(pitch) and pitch > 0 and isinstance(grid, dict) and isinstance(rails, list)
                 and cls._is_count(grid.get("columns")) and cls._is_count(grid.get("rows")) and grid["rows"] <= MOST_ROWS
                 and isinstance(grid.get("first_mm"), list) and len(grid["first_mm"]) == 2 and all(map(cls._is_number, grid["first_mm"]))
                 and all(cls._is_rail(rail) for rail in rails))
        if not sound:
            raise SparkError("the record %s holds no usable hole pitch or hole grid", record["id"], code=words.NO_HOLE_FACTS,
                             fix=words.NO_HOLE_FACTS.fix % record["id"])
        return grid, rails, pitch

    @staticmethod
    def _value(facts, key):
        """`facts[key].value`, or None when `facts` or the fact is no object."""
        fact = facts.get(key) if isinstance(facts, dict) else None
        return fact.get("value") if isinstance(fact, dict) else None

    @staticmethod
    def _is_number(value):
        return isinstance(value, (int, float)) and not isinstance(value, bool)

    @staticmethod
    def _is_count(value):
        return isinstance(value, int) and not isinstance(value, bool) and value > 0

    @classmethod
    def _is_rail(cls, rail):
        return (isinstance(rail, dict) and isinstance(rail.get("name"), str) and cls._is_count(rail.get("holes"))
                and cls._is_number(rail.get("row_y_mm")) and cls._is_number(rail.get("first_x_mm")))
# --- end MVP ---
