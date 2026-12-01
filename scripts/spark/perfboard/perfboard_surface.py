"""
The surface of a perfboard (P1500): `PerfboardSurface` is a `layout.surface.Surface` whose holes are the pads a1 to z36,
each its own group, and the rail holes +1 to +34 and -1 to -34, which are holes and take no pin. `PerfboardSurfaceMaker`
makes it from the board's part record, at the breadboard's pitch in px, so that a part's picture fits later.
"""

from spark.core.errors import SparkError
from spark.layout.surface import Hole, Surface
from spark.perfboard import perfboard_codes as words

# --- MVP ---
#: The pitch in px that every board of holes draws at (the breadboard's), and so the px of a mm at the record's 2.54 mm pitch.
PITCH_PX, PITCH_MM = 9.6, 2.54
PX_PER_MM = PITCH_PX / PITCH_MM


class PerfboardSurface(Surface):
    """Value: a perfboard's holes in px from the board's top left, `pitch` in px (`PITCH_PX`), the `record` id and `name` of the
    board it was made from, and the `columns` and `rows` of its pads."""

    def __init__(self, holes, record, name, columns, rows):
        super().__init__(holes, pin_holes=[hole for hole in holes if hole.column])  # a rail hole takes no pin
        self.pitch, self.record, self.name, self.columns, self.rows = PITCH_PX, record, name, columns, rows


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
        return PerfboardSurface(holes, record["id"], record.get("name", record["id"]),
                                grid["columns"], grid["rows"])

    @staticmethod
    def _facts(record):
        """(grid, rails, pitch in mm) of the record, or the refusal."""
        facts = record.get("facts") or {}
        pitch = (facts.get("hole_pitch_mm") or {}).get("value")
        holes = (facts.get("holes") or {}).get("value") or {}
        grid = holes.get("grid")
        if not pitch or not grid:
            raise SparkError("the record %s holds no hole pitch or hole grid", record["id"], code=words.NO_HOLE_FACTS,
                             fix=words.NO_HOLE_FACTS.fix % record["id"])
        return grid, holes.get("rails") or [], pitch
# --- end MVP ---
