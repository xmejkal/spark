"""
The wiring of one build as numbered steps, one connection each, and as a mermaid diagram whose edges are those steps
(P202, #161). `wiring()` builds it from the built circuit's points (`circuit_ends.points()`), with each end named as a person finds
it on the bench: the board's printed label, a part's pin and leg, a resistor's tag. The steps know nothing of circuits,
records or the drawer.

The board and each part go into the breadboard first, each pin in its own row, because their pins then sit in fixed
rows. Then each point gets an anchor (its first part pin, else its first resistor end, else a free row for its board
pin's jumper, or a rail when it carries power or ground or its ends do not fit one row), and every other end joins the
anchor in one step: a jumper, or a resistor leg. A rail for power is a + rail and one for ground a - rail (P953), and
the step says so. A resistor leg bound for a rail goes in a free row, and a jumper joins that row to the rail (P960).
Spark claims no row numbers and no side of the gap, because it does not know them.

`BreadboardSteps.numbered()` numbers the steps for the step list and the diagram, and gives the data a page reads
(P826); the drawing (`drawing.py`) and the bench changes (`bench_changes.py`) number `anchored()` themselves. A
renderer (`NumberedList`, `MermaidDiagram`, a later drawing such as P267) takes the steps and gives lines; it never
decides the wiring again, and a new one needs no change here.
"""

import collections

from spark.records import board_pads
from spark.breadboard import breadboard_codes
from platform_base.core.errors import SparkError
from spark.design import circuit_ends, power_rails
from spark.design.circuit_ends import BOARD, PART, RESISTOR, THE_BOARD, CircuitEnds, ends_of, natural_key, off_board_supplies, points

# The same objects, until N-K (P1386) renames their callers.
End, Point, RESISTOR_END = circuit_ends.End, circuit_ends.Point, circuit_ends.RESISTOR_END
printed_label, pad_word, joined_as_one = circuit_ends.printed_label, circuit_ends.pad_word, circuit_ends.joined_as_one

#: Which end anchors a point first: a part's pin sits in a fixed row, a resistor end goes anywhere, and a board pad
#: needs a jumper to a free row.
ANCHOR_ORDER = (PART, RESISTOR, BOARD)

#: What a point's jumpers carry, read from the ends' rails (P947): power, ground, a signal, or not known.
POWER, GROUND, SIGNAL, UNKNOWN = "power", "ground", "signal", "unknown"
#: One connection point: its ends (the board's first), the supply from off the board on it, and whether it goes on a rail.
StepPoint = collections.namedtuple("StepPoint", "ends supply rail")
#: One step: its words, and the two diagram names it joins (None for a step that only places something).
WiringStep = collections.namedtuple("WiringStep", "words edge")
#: One step with its number, from 1: its words, and its edge (None for a step that only places something). What the step
#: list, the diagram and a page read (P826).
NumberedStep = collections.namedtuple("NumberedStep", "number words edge")
#: What a step does: put a component in, set a point's anchor up, join an end to the anchor, or connect a supply.
PLACE, SETUP, JOIN, SUPPLY = "place", "setup", "join", "supply"
#: One step with what it is about: what it does, its subject (the component placed, the End set up or joined, the
#: supply's name), its point's anchor (None for a placing step), whether it runs a jumper, and what its point carries
#: (`role_of`, None for a placing step). A drawing reads these, never the step's words.
Seated = collections.namedtuple("Seated", "step act subject anchor jumper role")
#: Where a point's ends meet: in the row of one end, or on a rail with a mark and its sign (P953): "+" for power, "-"
#: for ground, "" for a rail that only holds more ends than a row.
ROW, RAIL = "row", "rail"
Seat = collections.namedtuple("Seat", "kind end mark sign", defaults=("",))
#: The sign of the rail a point's role takes; a role not here takes no signed rail.
SIGNS = {POWER: "+", GROUND: "-"}


