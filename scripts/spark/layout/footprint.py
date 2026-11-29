"""
A part's footprint on a board of holes (P1237 L2, design row 8): for each turn and each anchor pin, where the part's
other pins and its body lie, as whole-hole offsets (columns, rows) from the anchor's hole. A board's kind makes one
from what it measures (the breadboard from px, `breadboard.part_footprint`); the place check
(`spark.layout.placement`) reads it. It holds no px.
"""


#: Each quarter turn a footprint holds, in degrees: the one list, which the breadboard's footprints, the layout record
#: and edit-layout's --turn read.
TURNS = (0, 90, 180, 270)


class Footprint:
    """
    Value: {turn: {anchor pin: (pins, covered)}}. `pins` is {pin: (columns, rows), or None for a pin that lies off the
    pitch from that anchor}, the anchor itself at (0, 0); `covered` is the offsets of the holes under the body, besides
    the pins'. Each anchor has its own offsets, since two pins a little off the pitch can add up to a whole hole.
    """

    def __init__(self, shapes):
        self.shapes = {turn: {pin: (dict(pins), frozenset(covered)) for pin, (pins, covered) in anchors.items()}
                       for turn, anchors in shapes.items()}

    @property
    def pins(self):
        """The part's pins, as each anchor's offsets name them."""
        return tuple(next(iter(next(iter(self.shapes.values())).values()))[0])

    def holes_of(self, turn, pin):
        """({pin: (columns, rows) or None}, frozenset of covered offsets): the part at `turn`, measured from `pin`."""
        return self.shapes[turn][pin]
