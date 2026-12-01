"""
The points of a circuit as pads on a perfboard (P1501 S3a): `PointPadsBuilder` turns each point of the build into the
router's `PointPads`, from the parts placed on the board.
"""

from spark.breadboard import drawing, wiring_steps
from spark.layout.joins import BARE_WIRE, BRIDGE
from spark.layout.surface import HoleLedger
from spark.perfboard.trail_router import PointPads

# --- MVP ---
#: The claim of a pin's pad in the router's ledger: the part and the pin.
PIN_CLAIM = "%s %s"


class PointPadsBuilder:
    """Service: the points of a build as `PointPads`, on the parts placed. The kind of a point is what it carries
    (`wiring_steps.role_of`): a bare wire for ground, power and what is not known, else a bridge."""

    BARE_ROLES = (wiring_steps.GROUND, wiring_steps.POWER, wiring_steps.UNKNOWN)

    def __init__(self, geometry, catalog):
        self.catalog = catalog
        self.parts = geometry.data["parts"]

    def points(self, points, parts):
        """[PointPads] for each point of `points`, `parts` being the placed parts of the layout."""
        placed = {part.id: part for part in parts}
        return [self._point(point, placed) for point in points]

    def ledger(self, surface, parts):
        """The ledger of the pads that every pin of every part takes, the board's unused pins too."""
        return HoleLedger(surface, {hole.name: PIN_CLAIM % (part.id, pin) for part in parts for pin, hole in part.holes.items()})

    def _point(self, point, placed):
        holes = [drawing.end_hole(end, placed, self.catalog) for end in point.ends]
        nodes = []
        for end, hole in zip(point.ends, holes):
            part = placed[end.component]
            pins = next((pins for pins in (self.parts.get(part.type) or {}).get("joined_pins", ()) if drawing.end_pin(end, self.catalog) in pins), ())
            node = tuple(part.holes[pin] for pin in pins if pin in part.holes)
            if len(node) > 1 and node not in nodes:
                nodes.append(node)
        kind = BARE_WIRE if wiring_steps.role_of(point.ends) in self.BARE_ROLES else BRIDGE
        return PointPads(kind, tuple(holes), tuple(end.name for end in point.ends), tuple(nodes))
# --- end MVP ---