class Anchor:
    """Strategy: where one point's ends meet. Each says the step that sets it up, where the n-th other end goes, and
    which ends join it."""

    name = None

    def setup(self):
        """[WiringStep]: what puts the anchor itself in, before any end joins it."""
        return []

    def destination(self, first):
        """Where an end goes, in a step's words; `first` is the first end to arrive."""
        raise NotImplementedError

    def others(self, ends):
        """The ends that join the anchor, one step each."""
        return list(ends)

    def seat(self):
        """Seat: where the ends meet, as a value a drawing reads."""
        raise NotImplementedError


class RowAnchor(Anchor):
    """A point whose ends meet in the row of one of them: a part's pin, a resistor end, or a board pad's jumper."""

    def __init__(self, end):
        self.end = end
        self.name = end.name

    def setup(self):
        if self.end.kind == RESISTOR:
            return [WiringStep("Put %s, in a free row." % self.end.words, None)]
        if self.end.kind == BOARD:
            return [WiringStep("Run a jumper from %s to a free row." % self.end.words, None)]
        return []

    def destination(self, first):
        if self.end.kind == BOARD:
            return "the row of the jumper from %s" % self.name
        return "the row of %s" % (self.end.display_name or self.name)

    def others(self, ends):
        return [end for end in ends if end is not self.end]

    def seat(self):
        return Seat(ROW, self.end, None)


class RailAnchor(Anchor):
    """A point whose ends meet on a rail marked with its name: power on a + rail, ground on a - rail (`sign`, P953), or
    a point with more ends than one row holds on any free rail (no sign)."""

    def __init__(self, mark, sign=""):
        self.mark = mark
        self.sign = sign
        self.name = "%s rail" % mark

    def destination(self, first):
        """The first end to arrive marks a free rail of its sign; the rest find it by its mark."""
        if not first:
            return "the %s rail" % self.mark
        return "a free %s rail. Mark it %s" % (self.sign, self.mark) if self.sign else "a free rail. Mark it %s" % self.mark

    def seat(self):
        return Seat(RAIL, None, self.mark, self.sign)


def anchor_for(point):
    """The anchor of one point: a rail when the caller said so (it owns the row size), signed by what the point
    carries, else its best end."""
    if point.rail:
        board_pads = [end.name[len("board "):] for end in point.ends if end.kind == BOARD]
        return RailAnchor(point.supply or (board_pads[0] if board_pads else point.ends[0].name),
                          SIGNS.get(role_of(point.ends), ""))
    return RowAnchor(next(end for kind in ANCHOR_ORDER for end in point.ends if end.kind == kind))


def is_ground(end):
    """Whether an end's rail is a ground net, as the generator reads it (`power_rails.GROUND_NETS`): `gnd` is ground."""
    return power_rails.net_name_for_rail(end.power_rail) in power_rails.GROUND_NETS


def net_of(end):
    """The net an end's rail names (`power_rails.net_name_for_rail`)."""
    return power_rails.net_name_for_rail(end.power_rail)


def refuse_shorted_rails(ends):
    """Raise a SparkError naming both ends, and what to do next, when one point would short two supplies: an end on
    a ground rail and an end on another rail (`power_joined_to_ground`), or ends on two power rails that name two nets
    (`power_rails_joined`; `logic` and `v33` name one net, `power_rails.net_name_for_rail`, so they are one supply)."""
    ground = [end for end in ends if is_ground(end)]
    powered = [end for end in ends if end.power_rail and not is_ground(end)]
    if ground and powered:
        raise SparkError("one point joins the ground pin %s and the pin %s on the %s rail: wired as one point, it shorts that supply. "
                         "Decide which of the two is wrong, the ground pin or the other, and correct that pin's rail in its record",
                         ground[0].words, powered[0].words, powered[0].power_rail,
                         code=breadboard_codes.POWER_JOINED_TO_GROUND)
    others = [end for end in powered if net_of(end) != net_of(powered[0])]
    if others:
        raise SparkError("one point joins two power rails: %s (%s rail) and %s (%s rail)%s. Wired as one point, they short "
                         "together: %s",
                         powered[0].words, powered[0].power_rail, others[0].words, others[0].power_rail,
                         " and others" if len({net_of(end) for end in powered}) > 2 else "", breadboard_codes.POWER_RAILS_JOINED.fix,
                         code=breadboard_codes.POWER_RAILS_JOINED)


