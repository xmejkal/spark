"""
The breadboard's maker of a part's footprint (P1237 L2): `BreadboardFootprints` turns a Wokwi type's px
(data/wokwi-geometry.json, or a record's `part_px`) into the layout library's `Footprint`, with the board's pitch and
its measured tolerance. The px stay here: the library holds whole-hole offsets only. Nothing here imports `drawing`.
"""

import math

from spark.breadboard.spacing import covered_px, rotate
from spark.layout.footprint import TURNS, Footprint
from spark.layout.surface import Hole

#: Each quarter turn a footprint holds (`footprint.TURNS`), which kept moves read from here.
__all__ = ("TURNS", "BreadboardFootprints")


class BreadboardFootprints:
    """Service: the footprint of each Wokwi type a plan draws, made once from `geometry` (a `WokwiGeometry`): its
    `part(type)`, its surface's pitch and its `tolerance`. A pin more than the tolerance off the pitch from an anchor has
    no offset from it, as `hole_at` finds no hole for it."""

    def __init__(self, geometry):
        self.geometry = geometry
        self.made = {}

    def of(self, wokwi_type):
        """The Footprint of one Wokwi type, or NotDrawnError (NO_PIN_POSITION) when the geometry lacks it."""
        if wokwi_type not in self.made:
            part_px = self.geometry.part(wokwi_type)
            self.made[wokwi_type] = Footprint({turn: self._turned(part_px, turn) for turn in TURNS})
        return self.made[wokwi_type]

    def _turned(self, part_px, turn):
        turned = rotate(part_px["pins"], part_px["center"], turn)
        return {anchor: self._from(part_px, turn, turned, anchor) for anchor in turned}

    def _from(self, part_px, turn, turned, anchor):
        """(pins, covered) measured from `anchor`'s pin, which lies on the hole at (0, 0) of a lattice of the pitch."""
        pitch, tolerance = self.geometry.surface.pitch, self.geometry.tolerance
        ax, ay = turned[anchor]
        pins = {}
        for pin, (x, y) in turned.items():
            columns, rows = round((x - ax) / pitch), round((y - ay) / pitch)
            on = abs(x - ax - columns * pitch) <= tolerance and abs(y - ay - rows * pitch) <= tolerance
            pins[pin] = (columns, rows) if on else None
        if not part_px.get("covers_holes"):
            return pins, ()
        left, top = -ax, -ay
        mine = {"%d,%d" % offset for offset in pins.values() if offset}
        under = covered_px(part_px, turn, (left, top), self._lattice(part_px, left, top), mine)
        return pins, [hole.cell for hole in under]

    def _lattice(self, part_px, left, top):
        """The holes of a lattice of the pitch around the body, the anchor's at (0, 0), each named by its offset."""
        pitch = self.geometry.surface.pitch
        (cx, cy), reach = part_px["center"], max(part_px["center"]) + pitch
        columns = range(math.floor((left + cx - reach) / pitch), math.ceil((left + cx + reach) / pitch) + 1)
        rows = range(math.floor((top + cy - reach) / pitch), math.ceil((top + cy + reach) / pitch) + 1)
        return [Hole("%d,%d" % (column, row), column * pitch, row * pitch, None, 0, (column, row))
                for column in columns for row in rows]
