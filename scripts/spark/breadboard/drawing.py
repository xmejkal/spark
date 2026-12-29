"""
The drawn breadboard (P267, #300): the sheet's steps on a breadboard, each part's legs in holes and each
step's jumper in the color of what it carries, written as `breadboard.json`, a second Wokwi diagram, and as `breadboard.svg`.

A pure planner turns the steps into holes, the scene maker makes their scene once (P969), and a renderer draws it. The
planner reads the steps from `BreadboardSteps.anchored()`, so it never decides the wiring again. Where Wokwi draws each
pin and hole comes from `data/wokwi-geometry.json`, measured once in Wokwi. A leg over a hole connects in Wokwi with no
connection entry, so only the jumpers are connections. Power and ground go to the rails (P953, `rails`).

    BreadboardPlanner(geometry, catalog).plan(steps)  ->  BreadboardLayout  ->  planned_layout.SCENE_MAKER.make(layout)
    BreadboardScene  ->  WokwiBreadboardDiagram().text(scene), SvgBreadboardDiagram().text(scene)
"""

import collections
import copy
import functools
import json
from pathlib import Path

from spark.breadboard import place_rules, rails, short_wires, wiring_steps
from spark.breadboard.part_footprint import BreadboardFootprints
from spark.breadboard.spacing import BodyBox, BodySpacing, LegsClear, body_boxes, covered_px, ends_toward_their_runs, rotate
from platform_base.core import codes
from spark.layout.hole_runs import ACROSS, find_runs
from spark.layout.footprint import record_names
from spark.layout.joins import JUMPER, JoinRouter
from spark.layout.layout_codes import PLANNER_FAULT, LayoutError
from spark.layout.placement import PartPlacement, claim_place
from spark.layout.surface import Hole, HoleLedger, Surface
from spark.sourcing import part_facts

WOKWI_GEOMETRY_FILE = Path(__file__).resolve().parents[3] / "data" / "wokwi-geometry.json"
BREADBOARDS_FILE = Path(__file__).resolve().parents[3] / "data" / "breadboards.json"

#: What the planner draws for one component: its Wokwi type and attrs, {its pin as the steps name it: Wokwi pin}, and
#: its record (the board's or the part's, None for a part with none), which its picture is looked up by (P946).
class DrawnPart(collections.namedtuple("DrawnPart", "type attrs pins record", defaults=(None,))):
    """Value: what the planner draws for one component."""

    def person_names(self):
        """{the name a person reads: the surface pin} (P1482): the printed label when the record has one (as the sheet says it),
        else the record's key; the key too, so either reads."""
        printed = part_facts.printed_names(self.record or {})
        return {**{printed.get(pin, pin): surface for pin, surface in self.pins.items()}, **self.pins}


def wokwi_of(record):
    """The record's `simulation.wokwi` block, or {}: the Wokwi part, its attrs and its pins ({the record's pin: Wokwi pin})."""
    block = record
    for key in ("simulation", "wokwi"):
        block = block.get(key) if isinstance(block, dict) else None
    return block if isinstance(block, dict) else {}


def drawn_part_of(record):
    """The `DrawnPart` of a record's Wokwi part: its type, attrs and pin map, with the record. None for a record with no Wokwi
    part. The catalog and `picture_makers.place_alone` build it in this one way."""
    wokwi = wokwi_of(record)
    if not wokwi.get("part"):
        return None
    return DrawnPart(wokwi["part"], wokwi.get("attrs") or {}, wokwi.get("pins") or {}, record)


#: One component on the breadboard: its id, type, attrs, top-left corner in px, its turn, {Wokwi pin: Hole}, its
#: record, as its DrawnPart has it, and `covered`, the holes under its body besides its pins, the rail holes claimed under
#: it after all parts too (P1237 L2). `moves_with` is the id of the part whose row a resistor's leg is in (P1646), else None.
class PlacedPart(collections.namedtuple("PlacedPart", "id type attrs left top rotate holes record covered names moves_with",
                                        defaults=(None, (), (), None))):
    """Value: one component on the breadboard. `names` is (Wokwi pin, the person's name) pairs (P1482); `holes` keeps Wokwi's. `moves_with`: P1646, below."""

    def name_of(self, pin):
        """The record's name for a Wokwi pin of this part (`K` for the LED's `C`), or `pin` when no record names it."""
        return dict(self.names).get(pin, pin)


