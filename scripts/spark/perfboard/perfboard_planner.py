"""
The perfboard's placement (P1359 S2): `PerfboardPlanner` puts each part of a build on the pads of a perfboard by first fit,
with the layout library's one place check (`spark.layout.placement`) and the perfboard's two rules of a place,
`BodyOnBoard` and `BodiesApart`. The part's footprint is the breadboard's (`BreadboardFootprints`, whole pitches of the
surface's px), so the parts have the sheet's scale. Then it joins the points of the circuit by solder trails along the pads
(P1501 S3a, `PadLatticeJoinRouter`). It writes no step and no picture.
"""

from spark.breadboard.breadboard_codes import BODY_OFF_BOUNDS
from spark.breadboard.drawing import NOT_DRAWN_YET, drawn_part, placed_part, refuse_unknown_pins
from spark.breadboard.part_footprint import BreadboardFootprints
from spark.breadboard.spacing import BodyBox, covered_px, rotate
from spark.breadboard.wiring_steps import THE_BOARD
from spark.layout.json_scene import SceneLayout
from spark.layout.layout_codes import LayoutError
from spark.layout.layout_edits import EditKeepingPartPlacement, NamedFootprints, PartEditRules, PlanFootprints
from spark.layout.placement import NotHereResult, PartPlacement, Place, PlaceRules, claim_place, legal_places
from spark.layout.surface import HoleLedger
from spark.perfboard import perfboard_codes as words
from spark.perfboard.perfboard_surface import PITCH_PX
from spark.perfboard.point_pads import PointPadsBuilder
from spark.perfboard.tight_pads import TightPads
from spark.perfboard.trail_router import JumperFallback, PadLatticeJoinRouter
from spark.perfboard.trail_search import WeightedTrailSearch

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
            return NotHereResult(BODY_OFF_BOUNDS, {"side": "away", "why": "it lies within one pitch of a part placed before it"})
        return None


def lattice_router(spacing=None):
    """The perfboard's router, the one place that builds it: the pad lattice's with the jumper fallback and the weighted search of
    `spacing` (a name of `TRAIL_SPACINGS`), or its default search when none. The planner and a kind with a chosen spacing use it."""
    return PadLatticeJoinRouter(JumperFallback(), search=WeightedTrailSearch(spacing) if spacing else None)


def perfboard_check(surface, part_px, bodies):
    """The perfboard's rules of a place, the one list that first fit and an edit are both held to: the whole body on the board,
    and a pitch from every body of `bodies` (the boxes of the parts placed or kept so far, which the caller fills)."""
    return PlaceRules((BodyOnBoard(surface, part_px), BodiesApart(part_px, bodies)))


class PerfboardFirstFitPartPlacement(PartPlacement):
    """
    Strategy: the first turn and the first pads, that the library's four checks, `BodyOnBoard` and `BodiesApart` pass: for each
    part the turns in the order of TURNS_DEGREES, and in each turn the pads row by row, a row from its first column, the part's
    first pin on the pad. `place` claims the place and gives the PlacedPart, and its box joins `bodies`, the boxes of the parts
    placed before it, which `BodiesApart` reads. It stops with `part_does_not_fit` for a part with no place.
    """

    TURNS_DEGREES = (0, 90, 180, 270)

    def __init__(self, surface, geometry, bodies):
        self.surface, self.geometry, self.bodies = surface, geometry, bodies
        self.footprints = BreadboardFootprints(geometry)

    def place(self, part_id, drawn, ledger, after=0, pinned=None):
        part_px = self.geometry.part(drawn.type)
        check = perfboard_check(self.surface, part_px, self.bodies)
        anchor = next(iter(part_px["pins"]))
        places = (Place(anchor, hole, turn) for turn in self.TURNS_DEGREES for hole in self.surface.pin_holes)
        footprint = self.footprints.of(drawn.type).named(drawn.pins)
        found = next(legal_places(footprint, places, ledger, check), None)
        if found is None:
            raise LayoutError("%s does not fit on the perfboard" % part_id, words.PART_DOES_NOT_FIT, part_id)
        claim_place(ledger, part_id, found, footprint)
        part = placed_part(part_id, drawn, part_px, found)
        self.bodies.append(BodyBox.of(part, part_px))
        return part


def first_fit_placement(surface, geometry):
    """The planner's default placement for one plan: first fit, with no body placed yet (`placement_for` of `PerfboardPlanner.plan`)."""
    return PerfboardFirstFitPartPlacement(surface, geometry, [])


class PerfboardPartEditRules(PartEditRules):
    """
    Strategy: what the perfboard asks of a part edit: any part may be kept (a resistor too: its legs are bent to a span of whole
    pitches, so its pads are known with no plan), the rules are `perfboard_check`, and a kept part's box joins `bodies`, so the parts
    that come after it, and the edits claimed after it, keep a pitch from it.
    """

    def __init__(self, surface, geometry, catalog, bodies):
        self.surface, self.geometry, self.catalog, self.bodies = surface, geometry, catalog, bodies
        self.footprints = NamedFootprints(PlanFootprints(catalog, BreadboardFootprints(geometry)), catalog)

    def check(self, part):
        return perfboard_check(self.surface, self.geometry.part(self.catalog[part].type), self.bodies)

    def placed(self, part, holes):
        drawn = self.catalog[part]
        part_px = self.geometry.part(drawn.type)
        kept = placed_part(part, drawn, part_px, holes)
        self.bodies.append(BodyBox.of(kept, part_px))
        return kept


