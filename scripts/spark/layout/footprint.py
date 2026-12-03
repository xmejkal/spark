"""
A part's footprint on a board of holes (P1237 L2, design row 8): for each turn and each anchor pin, where the part's
other pins and its body lie, as whole-hole offsets (columns, rows) from the anchor's hole. A board's kind makes one
from what it measures (the breadboard from px, `breadboard.part_footprint`); the place check
(`spark.layout.placement`) reads it. It holds no px.
"""


#: Each quarter turn a footprint holds, in degrees: the one list, which the breadboard's footprints, the layout record
#: and edit-layout's --turn read.
TURNS = (0, 90, 180, 270)


def record_names(names):
    """{surface pin: record pin} from `names`, {record pin: surface pin} (P1482). When several record names point to one
    surface pin (a board's GND and GND2), the surface pin keeps its own name if a record names it, else the first."""
    found = {}
    for record, surface in names.items():
        if surface not in found or record == surface:
            found[surface] = record
    return found


class Footprint:
    """
    Value: {turn: {anchor pin: (pins, covered)}}. `pins` is {pin: (columns, rows), or None for a pin that lies off the
    pitch from that anchor}, the anchor itself at (0, 0); `covered` is the offsets of the holes under the body, besides
    the pins'. Each anchor has its own offsets, since two pins a little off the pitch can add up to a whole hole.
    """

    def __init__(self, shapes, names=None):
        self.names = dict(names or {})
        self.shapes = {turn: {pin: (dict(pins), frozenset(covered)) for pin, (pins, covered) in anchors.items()}
                       for turn, anchors in shapes.items()}

    @property
    def surface_pins(self):
        """The part's pins as each anchor's offsets name them: the surface's (Wokwi's) names."""
        return tuple(next(iter(next(iter(self.shapes.values())).values()))[0])

    @property
    def pins(self):
        """The part's pins as a person names them (P1482): the record's names first, then the surface pins no record names."""
        named = {surface for surface in self.names.values()}
        return tuple(self.names) + tuple(pin for pin in self.surface_pins if pin not in named)

    def named(self, names):
        """A copy that knows `names`, {the record's pin: the surface's pin}."""
        return Footprint(self.shapes, names)

    def surface_pin(self, name):
        """The surface's pin for a record's name; any other name (an old layout record's Wokwi name) passes through."""
        return self.names.get(name, name)

    def record_pin(self, surface):
        """The record's name for a surface pin, or the surface's own when no record names it."""
        return record_names(self.names).get(surface, surface)

    def holds(self, name):
        """Whether `name`, a record's or an old Wokwi one, is a pin of the part."""
        return self.surface_pin(name) in self.surface_pins

    def holes_of(self, turn, pin):
        """({pin: (columns, rows) or None}, frozenset of covered offsets): the part at `turn`, measured from `pin`."""
        return self.shapes[turn][pin]