def pin_names(drawn):
    """The `names` of a part drawn as `drawn`: (Wokwi pin, record's pin) pairs (`footprint.record_names`)."""
    return tuple(record_names(drawn.person_names()).items())


class Jumper(collections.namedtuple("Jumper", "one other step route role pill_words ends",
                                    defaults=((), wiring_steps.SIGNAL, "", ()))):
    """
    Value: one jumper between two holes, for the step it belongs to, with the bends of its route as Wokwi writes them
    (strings such as "v-20"), empty when it runs straight, what it carries (`wiring_steps.role_of`), from which the
    scene picks its colour (P969), the words of its pill in a picture (`wiring_steps.pill_words`, P953) and `ends`, the
    names of the ends its step joins (`wiring_steps.join_ends`, P1379). It has a `Join`'s three names
    (`spark.layout.joins`): its kind a jumper, its holes its two ends, and `ends`. The library reads a jumper through
    them only. Its holes are set through `one` and `other`.
    """

    __slots__ = ()
    kind = JUMPER

    @property
    def holes(self):
        return (self.one, self.other)

    def with_holes(self, holes):
        """The jumper through two other holes, an empty `route` (its bends were for the old ones): each hole at the end of the
        group it lies in. `ends_toward_their_runs` may have swapped the planned ends, so a hole is matched to an end by its
        group and not by its order; two holes of one group keep the order given."""
        first, second = holes
        one, other = (first, second) if first.group == self.one.group else (second, first)
        return self._replace(one=one, other=other, route=())


#: Value: the whole drawing as holes, the `geometry` it was planned on, which the scene maker reads, and `crowded`, the id
#: of each part placed closer to the part before it than its surface's `body_gap_columns`, since the board had no room.
BreadboardLayout = collections.namedtuple("BreadboardLayout", "breadboard parts jumpers geometry crowded", defaults=((),))


#: Why a board or a part cannot be drawn, as codes (P412): the code a build and an agent decide on, never the sentence.
NO_HEADER_FACT, HEADER_DISAGREES = "no_header_fact", "header_disagrees"
NO_DOUBTFUL_PAD_FACT, GROUND_NOT_ONE = "no_doubtful_pad_fact", "ground_not_one"
DUPLICATE_PAD_LABEL, NO_HOLE_LEFT, NO_WOKWI_PART = "duplicate_pad_label", "no_hole_left", "no_wokwi_part"
NO_PIN_POSITION, NO_WOKWI_PIN = "no_pin_position", "no_wokwi_pin"
#: The one code here that is a Code (P945): its fix, filled with the part record's id, says how to get the facts.
NO_DRAWING_FACT = codes.Code("no_drawing_fact", "nothing says how to draw a part (no Wokwi part and no physical block in its "
                             "record) or the board; the subject is it", "research.py --part %s --project . asks for the physical facts that draw it")
ROW_FULL, NOT_DRAWN_YET = "row_full", "not_drawn_yet"
#: Each code with the one sentence that says what it means. Every refusal has one (P691).
CODES = {
    NO_HEADER_FACT: "the board's or the module's record lacks a field its pads or its outline need; the subject is the first field",
    HEADER_DISAGREES: ("the board's or the module's record disagrees with itself, a value of the wrong kind or a pad order "
                       "that does not fit the pin counts"),
    NO_DOUBTFUL_PAD_FACT: "the board's record does not say which pads are doubtful (physical.header.doubtful_pads), so no ground is picked",
    GROUND_NOT_ONE: ("no ground pad is left once the doubtful ones are out, or a ground pad is no pad of the header; "
                     "the subject names the ground pads left"),
    DUPLICATE_PAD_LABEL: "two pads of the board's record have one label; the subject is the label",
    NO_HOLE_LEFT: ("the breadboard has no place where a part fits with a free hole beside each of its pins, or no "
                   "free row for a jumper; the subject is the part or the end"),
    NO_WOKWI_PART: ("Wokwi has no part for a drawn part (the board or a module), so no Wokwi diagram is written, by design; "
                    "the why names each such part"),
    NO_PIN_POSITION: "data/wokwi-geometry.json lacks a Wokwi type's pins or one of them; the subject is the type",
    NO_DRAWING_FACT: NO_DRAWING_FACT.meaning,
    NO_WOKWI_PIN: "the end in the subject has no Wokwi pin: its part's record does not map it, or it is a doubtful pad",
    ROW_FULL: "a pin's row has no free hole for one more jumper, as too many steps join it; the subject is the row",
    NOT_DRAWN_YET: ("the subject is not drawn yet: a rail with no sign or on a breadboard with no rails, a third rail of "
                    "one sign, an off-board supply, or a resistor with both legs joined to rows"),
    PLANNER_FAULT: "a fault in spark's planner: a hole claimed twice or an unplaced part joined; the subject names it",
}