def role_of(ends):
    """What a point carries, from its ends' rails: ground when one end is on a ground rail, power when one is on
    another rail, not known when no rail is and a record says nothing of an end, else a signal. A point that joins
    ground and power, or two power rails of two nets, is refused (`refuse_shorted_rails`)."""
    refuse_shorted_rails(ends)
    if any(is_ground(end) for end in ends):
        return GROUND
    rails = [end.power_rail for end in ends]
    if any(rails):
        return POWER
    return UNKNOWN if None in rails else SIGNAL


def needs_jumper(end):
    """Whether an end reaches its destination by a jumper: a resistor leg goes in itself, everything else does not."""
    return end.kind != RESISTOR


def join_ends(seated):
    """The names of the ends, or the rail, a step's jumper joins (P1379): the step's edge, or the end alone for a
    jumper to a free row, whose step has no edge. They keep no order to the jumper's holes."""
    return seated.step.edge or (seated.subject.name,)


def pill_words(seated):
    """What the pill of a step's jumper says (P953): the end it moves, "to", then where it goes: the anchor's end, the
    board's last ("SDI to D11"), a rail by its sign ("3V3 to + rail"), or a free row."""
    end, seat = seated.subject, seated.anchor.seat()
    if seated.act == SETUP:
        return "%s to a free row" % end.label
    if seat.kind == RAIL:
        return "%s to %s rail" % (end.label, seat.sign)
    pair = [end, seat.end]
    if end.kind == BOARD and seat.end.kind != BOARD:
        pair.reverse()
    return "%s to %s" % (pair[0].label, pair[1].label)


def move(end, destination, on_rail=False):
    """The words that bring one end to its destination: a resistor leg goes in, everything else gets a jumper. A
    resistor leg bound for a rail goes in a free row close to the row of its other end, and a jumper joins that row to
    the rail (P960)."""
    if not needs_jumper(end):
        if on_rail:
            return ("Put %s, in a free row close to the row of its other end, and run a jumper from that row to %s."
                    % (end.words, destination))
        return "Put %s, in %s." % (end.words, destination)
    if end.kind == BOARD:
        return "Run a jumper from %s to %s." % (end.words, destination)
    return "Run a jumper from the row of %s to %s." % (end.words, destination)


def _puts_a_leg_in_a_row(seated):
    """Whether a step puts a resistor's leg in a row of itself, with no jumper (P1503)."""
    return seated.act in (SETUP, JOIN) and seated.subject.kind == RESISTOR and not seated.jumper


def number_seats(seats):
    """[(number, Seated)]: `seats` numbered from 1, where a resistor's second leg put in a row has the number of its first
    (P1503) and the next step does not count it. `BreadboardSteps.numbered_seats` and the bench changes number by it."""
    numbers, found, number = {}, [], 0
    for seated in seats:
        resistor = seated.subject.component if _puts_a_leg_in_a_row(seated) else None
        if resistor is None or resistor not in numbers:
            number += 1
            numbers[resistor] = number
        found.append((numbers[resistor] if resistor else number, seated))
    return found


def _legs_together(first, seated):
    """The words of a resistor's two legs in one step (P1503): the first leg's step, then `seated`'s leg and where it goes."""
    end = seated.subject
    leg, where = end.name[len(end.component) + 1:], seated.step.words[len("Put %s, " % end.words):]
    return "%s, and %s, %s" % (first.words.rstrip("."), leg, where)


