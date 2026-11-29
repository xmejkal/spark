"""
The drawing check (P279, #317): the drawn breadboard joins the points of circuit.json, and no other pin. The planner
draws from the steps, and since P273 it keeps the moves a person made, so the build asks the drawing it is about to
write which holes it joins, and names each end that differs. `sheet` calls it; nothing here writes a file.

    DrawnNets(layout, geometry).differences(points, catalog)    [DrawingDiffersResult], empty when they match

The check is `spark.layout.connected.ConnectedGroups` (P1355); this module turns the breadboard into it. Its joins are
the jumpers, each a two-hole `Join`, and its contacts are the pins that are one inside a part (`joined_pins` in
data/wokwi-geometry.json, the pushbutton's two sides of one contact). A pin that no point names (board 5V on a
button-and-LED board) is checked too: a point joined to it is a short.
"""

import collections

from spark.breadboard import drawing
from spark.layout.connected import ConnectedGroups
from spark.layout.joins import JUMPER, Join
from spark.layout.layout_codes import JOINED_TO_OTHER, JOINED_TO_UNUSED, NOT_JOINED

#: What a person reads beside each code of DrawingDiffersResult: the code decides, the message is "in the drawing".
MESSAGES = {
    NOT_JOINED: "%s is not joined to %s in the drawing",
    JOINED_TO_OTHER: "%s is joined to %s in the drawing, and they are two points",
    JOINED_TO_UNUSED: "%s is joined to %s in the drawing, which no point names",
}


class DrawingDiffersResult(collections.namedtuple("DrawingDiffersResult", "subject code why")):
    """Result: one end the drawing joins differently from the points, with a code from `layout_codes.CODES` and the
    reason a person reads."""

    __slots__ = ()


class DrawnNets:
    """Value: which groups of the breadboard one layout joins, by its jumpers and inside its parts."""

    def __init__(self, layout, geometry):
        self._placed = {part.id: part for part in layout.parts}
        contacts = [(part, pins) for part in layout.parts
                    for pins in (geometry.data["parts"].get(part.type) or {}).get("joined_pins", ())]
        #: {(part id, Wokwi pin): the pins joined with it inside the part, itself included}
        self._contact = {(part.id, pin): set(pins) for part, pins in contacts for pin in pins}
        self._groups = ConnectedGroups([Join(JUMPER, (jumper.one, jumper.other)) for jumper in layout.jumpers],
                                       [[part.holes[pin] for pin in pins if pin in part.holes]
                                        for part, pins in contacts])

    def differences(self, points, catalog):
        """[DrawingDiffersResult], in the order of the points: each end not joined to its point's first end, then each
        end joined to an earlier point, one per pair of points; then each pin that no point names, nor its contact,
        whose row is in a point's net. The layout was planned from the same points and catalog,
        so every end has a hole; `end_group` raises NotDrawnError if one does not."""
        ends = [[(end.name, drawing.end_group(end, self._placed, catalog)) for end in point.ends] for point in points]
        named = {(end.component, drawing.end_pin(end, catalog)) for point in points for end in point.ends}
        unnamed = [("%s %s" % (part.id, pin), hole.group) for part in self._placed.values()
                   for pin, hole in part.holes.items()
                   if not named & {(part.id, one) for one in self._contact.get((part.id, pin), {pin})}]
        return [DrawingDiffersResult(found.subject, found.code, MESSAGES[found.code] % (found.subject, found.other))
                for found in self._groups.differences(ends, unnamed)]