#: Value: a drawing a build did not write: where it would be, its renderer, why as a code from CODES with its subject
#: (None when it has none), the sentence a person reads, and the id of the part record that lacks the fact (None when
#: no record is known).
NotWritten = collections.namedtuple("NotWritten", "path renderer code subject why record", defaults=(None,))
#: The codes of a refusal a retry gives again: by design, or a drawing spark does not make yet. No failure the person can
#: fix; for NOT_DRAWN_YET, the sheet's steps say how to wire it by hand.
BY_DESIGN = (NO_WOKWI_PART, NOT_DRAWN_YET)


#: The old name of LayoutError, the same class and not a subclass (P1352 decision 17), so every `except NotDrawnError`
#: catches a raise of the layout library. The rename is N-K.
NotDrawnError = LayoutError


class Catalog(dict):
    """Value: what the planner draws each component as, {component: DrawnPart}, and `undrawn`, {component: the id of its
    part record} for each part that nothing says how to draw, so the refusal names the record to research."""

    def __init__(self, drawn=(), undrawn=None):
        super().__init__(drawn)
        self.undrawn = dict(undrawn or {})


class BreadboardSurface(Surface):
    """Value: a breadboard's holes and which are joined inside it, from data/wokwi-geometry.json or data/breadboards.json,
    with its rails, its letters and its pitch in px. (netlist.py says net only once something is wired.)"""

    #: The fix of `hole_unknown` says which holes take a pin: the terminal holes, by their rows (a rail hole takes none).
    hole_words = "the rows are a to e on the top half t and f to j on the bottom half b"
    record = None  #: the SurfaceRecord it stands for and is drawn with (P1892), set by load_drawing_inputs on a copy

    def __init__(self, board):
        self.type = board["type"]
        self.pitch = board["pitch"]
        self.holes = []
        for number in range(1, board["columns"] + 1):
            x = board["first_column_x"] + board["pitch"] * (number - 1)
            for letter, y in board["letters_y"].items():
                group = "%d%s" % (number, "t" if letter in board["top_letters"] else "b")
                self.holes.append(Hole("%s.%s" % (group, letter), x, y, group, number))
        for rail, y in board["rails_y"].items():
            for number in range(1, board["rail_holes"] + 1):
                x = board["first_rail_x"] + board["pitch"] * (number - 1 + (number - 1) // board["rail_block"])
                self.holes.append(Hole("%s.%d" % (rail, number), x, y, rail, 0))
        #: Each hole's cell is rounded from px, while px is still this board's truth: Wokwi's half board draws its rails up
        #: to 1.6 px off the columns and 1.3 px off the rows, and those holes go off the lattice in PR 8 (P1352).
        left, least_y = min(hole.x for hole in self.holes), min(hole.y for hole in self.holes)
        holes = [hole._replace(cell=(round((hole.x - left) / self.pitch), round((hole.y - least_y) / self.pitch)))
                 for hole in self.holes]
        super().__init__(holes, pin_holes=[hole for hole in holes if hole.column])  # a pin takes only a terminal hole
        self.terminal = self.pin_holes
        self.rails = list(board["rails_y"])
        self.letters_y = dict(board["letters_y"])
        self.top_letters = board["top_letters"]
        #: The free columns the planner keeps between two part bodies on this board (P953); 0 keeps the old rule.
        self.body_gap_columns = board.get("body_gap_columns", 0)
        #: The terminal holes column by column, nearest the gap first and the side below the gap before the side above
        #: it at the same distance: ranked by letter, never by float distance, whose ties would move a part.
        top = board["top_letters"]
        bottom = [letter for letter in board["letters_y"] if letter not in top]
        rank = {letter: (index, 1) for index, letter in enumerate(reversed(top))}
        rank.update({letter: (index, 0) for index, letter in enumerate(bottom)})
        self.by_gap = sorted(self.terminal, key=lambda hole: (hole.column,) + rank[hole.name.rsplit(".", 1)[1]])

    @classmethod
    def load_full(cls, path=BREADBOARDS_FILE):
        """spark's own full-size surface, 63 columns and four rails (data/breadboards.json)."""
        return cls(json.loads(Path(path).read_text())["full"])

    def hole_at(self, x, y, tolerance):
        """The terminal hole whose center lies within the tolerance of (x, y), else None."""
        return next((hole for hole in self.terminal if abs(hole.x - x) <= tolerance and abs(hole.y - y) <= tolerance), None)


class WokwiGeometry:
    """Value: where Wokwi draws each part's pins, and the surface of its breadboard
    (data/wokwi-geometry.json). A copy with another part or another surface (`with_part`, `with_surface`) leaves it as it was."""

    def __init__(self, data):
        self.data = data
        self.surface = BreadboardSurface(data["breadboard"])
        self.tolerance = data["tolerance_px"]

    @classmethod
    def load(cls, path=WOKWI_GEOMETRY_FILE):
        return cls(json.loads(Path(path).read_text()))

    def with_part(self, wokwi_type, part_px):
        """A copy that also knows one part's px (a board drawn from its record); this geometry is not changed."""
        copied = copy.copy(self)
        copied.data = dict(self.data, parts=dict(self.data["parts"], **{wokwi_type: part_px}))
        return copied

    def with_surface(self, surface):
        """A copy whose holes are `surface`'s; this geometry is not changed."""
        copied = copy.copy(self)
        copied.surface = surface
        return copied

    def part(self, wokwi_type):
        """{center, covers_holes, pins} of one Wokwi type, or NotDrawnError naming it."""
        found = self.data["parts"].get(wokwi_type)
        if found is None:
            raise NotDrawnError("no Wokwi pin positions for %s in data/wokwi-geometry.json" % wokwi_type, NO_PIN_POSITION, wokwi_type)
        return found

    def hole_at(self, x, y):
        """The terminal hole under a pin at (x, y), within the measured tolerance, else None."""
        return self.surface.hole_at(x, y, self.tolerance)


class BreadboardHoleLedger(HoleLedger):
    """Service: a breadboard plan's hole ledger, with the breadboard's two picks: a free hole of a group, and a hole in
    a row with nothing in it. (Its messages say row, the word a person reads on the sheet.)"""

    near_side = None  #: the side of the gap the next part goes on when it can (`short_wires.near_side`)
    walled = staticmethod(lambda hole: False)  # `keep_legs_clear` sets the test; by default no hole is walled in

    def snapshot(self):
        """A ledger of the holes taken now, with the same walls: the plan's parts before any jumper, which a join router claims
        in and picks free holes from as the planner does (P1237 L4, C-4)."""
        found = BreadboardHoleLedger(self.surface, self.taken)
        found.walled = self.walled
        return found

    def keep_legs_clear(self, legs_clear):
        """From now on a free hole that `legs_clear` calls walled in (`spacing.LegsClear`) is taken last (P1506)."""
        self.walled = legs_clear.walled

    def claim_free_hole(self, group, by, x=None):
        """Claim the first free hole of one group, or with `x` the one nearest to it (on a tie the first, P953: a rail
        jumper's run stays short), or NotDrawnError: the group is full. A hole a wire cannot leave (`keep_legs_clear`) is
        passed over for one it can, and taken only when every free hole is walled in."""
        free = [hole for hole in self.surface.holes if hole.group == group and self.is_free(hole)]
        if not free:
            raise NotDrawnError("row %s has no free hole for %s" % (group, by), ROW_FULL, group)
        free = [hole for hole in free if not self.walled(hole)] or free
        hole = free[0] if x is None else min(free, key=lambda one: abs(one.x - x))
        self.claim(hole, by)
        return hole

    def claim_free_group(self, after, by):
        """Claim a hole in the first group right of column `after` with nothing in it, or NotDrawnError: the board is
        full."""
        for hole in self.surface.terminal:
            if hole.column > after and self.group_is_free(hole.group):
                self.claim(hole, by)
                return hole
        raise NotDrawnError("the breadboard has no free row left for %s" % by, NO_HOLE_LEFT, by)


def refuse_unknown_pins(drawn, part_px):
    """Raise NotDrawnError (NO_PIN_POSITION) when a pin of the drawn part has no position in its `part_px`: first fit and
    every other surface's planner stop on it, so no part is placed by a pin the geometry does not know."""
    wanted = [pin for pin in drawn.pins.values() if pin not in part_px["pins"]]
    if wanted:
        raise NotDrawnError("data/wokwi-geometry.json has no pin %s on %s" % (wanted[0], drawn.type), NO_PIN_POSITION, drawn.type)


def placed_part(part_id, drawn, part_px, holes):
    """The PlacedPart of `drawn` at one place (a `placement.PlaceHoles`): its corner from its anchor pin's hole and the
    part's px (P1237 L3: first fit and a kept layout edit make it in one way)."""
    degrees, start = holes.place.turn, holes.place.hole
    x, y = rotate(part_px["pins"], part_px["center"], degrees)[holes.place.pin]
    return PlacedPart(part_id, drawn.type, drawn.attrs, start.x - x, start.y - y, degrees, holes.pins, drawn.record,
                      tuple(holes.covered), pin_names(drawn))


class StepJumperJoinRouter(JoinRouter):
    """Strategy: the step jumpers in the holes the planner took, with the ends it named."""

    def route(self, wanted, ledger):
        """`wanted` as it is. `ledger` holds the holes the parts take and no jumper's."""
        return wanted


class FirstFitPartPlacement(PartPlacement):
    """
    Strategy: the first turn and position, left to right, that the one place check passes (`placement.legal_places`, P1237 L2):
    every pin lies over a free hole, each pin in a group of its own that holds nothing else, and every hole the part
    covers is free, with the breadboard's rules (`place_rules.breadboard_check`): a part that covers holes also leaves
    each of its pins a free hole in its group, for a jumper (P412). A board that straddles the gap fits only when
    turned, because its pins in one line would share a group. `pinned` (pin, group) puts one pin in a group that already
    holds something: a resistor's leg in the group of the pin it joins. On a surface with `body_gap_columns` the whole
    body lies right of `after` too, and a tall module takes only the outermost row (`spacing.tall_module_row`, P953).
    """

    #: Flat first, so a resistor lies along a row of holes before it stands across the gap.
    TURNS_DEGREES = (0, 180, 90, 270)

    def __init__(self, geometry):
        self.geometry = geometry
        self.footprints = BreadboardFootprints(geometry)

    def place(self, part_id, drawn, ledger, after=0, pinned=None):
        part_px = self.geometry.part(drawn.type)
        refuse_unknown_pins(drawn, part_px)
        anchor = pinned[0] if pinned else next(iter(part_px["pins"]))
        check = place_rules.breadboard_check(self.geometry, part_px, after, pinned)
        turns = place_rules.turns_far_leg_right(part_px, anchor, self.TURNS_DEGREES) if pinned else place_rules.turns_plug_away(part_px, self.TURNS_DEGREES)  # P1486
        footprint = self.footprints.of(drawn.type).named(drawn.pins)
        found = short_wires.near_place(footprint, lambda order: place_rules.breadboard_places(anchor, self.geometry.surface, order, ledger.near_side),
                                       turns, set(drawn.pins.values()), (ledger, check))
        if found is None:
            raise NotDrawnError("%s does not fit on the breadboard" % part_id, NO_HOLE_LEFT, part_id)
        claim_place(ledger, part_id, found, footprint)
        return placed_part(part_id, drawn, part_px, found)

    def _covered(self, part_px, degrees, left, top, holes):
        """The holes under the part's body, besides its own pins, rail holes too (`spacing.covered_px`)."""
        return covered_px(part_px, degrees, (left, top), self.geometry.surface.holes, {hole.name for hole in holes.values()})


class BreadboardPlanner:
    """Service: pure, the steps, the geometry and what to draw for each component in, a BreadboardLayout out. The space between
    part bodies is `spacing.BodySpacing`'s (P953): the layout names in `crowded` each part placed closer than it keeps."""

    short = False  #: whether the rules for short wires (`short_wires`) pick where a wire ends

    def __init__(self, geometry, catalog, placement=None, join_router=None):
        self.geometry = geometry
        self.catalog = catalog
        self.placement = placement or FirstFitPartPlacement(geometry)
        self.join_router = join_router or StepJumperJoinRouter()

    def plan(self, steps):
        """Each part placed in step order, then each resistor with a leg in the row it joins, then each jumper."""
        ledger = BreadboardHoleLedger(self.geometry.surface)
        self.placement.reserve_first(ledger)
        numbered = steps.numbered_seats()
        seated = [one for _, one in numbered]
        placed, spacing = {}, BodySpacing(self.geometry)
        for step in seated:
            if step.act == wiring_steps.PLACE:
                ledger.near_side = self.short and placed and short_wires.near_side(step.subject, steps.points, lambda end: self._group_of(end, placed, {})[-1])
                placed[step.subject] = self._place_apart(spacing, step.subject, ledger)
        self._refuse_what_is_not_drawn(seated)
        self._place_resistors(seated, placed, ledger, spacing)
        self._claim_rail_holes_under_bodies(placed, ledger)
        seated_rails = self._seat_rails(seated, placed, ledger)
        ledger.keep_legs_clear(LegsClear(body_boxes(placed.values(), self.geometry), self.geometry.surface.pitch))
        parts_only = ledger.snapshot()
        groups, jumpers = {}, []
        for number, step in numbered:
            end = step.subject
            if not step.jumper:
                continue
            end_names = wiring_steps.join_ends(step)
            if step.act == wiring_steps.SETUP:
                jumper = Jumper(ledger.claim_free_hole(self._group_of(end, placed, groups), end.name),
                                ledger.claim_free_group(spacing.free_after(ledger), end.name), number, role=step.role,
                                pill_words=wiring_steps.pill_words(step), ends=end_names)
                groups[end.name] = jumper.other.group
                jumpers.append(jumper)
            else:
                one = ledger.claim_free_hole(self._group_of(end, placed, groups), end.name)
                anchor = step.anchor.seat().end
                other = (ledger.claim_free_hole(seated_rails[step.anchor], end.name, one.x) if anchor is None
                         else ledger.claim_free_hole(self._group_of(anchor, placed, groups), anchor.name))
                jumpers.append(Jumper(one, other, number, role=step.role, pill_words=wiring_steps.pill_words(step), ends=end_names))
        if spacing.gap:  # spark's own board; Wokwi's half board keeps the holes Wokwi was shown
            jumpers = ends_toward_their_runs(jumpers)
        return BreadboardLayout(self.geometry.surface.type, list(placed.values()),
                                self.join_router.route(jumpers, parts_only), self.geometry, tuple(spacing.crowded))

    def _refuse_what_is_not_drawn(self, seated):
        """NotDrawnError for the first step the planner does not draw: a rail with no sign or on a breadboard with no
        rails, or a supply from off the board. A resistor leg on a rail goes in a free row with a jumper (P960)."""
        for step in seated:
            seat = step.anchor.seat() if step.act != wiring_steps.PLACE else None
            if seat and seat.kind == wiring_steps.RAIL and not (seat.sign and self.geometry.surface.rails):
                why = "this breadboard has no rails" if seat.sign else "a rail with no sign is not drawn yet"
                raise NotDrawnError("%s goes on a rail, and %s" % (seat.mark, why), NOT_DRAWN_YET, seat.mark)
            if step.act == wiring_steps.SUPPLY:
                raise NotDrawnError("the %s supply comes from off the board, and a supply is not drawn yet" % step.subject,
                               NOT_DRAWN_YET, step.subject)

    def _claim_rail_holes_under_bodies(self, placed, ledger):
        """Claim each free rail hole that a placed part's body covers (`rails.rail_holes_under`), and add it to the
        part's `covered`."""
        for part in list(placed.values()):
            box = BodyBox.of(part, self.geometry.part(part.type))
            under = [one for one in rails.rail_holes_under([box], self.geometry.surface) if ledger.is_free(one)]
            for hole in under:
                ledger.claim(hole, "%s, whose body lies over it" % part.id)
            if under:
                placed[part.id] = part._replace(covered=tuple(part.covered) + tuple(under))

    def _seat_rails(self, seated, placed, ledger):
        """{rail anchor: its rail group}: each point on a rail seated by `rails.RailSeating`, in step order, from the
        length of its wires and the sides of the rows its ends sit in; NotDrawnError when its sign has no free rail left."""
        ends = collections.OrderedDict()
        for step in seated:
            if step.act == wiring_steps.JOIN and step.anchor.seat().kind == wiring_steps.RAIL:
                ends.setdefault(step.anchor, []).append(step.subject)
        seating, seated_rails = rails.RailSeating(self.geometry.surface), {}
        free, boxes = [hole for hole in self.geometry.surface.holes if ledger.is_free(hole)], body_boxes(placed.values(), self.geometry)
        for anchor, found in ends.items():
            mark, sign = anchor.seat().mark, anchor.seat().sign
            holes = [end_hole(end, placed, self.catalog) for end in found]
            run_to = functools.partial(short_wires.rail_run, holes=holes, free=free, boxes=boxes)
            seated_rails[anchor] = seating.group(mark, sign, [hole.group[-1] for hole in holes], *[run_to] * self.short)
            if seated_rails[anchor] is None:
                raise NotDrawnError("%s goes on a free %s rail, and none is left" % (mark, sign), NOT_DRAWN_YET, mark)
        return seated_rails

    def _place_apart(self, spacing, part_id, ledger, pinned=None, joins=None):
        """The part placed with its body right of `spacing`'s bound; when the board has no room for that, by the old
        rule, and named crowded. A resistor whose leg is `pinned` in the row of the part it `joins` keeps that part's."""
        drawn = drawn_part(part_id, self.catalog)
        after, close = spacing.bounds(joins)
        try:
            return spacing.placed(self.placement.place(part_id, drawn, ledger, after, pinned), False, joins)
        except NotDrawnError as refused:
            if refused.code != NO_HOLE_LEFT or after <= close:
                raise
        return spacing.placed(self.placement.place(part_id, drawn, ledger, close, pinned), True, joins)

    def _place_resistors(self, seated, placed, ledger, spacing):
        """A resistor has a fixed length, so it goes in with the leg that joins a row already in that row, its body in
        the space of the part it joins (BodySpacing); one that joins no row keeps the space after the last part. A leg
        on a rail is pinned to no row: it goes in a free row, and its step's jumper joins that row to the rail (P960)."""
        ledger.near_side, resistors = None, collections.OrderedDict()  # a resistor follows the row it joins
        for step in seated:
            if (step.act in (wiring_steps.SETUP, wiring_steps.JOIN)
                    and step.subject.kind == wiring_steps.RESISTOR):
                pinned = resistors.setdefault(step.subject.component, [])
                if step.act == wiring_steps.JOIN and step.anchor.seat().kind == wiring_steps.ROW:
                    pinned.append((step.subject, step.anchor.seat().end))
        waiting = list(resistors.items())
        while waiting:
            # a resistor whose leg joins another resistor's row waits until that resistor is in
            ready = [(component, pinned) for component, pinned in waiting
                     if all(anchor.component in placed for _, anchor in pinned)]
            if not ready:
                raise NotDrawnError("%s joins a row that is never placed" % waiting[0][0], PLANNER_FAULT, waiting[0][0])
            for component, pinned in ready:
                if len(pinned) > 1:
                    raise NotDrawnError("both ends of %s join other rows, and a drawn resistor has a fixed length"
                                   % component, NOT_DRAWN_YET, component)
                joined = [(end_pin(end, self.catalog), self._group_of(anchor, placed, {})) for end, anchor in pinned]
                joins = pinned[0][1].component if joined else None
                placed[component] = self._place_apart(spacing, component, ledger, joined[0] if joined else None, joins)._replace(moves_with=joins)
            waiting = [one for one in waiting if one[0] not in placed]

    def _group_of(self, end, placed, groups):
        return end_group(end, placed, self.catalog, groups)


#: Why a part is not drawn, filled with its component: neither of the two ways to draw it is in its record.
NO_DRAWING_MESSAGE = "nothing says how to draw %s: its record has no Wokwi part and no physical block"


def drawn_part(component, catalog):
    """What the catalog draws for one component, or NotDrawnError naming it and the record the catalog knows it by."""
    drawn = catalog.get(component)
    if drawn is None:
        raise NotDrawnError(NO_DRAWING_MESSAGE % component, NO_DRAWING_FACT, component,
                            record=getattr(catalog, "undrawn", {}).get(component))
    return drawn


def end_pin(end, catalog):
    """The Wokwi pin of one end, or NotDrawnError naming it."""
    pin = drawn_part(end.component, catalog).pins.get(end.pin)
    if pin is None:
        raise NotDrawnError("which Wokwi pin is %s is not known" % end.name, NO_WOKWI_PIN, end.name)
    return pin


def end_group(end, placed, catalog, groups=None):
    """The group an end sits in: its pin's group, or the free group its board pad's jumper took (`groups`, which the
    planner fills as it draws). The planner and the drawing check (`drawing_match`) both ask it."""
    if groups and end.name in groups:
        return groups[end.name]
    return end_hole(end, placed, catalog).group


def end_hole(end, placed, catalog):
    """The hole of an end's pin on its placed part, or NotDrawnError naming the end when its part is not placed. A breadboard
    reads its group (`end_group`), a perfboard its pad (P1501)."""
    if end.component not in placed:
        raise NotDrawnError("%s is joined before it is placed" % end.name, PLANNER_FAULT, end.name)
    return placed[end.component].holes[end_pin(end, catalog)]


def hole_label(hole):
    """What a person reads on a breadboard for one hole: a terminal hole's row letter, then its column (e41 for 41t.e);
    a rail hole's side, sign and number (top + rail, hole 3 for tp.3), else its Wokwi name."""
    group, _, letter = hole.name.partition(".")
    return "%s%d" % (letter, hole.column) if hole.column else rails.hole_words(hole) or hole.name


def find_part_put_in(seated):
    """The id of the part one anchored step puts in (P1237): the part a PLACE step places, the resistor whose leg a SETUP
    or JOIN step puts in, else None. The sheet's holes (`StepHoles.of`) and each part's `step` in show-layout read it."""
    if seated.act in (wiring_steps.SETUP, wiring_steps.JOIN) and seated.subject.kind == wiring_steps.RESISTOR:
        return seated.subject.component
    return seated.subject if seated.act == wiring_steps.PLACE else None


def find_pin_put_in(seated):
    """The pin one anchored step puts in (P1464), or None: a resistor's SETUP or JOIN step gives its end's pin, and a
    PLACE step (every pin goes in with the part) or a step that puts in no part gives None. A resistor's end number is
    its Wokwi pin, so it is the hole key (`end_pin` maps an end to its pin; the pin map is in `drawing_catalog.py`). The
    sheet's holes (`StepHoles.of`) and each pin's `step` in show-layout read it."""
    if seated.act != wiring_steps.PLACE and find_part_put_in(seated):
        return seated.subject.pin
    return None


class StepHoles:
    """
    Value: the holes each numbered step uses in one planned layout (P945), {step number: words}, which the step list
    appends: a placing step names its part's holes, a jumper its two holes in the order the step runs it, and a resistor
    leg its own hole, then its jumper's when it goes to a rail (P960); a step the layout does not draw has none. `jumpers`
    is {step number: (from, to)}, the pair that the words say (P1267). Built by `of`; it decides nothing again.
    """

    def __init__(self, words, jumpers=()):
        self.words, self.jumpers = dict(words), dict(jumpers)

    def get(self, number):
        """The words of one step's holes, or None."""
        return self.words.get(number)

    def jumper(self, number):
        """(from, to) of the jumper one step runs, or (None, None)."""
        return self.jumpers.get(number, (None, None))

    @staticmethod
    def _span(holes):
        """A part's holes by row letter, then column: each run of neighbouring columns as one range, "e38 to e45", and a
        hole with no neighbour alone, so "e12, e14" never reads as e13 too."""
        runs = find_runs(holes, lambda hole: (hole.column, hole.name.partition(".")[2]), ACROSS)
        return ", ".join(hole_label(run[0]) if len(run) == 1 else "%s to %s" % (hole_label(run[0]), hole_label(run[-1]))
                         for run in runs)

    @classmethod
    def of(cls, layout, steps):
        """The holes of `steps` (a BreadboardSteps) as `layout` draws them, numbered as `steps.numbered()` numbers them; a resistor's two legs are one step (P1503)."""
        placed = {part.id: part for part in layout.parts}
        jumpers = {jumper.step: jumper for jumper in layout.jumpers}
        words, pairs = {}, {}
        for number, seated in steps.numbered_seats():
            part = find_part_put_in(seated)
            if part in placed and seated.act == wiring_steps.PLACE:
                words[number] = cls._span(placed[part].holes.values())
            elif part in placed:
                hole = placed[part].holes.get(find_pin_put_in(seated))
                words[number] = " and ".join(filter(None, [words.get(number), hole_label(hole) if hole else None])) or None
            if number in jumpers:
                pairs[number] = (hole_label(jumpers[number].one), hole_label(jumpers[number].other))
                words[number] = ", then ".join(filter(None, [words.get(number), "from %s to %s" % pairs[number]]))
        return cls({number: said for number, said in words.items() if said}, pairs)