class BreadboardSteps:
    """Value: the steps of one build, from what to place (the board, then each part) and the points to join. `display_names`
    is {component: the name a person calls it by} (`board_components.display_names`, P945, P1267); a component not in it is
    called by its component name. Every key (an end's name, an edge, a box's end names) stays the code name."""

    def __init__(self, placed, points, display_names=None):
        self.placed = list(placed)
        self.points = list(points)
        self.display_names = dict(display_names or {})

    def display_name(self, component):
        """The name a step calls a component by."""
        return self.display_names.get(component, component)

    def numbered(self):
        """[NumberedStep], numbered from 1 as `numbered_seats()` numbers them: each thing placed, then each point's anchor
        set up and its other ends joined, then its supply. The step list and the diagram take their numbers from here. A
        resistor's two legs are one step (P1503): its words join the two, and its edge is the one a leg has."""
        steps = collections.OrderedDict()
        for number, seated in self.numbered_seats():
            earlier = steps.get(number)
            steps[number] = (seated.step if earlier is None else
                             WiringStep(_legs_together(earlier, seated), earlier.edge or seated.step.edge))
        return [NumberedStep(number, step.words, step.edge) for number, step in steps.items()]

    def numbered_seats(self):
        """[(number, Seated)], in the order of anchored(), numbered from 1: the one numbering that the step list, the
        diagram, the drawing's holes and each pin's step share. A resistor's legs go in together (P1503): the second leg
        put in a row, with no jumper, takes the number of the first and the next step does not count it. A leg that
        goes to a rail has its own jumper and its own step."""
        return number_seats(self.anchored())

    def anchored(self):
        """[Seated], in order, each step with what it does, its subject and its anchor. numbered() numbers them for the
        step list, the diagram and a page; a drawing numbers them itself."""
        walked = [Seated(WiringStep("Put %s in the breadboard, each pin in its own row."
                              % ("the board" if placed == THE_BOARD else self.display_name(placed)), None), PLACE, placed, None,
                                  False, None)
                  for placed in self.placed]
        for point in self.points:
            anchor = anchor_for(point)
            set_up = anchor.seat().end
            role = role_of(point.ends)
            walked += [Seated(step, SETUP, set_up, anchor, set_up.kind == BOARD, role) for step in anchor.setup()]
            on_rail = anchor.seat().kind == RAIL
            walked += [Seated(WiringStep(move(end, anchor.destination(number == 0), on_rail), (end.name, anchor.name)),
                              JOIN, end, anchor, needs_jumper(end) or on_rail, role)
                       for number, end in enumerate(anchor.others(point.ends))]
            if point.supply:
                walked.append(Seated(WiringStep("Connect the %s supply, from off the board, to %s. Check its voltage first "
                                          "(Before you power it)." % (point.supply, anchor.destination(False)),
                                          ("%s supply" % point.supply, anchor.name)), SUPPLY, point.supply, anchor,
                                     False, role))
        return walked

    def boxes(self):
        """{component: [the short names of its ends]}, in the order the points name them: a diagram's boxes."""
        found = collections.OrderedDict()
        for point in self.points:
            for end in point.ends:
                found.setdefault(end.component, {})[end.name] = None
        return collections.OrderedDict((component, list(names)) for component, names in found.items())


#: What a step's holes add to its line, filled with the holes' words.
HOLES_MESSAGE = " Holes: %s."


def with_holes(words, said):
    """`words` of one step with its holes' words (`said`, from `drawing.StepHoles.get`, or None) appended: the one place that makes the sentence (P1267)."""
    return words + HOLES_MESSAGE % said if said else words


class NumberedList:
    """Renderer: the steps as numbered Markdown lines. Given `holes` (a `drawing.StepHoles` of the planned layout, P945),
    each step that the drawing places ends with the holes it uses."""

    def render(self, steps, holes=None):
        return ["%d. %s" % (step.number, with_holes(step.words, holes.get(step.number) if holes else None)) for step in steps.numbered()]


class MermaidDiagram:
    """Renderer: a mermaid flowchart. A box per component, a node per end, a rail or a supply as a node, and one edge
    per step that joins two things, labelled with its number."""

    def render(self, steps, holes=None):
        """The diagram's lines. `holes` is taken as the step list takes it and not drawn: an edge is a step, not a hole."""
        ids = {}

        def node(name, indent):
            return '%s%s["%s"]' % (indent, ids.setdefault(name, "n%d" % (len(ids) + 1)), _quote(name))

        lines = ["```mermaid", "flowchart LR"]
        for number, (component, names) in enumerate(steps.boxes().items(), 1):
            lines += ['  subgraph g%d["%s"]' % (number, _quote(steps.display_name(component)))]
            lines += [node(name, "    ") for name in names] + ["  end"]
        edges = [(step.number, step.edge) for step in steps.numbered() if step.edge]
        lines += [node(name, "  ") for name in dict.fromkeys(name for _, edge in edges for name in edge)
                  if name not in ids]
        lines += ['  %s ---|"%d"| %s' % (ids[one], number, ids[other]) for number, (one, other) in edges]
        return lines + ["```"]


