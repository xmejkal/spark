"""
The perfboard's placement (P1359 S2): `PerfboardPlanner` puts each part of a build on the pads of a perfboard by first fit,
with the layout library's one place check (`spark.layout.placement`) and the perfboard's two rules of a place,
`BodyOnBoard` and `BodiesApart`. The part's footprint is the breadboard's (`BreadboardFootprints`, whole pitches of the
surface's px), so the parts have the sheet's scale. It writes no step and no picture.
"""

from spark.breadboard.breadboard_codes import BODY_OFF_BOUNDS
from spark.breadboard.spacing import BodyBox, rotate
from spark.layout.placement import NotHereResult
from spark.perfboard.perfboard_surface import PITCH_PX

# --- MVP ---
#: The room that two bodies keep between them, in px: one pitch, so that each part keeps a ring of free pads (S2, choice D).
BODY_GAP_PX = PITCH_PX


class PlacedBodies:
    """Service: the box of a part's body at a place (`BodyBox.of_place`), its pins turned once for each turn. `box(place)`."""

    def __init__(self, part_px):
        self.part_px = part_px
        self.turned = {}

    def box(self, place):
        if place.turn not in self.turned:
            self.turned[place.turn] = rotate(self.part_px["pins"], self.part_px["center"], place.turn)
        return BodyBox.of_place(self.part_px, place, self.turned[place.turn])


class BodyOnBoard:
    """Strategy: the whole body lies on the board, inside `surface.body` (0, 0 to its width and height). The library lets a
    body off the board pass, since it reads holes only (`placement.py`). The refusal tells which way to move."""

    def __init__(self, surface, part_px):
        self.surface, self.bodies = surface, PlacedBodies(part_px)

    def why_not(self, footprint, holes, ledger):
        box = self.bodies.box(holes.place)
        width, height = self.surface.body
        for off, side, why in ((box.right > width, "left", "the board's right edge"), (box.left < 0, "right", "the board's left edge"),
                               (box.bottom > height, "up", "the board's bottom edge"), (box.top < 0, "down", "the board's top edge")):
            if off:
                return NotHereResult(BODY_OFF_BOUNDS, {"side": side, "why": why})
        return None


class BodiesApart:
    """Strategy: the body meets no body of `placed` (the boxes of the parts placed before it, which the planner fills)
    within `BODY_GAP_PX`."""

    def __init__(self, part_px, placed):
        self.bodies, self.placed = PlacedBodies(part_px), placed

    def why_not(self, footprint, holes, ledger):
        box = self.bodies.box(holes.place)
        if any(box.meets(other, BODY_GAP_PX) for other in self.placed):
            return NotHereResult(BODY_OFF_BOUNDS, {"side": "away", "why": "it lies within one pitch of the part before it"})
        return None
# --- end MVP ---
