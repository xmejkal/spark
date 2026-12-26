"""
The breadboard's rules of a place (P1237 L2, D7): what a breadboard asks of a place besides the layout library's four
(`spark.layout.placement`). `breadboard_check` gives the one list of them, as a `PlaceRules`, which first fit and L3's
edit both use, and `breadboard_places` gives the places in first fit's order. The px stay here. Nothing here imports
`drawing`.

    breadboard_check(geometry, part_px, after, pinned)  ->  PlaceRules  ->  placement.legal_places(...)
"""

from spark.breadboard.breadboard_codes import BODY_OFF_BOUNDS, LEFT_OF_BOUND, NO_FREE_HOLE_IN_ROW, TALL_ROW
from spark.breadboard.spacing import BodyBox, rotate, tall_module_row
from spark.layout.placement import NotHereResult, Place, PlaceRules


class PinsRightOf:
    """Strategy: every pin lies right of column `after`, the bound the plan holds parts right of (a part with no pin
    pinned to a row)."""

    def __init__(self, after):
        self.after = after

    def why_not(self, footprint, holes, ledger):
        hole = next((hole for hole in holes.pins.values() if hole.column <= self.after), None)
        return None if hole is None else NotHereResult(LEFT_OF_BOUND, {"hole": hole.name, "column": self.after})


class CoveredRightOf:
    """Strategy: every terminal hole under the body lies right of column `after`; a rail hole has no column."""

    def __init__(self, after):
        self.after = after

    def why_not(self, footprint, holes, ledger):
        hole = next((hole for hole in holes.covered if (hole.column and hole.column <= self.after)), None)
        return None if hole is None else NotHereResult(LEFT_OF_BOUND, {"hole": hole.name, "column": self.after})


class BodyInBounds:
    """Strategy: on a surface with `body_gap_columns` (P953), the whole body lies right of column `after`, and hangs
    below the board's last column but not past it: its px box (`spacing.BodyBox`)."""

    def __init__(self, surface, part_px, after):
        self.surface, self.part_px, self.after = surface, part_px, after
        self.right_end = max(hole.x for hole in surface.pin_holes) + surface.pitch / 2
        self.turned = {}

    def why_not(self, footprint, holes, ledger):
        place = holes.place
        if place.turn not in self.turned:
            self.turned[place.turn] = rotate(self.part_px["pins"], self.part_px["center"], place.turn)
        box = BodyBox.of_place(self.part_px, place, self.turned[place.turn])
        if min(box.columns(self.surface)) <= self.after:
            return NotHereResult(BODY_OFF_BOUNDS, {"side": "right", "why": "the gap after the part before it"})
        if box.right > self.right_end:
            return NotHereResult(BODY_OFF_BOUNDS, {"side": "left", "why": "the board's last column"})
        return None


class TallModuleRow:
    """Strategy: a tall module's pins take the outermost row its body faces (`spacing.tall_module_row`, P953)."""

    def __init__(self, part_px, surface):
        self.part_px, self.surface = part_px, surface
        self.rows = {}

    def why_not(self, footprint, holes, ledger):
        turn = holes.place.turn
        if turn not in self.rows:
            turned = rotate(self.part_px["pins"], self.part_px["center"], turn)
            self.rows[turn] = tall_module_row(self.part_px, turned, turn, self.surface)
        row = self.rows[turn]
        if row is None or holes.place.hole.name.endswith("." + row):
            return None
        return NotHereResult(TALL_ROW, {"row": row})


class PinsKeepAFreeHole:
    """Strategy: each pin's row keeps a hole that nothing takes and the body does not cover, for a jumper (P412)."""

    def why_not(self, footprint, holes, ledger):
        taken = {hole.name for hole in list(holes.pins.values()) + list(holes.covered)}
        for name, pin in holes.pins.items():
            if not any(hole.group == pin.group and ledger.is_free(hole) and hole.name not in taken
                       for hole in ledger.surface.pin_holes):
                return NotHereResult(NO_FREE_HOLE_IN_ROW, {"pin": name, "group": pin.group})
        return None


def breadboard_check(geometry, part_px, after, pinned=None):
    """The PlaceRules of one part on `geometry`'s surface, its rules in first fit's order. `pinned` (pin, group) puts
    that pin in a group that already holds something, a resistor's leg in the row it joins: it has no bound and is no
    tall module."""
    surface = geometry.surface
    allowed = []
    if not pinned:
        allowed.append(PinsRightOf(after))
    allowed.append(CoveredRightOf(after))
    if surface.body_gap_columns:
        allowed.append(BodyInBounds(surface, part_px, after))
    if not pinned:
        allowed.append(TallModuleRow(part_px, surface))
    if part_px.get("covers_holes"):
        allowed.append(PinsKeepAFreeHole())
    return PlaceRules(tuple(allowed), pinned[1] if pinned else None)


def turns_far_leg_right(part_px, anchor, turns):
    """`turns` with the flat ones first in this order: the turn whose far leg lies right of the `anchor` leg, then the other.
    A pinned part (a resistor that follows a part's row) then keeps its far leg on the same side wherever the part stands, instead of
    taking the side that first fit finds free (P1486). Turns that stand the part (90, 270) and a part of one pin keep
    their place; the x is the turned one, never "turn 0 is left"."""
    def far_x(turn):
        turned = rotate(part_px["pins"], part_px["center"], turn)
        return max((x for pin, (x, _) in turned.items() if pin != anchor), default=0) - turned[anchor][0]

    flat = sorted((turn for turn in turns if turn in (0, 180)), key=lambda turn: far_x(turn) <= 0)
    standing = [turn for turn in turns if turn not in (0, 180)]
    return tuple(flat + standing)


def turns_plug_away(part_px, turns):
    """`turns`, and for a board whose drawing has the USB end at the top (`frame_turn` 180) each pair the other way round, so that its plug
    looks away from the parts that go right of it. A board drawn in spark's own frame does so already."""
    return tuple((turn + 180) % 360 for turn in turns) if part_px.get("frame_turn") == 180 else turns


def breadboard_places(anchor, surface, turns, side=None):
    """Each Place of pin `anchor`: the turns in order, and in each the terminal holes nearest the gap first (`by_gap`), in a column those on
    `side` (t or b) before the others."""
    holes = sorted(surface.by_gap, key=lambda hole: (hole.column, hole.group[-1] != side)) if side else surface.by_gap
    for turn in turns:
        for hole in holes:
            yield Place(anchor, hole, turn)