def _quote(text):
    """Text a mermaid label holds: its own double quotes as the entity mermaid reads."""
    return text.replace('"', "#quot;")


class JumperColors:
    """Strategy: one color per jumper by what it carries (P947), so its wire in a drawing and its line on the sheet
    match: red for power, black for ground, gray when no record says, and each signal jumper the next of SIGNALS in
    step order, so no two signals share a color while colors are left. SIGNALS wraps after its last; the number tells
    two apart. These are the words the sheet and Wokwi say; the picture draws each in its hex of data/breadboards.json's
    `palette.wires` (P953)."""

    BY_ROLE = {POWER: "red", GROUND: "black", UNKNOWN: "gray"}
    SIGNALS = ("green", "blue", "purple", "orange", "magenta", "cyan")

    def of(self, roles):
        """{step number: color} of the jumpers whose roles are `roles`, {step number: role}."""
        colors, signals = {}, 0
        for number in sorted(roles):
            colors[number] = self.BY_ROLE.get(roles[number])
            if colors[number] is None:
                colors[number] = self.SIGNALS[signals % len(self.SIGNALS)]
                signals += 1
        return colors


#: The holes of one breadboard row on one side of the gap: a point with more ends goes on a rail. The board covers the
#: rows beside its own pins, so a board pin's point is a jumper to a free row, which takes one of its holes.
ROW_HOLES = 5


def point_order(said):
    """The sort key of one `_said` result: the points that start at the board first, then by the names of their ends (the keys), so the order never
    follows the real names that the words say (P1267)."""
    return not said[0], natural_key(" · ".join(end.name for end in said[2].ends))


def wiring(board, circuit, design_parts, resistors, board_component):
    """The wiring: one numbered line per connection point, board labels first, and the same points as steps.
    `board_component` is the circuit's name for the board (`built_circuit.BOARD_COMPONENT`); `circuit_ends` names each end."""
    ends = CircuitEnds(board, design_parts, resistors, board_component)
    said = [one for one in (_said(point, ends.end, design_parts, ends.joined) for point in points(circuit)) if one]
    said.sort(key=point_order)
    placed = {one.component for _, _, step_point in said for one in step_point.ends}
    steps = BreadboardSteps(
        [THE_BOARD] + [name for name in ends.records if name in placed], [step_point for _, _, step_point in said],
        ends.display_names)
    return ["%d. %s" % (number, line) for number, (_, line, _) in enumerate(said, 1)], steps


def _said(point, end, parts, joined=board_pads.JoinedPads(())):
    """Value: (whether it starts at the board, its wiring line, its StepPoint) for one point, each end named by `end`;
    None for a board pad nothing else joins, which is no wire: 3V3, once the firmware pulls the button up (P204)."""
    ends = ends_of(point, end, joined)
    line = " · ".join(one.words for one in ends)
    on_board = ends[0].kind == BOARD
    if on_board and len(ends) == 1:
        return None
    supply = " / ".join(off_board_supplies(point.nets, parts)) or None if point.nets and not on_board else None
    if supply:
        line += " · the %s supply, from off the board, not part of the parts list" % supply
    # power and ground go through the rails, by role alone, as the board is not picked yet (P953); a board pin's end is
    # its jumper's end, in a hole of the free row, and a supply's wire takes a hole too
    role = role_of(ends)
    rail = len(ends) + bool(supply) > ROW_HOLES or role in SIGNS
    if role in SIGNS:
        line += " — %s: join %s to a %s rail and the other ends to that rail" % (role, ends[0].words, SIGNS[role])
    elif rail:
        line += (" — more ends than one breadboard row holds: join %s to a rail and put the others on that rail"
                 % ends[0].words if on_board else " — put these ends on one rail")
    return on_board, line, StepPoint(ends, supply, rail)