class KeptEditsPlacementFor:
    """
    Value: the `placement_for` of a plan that keeps `edits` (PartEdits) of `catalog`: it makes the plan's first fit and the Decorator
    of the edits over it, sharing one list of bodies, and holds the Decorator as `made`, whose `refused` the caller reads after the plan.
    """

    def __init__(self, edits, catalog):
        self.edits, self.catalog, self.made = tuple(edits), catalog, None

    def __call__(self, surface, geometry):
        bodies = []
        first_fit = PerfboardFirstFitPartPlacement(surface, geometry, bodies)
        rules = PerfboardPartEditRules(surface, geometry, self.catalog, bodies)
        self.made = EditKeepingPartPlacement(first_fit, self.edits, rules)
        return self.made

    @property
    def refused(self):
        """{part: NotHereResult} of each edit the plan did not keep; {} before a plan is made."""
        return dict(self.made.refused) if self.made else {}


class PerfboardPlanner:
    """
    Service: each part of a build on the pads of a perfboard, by a `PartPlacement` (first fit), and each point of the circuit joined by trails.
    `plan(surface, geometry, catalog, points=(), placement_for=None)` gives a `SceneLayout` of `surface`, the parts as `PlacedPart`s in the
    catalog's order (the board, the modules, the resistors) and the trails of `router` (a `JoinRouter`, the pad lattice's by
    default) for `points` (`wiring_steps.StepPoint`s), numbered from `len(parts) + 2`, after the step of the board and of each
    part. With no points it plans no trail. A LayoutError with a code stops it: `no_drawing_fact` for a part with no drawing,
    which it checks first, before it places any, `no_pin_position` for a pin the geometry does not know, `part_does_not_fit`
    for a part with no place, `not_drawn_yet` for a point with a supply from off the board. `placement_for(surface, geometry)`
    makes the plan's PartPlacement (the geometry is the surface's), so a plan on another surface makes its own: the planner calls its
    `reserve_first` once, then its `place` for each part in the catalog's order. The search order sets the bytes of every layout
    and fixture (`PerfboardFirstFitPartPlacement`).
    """

    def __init__(self, router=None):
        self.router = router or lattice_router()

    def plan(self, surface, geometry, catalog, points=(), placement_for=None):
        geometry = geometry.with_surface(surface)
        for component in catalog.undrawn:
            drawn_part(component, catalog)  # raises: nothing says how to draw it, and no part is placed before it is known
        for point in points:
            if point.supply:
                raise LayoutError("the %s supply comes from off the board, and a supply is not drawn yet" % point.supply,
                                  NOT_DRAWN_YET, point.supply)
        ledger, placed = HoleLedger(surface), []
        placement = (placement_for or first_fit_placement)(surface, geometry)
        placement.reserve_first(ledger)
        for component, drawn in catalog.items():
            refuse_unknown_pins(drawn, geometry.part(drawn.type))
            placed.append(placement.place(component, drawn, ledger))
        return SceneLayout(surface, tuple(placed), self._trails(surface, geometry, catalog, points, placed))

    def _trails(self, surface, geometry, catalog, points, placed):
        """The trails of `points`: the router's answer over the pads of the pins only (the ledger has no body claim, so a
        trail may run under a body), each numbered after the parts. `_replace(step=...)` needs a `step` field, so the router and
        its fallback return joins that have one (`trail_router.Trail` and the fallback's `JumperWire` do)."""
        builder = PointPadsBuilder(geometry, catalog)
        wanted = builder.points(points, placed)
        trails = self.router.route(wanted, builder.ledger(surface, placed))
        nets = {name: next((end.label for end in point.ends if end.component == THE_BOARD), None) for point, pads in zip(points, wanted) for name in pads.ends}
        numbered = [trail._replace(step=len(placed) + 1 + number, net=nets.get(trail.ends[0])) for number, trail in enumerate(trails, 1)]
        tight = TightPads(numbered)
        return tuple(trail._replace(tight=tuple((pair.hole, pair.beside) for pair in tight.of(index)),
                                    under=self._under(trail, geometry, placed))
                     for index, trail in enumerate(numbered))

    @staticmethod
    def _under(trail, geometry, placed):
        """The ids of the parts whose body one of the trail's middle pads lies under, less the parts it starts or ends at (P1563):
        the library's one body rule (`spacing.covered_px`), asked of the pads between its ends. A trail may run under a body, as the ledger holds pin pads only."""
        middle, ends = trail.holes[1:-1], {trail.holes[0], trail.holes[-1]}
        return tuple(part.id for part in placed
                     if not ends & set(part.holes.values()) and covered_px(geometry.part(part.type), part.rotate, (part.left, part.top), middle, set()))
# --- end MVP ---
