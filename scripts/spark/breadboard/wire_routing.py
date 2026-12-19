"""
The way each jumper runs on the drawn breadboard (P953, #1359): around the parts, on tracks between the holes, never
over a part's body. The scene maker (`breadboard_scene`, P969) asks a JumperRouter once for every JumperPath, and
each view draws the scene it made.

The grid (`TrackGrid`) has a cell every half a pitch, from the first column and row a. A hole lies on an even cell. A
track is an odd line: a horizontal track lies half a pitch off a row of holes, a vertical one half a pitch off a column,
so two wires on two tracks are one pitch apart. The grid reaches past the board on each side (left of column 1, above
the top numbers and below the bottom ones), so a wire can go round a part that reaches the board's end. On a board with a
record it ends inside the body first (P2029), and a wire with no way inside is routed again past the edge, which the scene
counts. A cell within
half a pitch of a part's body or of a printed letter or number is blocked. A run beside a rail's line costs
`beside_a_line` more.

`TrackJumperRouter` finds each path with A* (`GridSearch` under `TrackRules`; the weights of `TrackWeights`: cell,
outside, beside_a_line, bend and cross),
the jumpers in the order of the lanes (shortest span first, then step), so runs nest, and once more with the undrawn
ones first for a jumper with no way (P1717). A wire leaves its hole half a pitch along its column to a track, runs
on tracks only, and comes into its other hole the same way; it has at most `most_bends` bends, shares no piece of a track with another wire, crosses another only at a right angle and at least a
pitch from a bend or an end of either, keeps `end_clearance_px` from another wire's end (`is_beside_an_end`), and
lies in a band of at most `band` wires side by side. A jumper with no such path gets one with up to `fallback_bends`
bends, drawn
dashed; one with none at all is not drawn, and the picture's note says so. With the member `rail-crossing` of the setting
`breadboard-track-routing` (P1559), a run along the column of a wire's rail hole may pass over the other rail's hole in it, unless a jumper ends there;
`one-pass` never passes over a hole. The member `bus-together` (P1587) is `rail-crossing` with two added costs
(`TrackWeights.bus_together` and `power_away`, which are 0 in the other two members), given by a BusFinder that says which jumpers are one bus (the
signal jumpers between the same two parts): a bus wire pays on a cell with no wire of its bus one pitch beside it, and a power or ground wire
on a cell inside a bus's box. The sheet's default is `rail-crossing`; `TrackJumperRouter()` alone is `one-pass`. `LaneJumperRouter` is the
older way (P947), one lane per jumper across, which may cross a part.
"""

import collections
import math

from spark.breadboard.pixels import round_px
from spark.breadboard.spacing import BodyBox
from spark.breadboard.wiring_steps import GROUND, POWER, SIGNAL
from spark.layout.grid_search import GridSearch, SearchRules

#: Value: one jumper's drawn way, its points in px from its first hole to its other (rounded once), the number of its
#: bends, and `fallback`: "" when it keeps every rule, BENDS when it needs more than `most_bends`, NO_WAY when no
#: way was found (no points: it is not drawn).
JumperPath = collections.namedtuple("JumperPath", "points bends fallback")
BENDS, NO_WAY = "bends", "no_way"

#: Value: what a wire keeps clear of in one drawing, as BodyBoxes in px: the board's body (`board`; a run off it costs
#: more), each part's body (`bodies`), each printed letter and number (`marks`), and each rail's line, (y, left, right)
#: (`lines`), beside which a run costs `beside_a_line` more.
Obstacles = collections.namedtuple("Obstacles", "board bodies marks lines")

#: The four ways to move on the grid, in the order the search tries them: right, down, left, up.
MOVES = ((1, 0), (0, 1), (-1, 0), (0, -1))
HORIZONTAL, VERTICAL = "h", "v"


class JumperRouter:
    """Strategy: `route(layout, obstacles)` gives {step: JumperPath} for every jumper of the layout."""

    def route(self, layout, obstacles):
        raise NotImplementedError


class LaneJumperRouter(JumperRouter):
    """
    Strategy: the height of each jumper's run across (P947), so that no two jumpers share a drawn line. A run lies half
    a pitch off its far end's row, on the side of its first end (below the row when both ends share it), and further
    lines on that side are one pitch apart, so a run never lies on a row of holes. Jumpers take their lines shortest
    span first, then by step, so runs nest; each takes the first line where no run comes within one pitch of its
    span, a gap of one pitch included. When a leg would pass over another jumper's end in its column, or run along a
    leg already drawn there, the other side is tried first, then lines further out. It sees no part's body.
    """

    def route(self, layout, obstacles):
        across = self.lines(layout.jumpers, layout.geometry.surface.pitch)
        return {jumper.step: JumperPath(tuple((round_px(x), round_px(y)) for x, y in (
            (jumper.one.x, jumper.one.y), (jumper.one.x, across[jumper.step]), (jumper.other.x, across[jumper.step]),
            (jumper.other.x, jumper.other.y))), 2, "") for jumper in layout.jumpers}

    def lines(self, jumpers, pitch):
        """{step: the y of its run across}."""
        ends = [(hole.x, hole.y, jumper.step) for jumper in jumpers for hole in (jumper.one, jumper.other)]
        rows = [y for _, y, _ in ends]
        depths = len(jumpers) + int((max(rows) - min(rows)) / pitch) + 2 if rows else 0
        taken, legs, lines = [], [], {}
        for jumper in sorted(jumpers, key=lambda one: (abs(one.one.x - one.other.x), one.step)):
            low, high = sorted((jumper.one.x, jumper.other.x))
            free = [y for y in self._candidates(jumper, pitch, depths)
                    if not any(abs(y - y2) < pitch / 4 and low <= high2 + pitch and low2 <= high + pitch
                               for y2, low2, high2 in taken)]
            clear = [y for y in free if not self._crosses_an_end(jumper, y, ends) and not self._runs_along(jumper, y, legs)]
            lines[jumper.step] = (clear or free)[0]
            taken.append((lines[jumper.step], low, high))
            legs += [(hole.x, *sorted((hole.y, lines[jumper.step]))) for hole in (jumper.one, jumper.other)]
        return lines

    @staticmethod
    def _candidates(jumper, pitch, count):
        """The lines a jumper may take, in the order it tries them: its own side first, unless a leg there would pass over
        another jumper's end, then the other side."""
        one, other = jumper.one, jumper.other
        side = -1 if other.y > one.y else 1
        return [other.y + toward * (pitch / 2 + depth * pitch) for toward in (side, -side) for depth in range(count + 1)]

    @staticmethod
    def _runs_along(jumper, y, legs):
        """True when a leg of the jumper, from one of its holes to the run at `y`, overlaps a leg drawn in its column."""
        return any(abs(x - hole.x) < 0.5 and min(high, max(hole.y, y)) - max(low, min(hole.y, y)) > 0
                   for hole in (jumper.one, jumper.other) for x, low, high in legs)

    @staticmethod
    def _crosses_an_end(jumper, y, ends):
        """True when a leg of the jumper, from one of its holes to the run at `y`, passes over another jumper's end."""
        return any(abs(x - hole.x) < 0.5 and min(hole.y, y) < end_y < max(hole.y, y)
                   for hole in (jumper.one, jumper.other) for x, end_y, step in ends if step != jumper.step)


class TrackGrid:
    """
    Value: the half-pitch grid of one drawing. `cell(x, y)` and `point(cell)` turn px into cells and back. `free(cell)`
    is False on a hole, inside a body or a mark grown by half a pitch, or past the grid's extent, which is the board and
    every body with OUTER_TRACKS tracks round them, or, on a surface with a record, the cells strictly inside the board's
    body (P2029). `rail_holes` is {cell: the rail's hole} of each hole of a rail, which a
    rail-crossing wire may pass over. `beside_a_line(cell)` is True within half a pitch of a rail's line,
    and `outside(cell)` off the board's body.
    """

    #: The tracks the grid reaches past the board and every body, on each side.
    OUTER_TRACKS = 4

    def __init__(self, surface, obstacles):
        board, bodies, marks, lines = obstacles
        self.step = surface.pitch / 2
        self.x0, self.y0 = min(hole.x for hole in surface.terminal), min(surface.letters_y.values())
        self.board, self.bodies = board, list(bodies)
        boxes = [board] + self.bodies
        reach = (2 * self.OUTER_TRACKS + 1) * self.step
        self.low = self._cells(min(box.left for box in boxes) - reach, min(box.top for box in boxes) - reach, math.floor)
        self.high = self._cells(max(box.right for box in boxes) + reach, max(box.bottom for box in boxes) + reach, math.ceil)
        self.wide = (self.low, self.high)  # today's reach, past the body: a wire with no way inside takes it (P2029)
        if surface.record:
            self.low = tuple(cell + 1 for cell in self._cells(board.left, board.top, math.floor))
            self.high = tuple(cell - 1 for cell in self._cells(board.right, board.bottom, math.ceil))
        self.holes = {self.cell(hole.x, hole.y) for hole in surface.holes}
        self.rail_holes = {self.cell(hole.x, hole.y): hole for hole in surface.holes if hole.group in surface.rails}
        self.blocked = set().union(*[self._within(box, self.step) for box in self.bodies + list(marks)])
        self.lines = set().union(*[self._within(BodyBox(left, y, right, y), self.step) for y, left, right in lines])

    def cell(self, x, y):
        return self._cells(x, y, round)

    def point(self, cell):
        return self.x0 + cell[0] * self.step, self.y0 + cell[1] * self.step

    def within(self, cell, wide=False):
        """True when the cell lies on the grid: inside the body on a board with a record, or with `wide` on today's reach."""
        (low, high), (u, v) = (self.wide if wide else (self.low, self.high)), cell
        return low[0] <= u <= high[0] and low[1] <= v <= high[1]

    def free(self, cell, wide=False):
        return self.within(cell, wide) and cell not in self.blocked and cell not in self.holes

    def beside_a_line(self, cell):
        return cell in self.lines

    def outside(self, cell):
        return not strictly_in(self.board, self.point(cell), 0)

    def touches_a_body(self, cell, by):
        """True when the cell lies less than `by` px from a part's body."""
        return any(strictly_in(box, self.point(cell), by) for box in self.bodies)

    def _cells(self, x, y, rounding):
        return rounding((x - self.x0) / self.step), rounding((y - self.y0) / self.step)

    def _within(self, box, by):
        """The cells less than `by` px from the box."""
        low, high = self._cells(box.left - by, box.top - by, math.floor), self._cells(box.right + by, box.bottom + by, math.ceil)
        return {(u, v) for u in range(low[0], high[0] + 1) for v in range(low[1], high[1] + 1)
                if strictly_in(box, self.point((u, v)), by)}


def strictly_in(box, point, by):
    x, y = point
    return box.left - by < x < box.right + by and box.top - by < y < box.bottom + by


class TrackWeights(collections.namedtuple(
        "TrackWeights", "cell outside beside_a_line bend cross most_bends fallback_bends band leg_clearance_px "
        "end_clearance_px budget bus_together power_away", defaults=(1, 2, 2, 4, 6, 4, 8, 4, 2.5, 5.8, 80000, 0, 0))):
    """
    Value: the numbers that tune TrackRouting's search (P1356). They stay a code default until P1194 (#1740) gives the
    layers, with the setting `breadboard-track-weights`.

    - `cell`, `outside`, `beside_a_line`, `bend`, `cross`: the costs of a cell on the board, a cell off it, a cell of a
      run beside a rail's line, a bend and a crossing.
    - `most_bends`, `fallback_bends`, `band`: the most bends of a wire, of a wire drawn dashed, and the most wires side
      by side in one band.
    - `leg_clearance_px`: how close to a part's body a wire's leg out of its hole may come, in px: more than the white
      under-stroke's half width (2, P953's visual spec).
    - `end_clearance_px`: the drawn dot's 3.4 and half the wire's white edge, 2.0, are 5.4; +0.4 covers the full ring
      (P1350).
    - `budget`: the most states one search can take before it gives up: the e-paper's wire 5 takes 73108 to find no way
      with 8 bends (P1351).
    - `bus_together`, `power_away` (P1587): two added costs, 0 in one-pass and rail-crossing, so both stay byte for byte. A
      cell of a bus wire with no wire of its bus beside it costs `bus_together` more, and a cell of a power or ground wire
      inside a bus's box costs `power_away` more. Never a discount, so the estimate stays a lower bound. `bus_together` is
      named for the member `bus-together` on purpose, which sets both (`BUS_TOGETHER_WEIGHTS`).
    """
    __slots__ = ()

    def tries(self):
        """The tries for each jumper not yet routed, in order: (its most bends, its fallback, whether it may come
        close)."""
        return ((self.most_bends, "", False), (self.fallback_bends, BENDS, False), (self.fallback_bends, BENDS, True))


#: The weights of the member `bus-together` (P1587): the spike's best row, 4 and 6 over today's numbers. The finding
#: (p1587-bus-finding, 2026-12-04) measured the display project p934: dashed wires 4 to 3, bends 48 to 46, bus wire beside a
#: mate 52% to 73%.
BUS_TOGETHER_WEIGHTS = TrackWeights(bus_together=4, power_away=6)


def is_beside_an_end(piece, end, clearance=TrackWeights().end_clearance_px):
    """True when a wire's piece, two points in px, comes closer to a jumper's end than `clearance`, TrackWeights' end
    clearance by default.
    On the grid, the cells it is True for are the 4 cells beside an end and never a diagonal (P1350). Off the grid,
    they are the cells closer than that to the hole as drawn, a diagonal too (P1353). The router's rings and the tests
    read this one rule."""
    (x1, y1), (x2, y2) = piece
    length = (x2 - x1) ** 2 + (y2 - y1) ** 2
    share = min(1, max(0, ((end[0] - x1) * (x2 - x1) + (end[1] - y1) * (y2 - y1)) / length)) if length else 0
    return math.dist((x1 + share * (x2 - x1), y1 + share * (y2 - y1)), end) < clearance


class BusFinder:
    """
    Strategy (P1587): which jumpers of a layout are one bus, `buses_of(layout)` gives {step: its bus} for each jumper that
    is in one, the bus a hashable key. The base finds none, the Null Object of `one-pass` and `rail-crossing`. A bus on the
    board is not the records' `bus` (spi, i2c, i2s): see `SamePartsBusFinder`.
    """

    def buses_of(self, layout):
        return {}


class SamePartsBusFinder(BusFinder):
    """
    Strategy: the signal jumpers that join the same two parts are one bus, two or more of them, the key the sorted pair
    of the parts' ids. A jumper's end counts for a part when its hole's group holds pins of that one part only, so a wire
    to a rail (no part), a wire inside one part and a wire to a row that a second part also holds (a pull-up resistor's
    row, as today's rule gives) are in no bus. Only a jumper of role SIGNAL is in one: power, ground and unknown are not.
    """

    def buses_of(self, layout):
        owners = {}
        for part in layout.parts:
            for hole in part.holes.values():
                owners.setdefault(hole.group, set()).add(part.id)
        pairs = {}
        for jumper in layout.jumpers:
            parts = [owners.get(hole.group, ()) for hole in jumper.holes]
            if jumper.role == SIGNAL and all(len(one) == 1 for one in parts) and parts[0] != parts[1]:
                pairs.setdefault(tuple(sorted(next(iter(one)) for one in parts)), []).append(jumper.step)
        return {step: pair for pair, steps in pairs.items() if len(steps) >= 2 for step in steps}


class TrackJumperRouter(JumperRouter):
    """Strategy: each jumper on the tracks of a TrackGrid, around every body (the module's docstring has the rules and
    the weights). `routing(...)` gives the TrackRouting of one drawing, which also counts the states its searches
    took. With `rail_crossing` a wire to a rail's hole may pass straight over the other rail's hole in its column
    (the setting `breadboard-track-routing`, P1559, default on); off, the one-pass way."""

    rail_crossing = False
    weights = buses = None

    def __init__(self, rail_crossing=False, weights=None, buses=None):
        self.rail_crossing, self.weights, self.buses = rail_crossing, weights, buses

    def route(self, layout, obstacles):
        """The paths of one routing; if a jumper is left with no way, the paths of one retry with the undrawn jumpers first
        (rip-up and reroute, P1717), whichever leaves fewer undrawn. A tie keeps the first, so a layout nothing can help
        draws as before. No retry runs when the undrawn jumpers find no way even alone, among the other jumpers' holes
        but none of their wires (P1958): the retry could not draw them either."""
        paths = self.routing(layout, obstacles).paths
        left = {step for step, path in paths.items() if path.fallback == NO_WAY}
        if not left or self.undrawn_alone(layout, obstacles, left) == left:
            return paths
        again = self.routing(layout, obstacles, first=left).paths
        return again if sum(path.fallback == NO_WAY for path in again.values()) < len(left) else paths

    def routing(self, layout, obstacles, first=(), alone=False):
        """The TrackRouting of one drawing, with the steps in `first` routed before the rest, or only them if `alone`."""
        routing = self._routing(layout, obstacles, first, alone)
        wide = frozenset(step for step, path in routing.paths.items() if path.fallback == NO_WAY)
        if wide and layout.geometry.surface.record:
            # P2029: a wire with no way inside the body may go past the edge, in a second routing; it is kept only if it draws a wire more
            again = self._routing(layout, obstacles, first, alone, wide)
            if sum(path.fallback == NO_WAY for path in again.paths.values()) < len(wide):
                return again
        return routing

    def _routing(self, layout, obstacles, first, alone, wide=frozenset()):
        return TrackRouting.under(layout, obstacles, RoutingOptions(self.weights, self.rail_crossing, self.buses, frozenset(first), alone, wide))

    def undrawn_alone(self, layout, obstacles, steps):
        """The steps of `steps` that find no way when only they are routed (the precheck of the retry, P1958)."""
        paths = self.routing(layout, obstacles, first=steps, alone=True).paths
        return {step for step, path in paths.items() if path.fallback == NO_WAY}


#: Value: one search's jumper, its holes' cells, the cells next to them along their column (`legs`), its most bends, and
#: `close`: True for a last try, drawn dashed, which may pass within `end_clearance_px` of another jumper's end or run
#: half a pitch from a wire. `bus`: the key of the bus its jumper is in, else None, and `power`: True for a power or ground
#: jumper (P1587).
Search = collections.namedtuple("Search", "step start goal legs most close bus power wide", defaults=(None, False, False))


#: Value: what tunes one routing: `weights` (None: today's TrackWeights), `rail_crossing`, `buses` (a BusFinder, None: no
#: bus) and the three of one retry: `first`, the steps routed before the rest (P1717), `alone`, to route only those
#: (the retry's precheck, P1958), and `wide`, the steps that may run past the body when no track inside is free (P2029).
RoutingOptions = collections.namedtuple("RoutingOptions", "weights rail_crossing buses first alone wide",
                                        defaults=(None, False, None, frozenset(), False, frozenset()))


class TrackRouting:
    """
    Value: one drawing's routing, worked out once when it is made: the grid, the cells each wire holds (`axes`, by
    axis), the cells a run along an axis may not enter (`near`: next to a run along that axis, end to end or side by
    side, so two runs keep a pitch apart), the cells a crossing may not take (`no_cross`, within a pitch of a bend, of an
    end's cell, or of an end's hole as drawn), and the cells beside each hole (`rings`: the cells closer than
    `end_clearance_px` to the end's hole as drawn, and the hole's two legs, which only its own jumper may
    take, as a wire there would touch the end's dot). `ends` are the cells of every jumper's holes: a held hole is never
    passed over. `paths` is {step: JumperPath};
    `expanded` counts the states the searches took, the budget a test pins in place of seconds; `cut_short` counts the
    searches `weights.budget` stopped before they found a way or ran out of states, since such a stop is no proof
    that there is no way.
    """

    def __init__(self, layout, obstacles, weights=None, rail_crossing=False, buses=None):
        self._route(layout, obstacles, RoutingOptions(weights, rail_crossing, buses))

    @classmethod
    def under(cls, layout, obstacles, options):
        """The routing of one drawing under all of its RoutingOptions, a retry's too."""
        routing = cls.__new__(cls)
        routing._route(layout, obstacles, options)
        return routing

    def _route(self, layout, obstacles, options):
        self.weights, self.rail_crossing = options.weights or TrackWeights(), options.rail_crossing
        self.bus_of, self.bus_cells, self.boxes = (options.buses or BusFinder()).buses_of(layout), {}, {}
        self.grid = TrackGrid(layout.geometry.surface, obstacles)
        self.axes, self.near, self.no_cross, self.rings, self.ends = {}, {}, set(), {}, set()
        for jumper in layout.jumpers:
            for hole in (jumper.one, jumper.other):
                self.ends.add(self.grid.cell(hole.x, hole.y))
                for cell in self._ring(hole):
                    self.rings.setdefault(cell, set()).add(jumper.step)
                self.no_cross |= self._no_cross_near(hole, layout.geometry.surface.pitch)
        for jumper in layout.jumpers:
            if jumper.step in self.bus_of:
                self._widen_box(self.bus_of[jumper.step], jumper)
        self.grid_search, self.paths = GridSearch(), {}
        order = sorted(layout.jumpers, key=lambda one: (abs(one.one.x - one.other.x), one.step))
        order.sort(key=lambda one: one.step not in options.first)  # stable: the lanes' order stays in each group
        if options.alone:
            order = [one for one in order if one.step in options.first]
        for most, fallback, close in self.weights.tries():
            for jumper in [one for one in order if one.step not in self.paths]:
                cells = self._search(self._of(jumper, most, close))
                if cells:
                    self.paths[jumper.step] = self._taken(jumper, cells, fallback)
        for most, fallback, close in self.weights.tries():  # P2029: a wire with no way inside takes one past the edge, after every inside try
            for jumper in [one for one in order if one.step in options.wide and one.step not in self.paths]:
                cells = self._search(self._of(jumper, most, close, wide=True))
                if cells:
                    self.paths[jumper.step] = self._taken(jumper, cells, fallback)
        for jumper in order:
            self.paths.setdefault(jumper.step, JumperPath((), 0, NO_WAY))

    def _widen_box(self, bus, jumper):
        """The box of a bus's ends grows to hold the cells of this jumper's two holes: its edge belongs to it."""
        cells = [self.grid.cell(hole.x, hole.y) for hole in jumper.holes]
        u0, v0, u1, v1 = self.boxes.get(bus) or (cells[0] + cells[0])
        self.boxes[bus] = (min([u0] + [u for u, _ in cells]), min([v0] + [v for _, v in cells]),
                           max([u1] + [u for u, _ in cells]), max([v1] + [v for _, v in cells]))

    def _ring(self, hole):
        """The cells beside an end that only its own jumper may take: each neighbour cell that is_beside_an_end
        of its hole as drawn, and the hole's two legs (P1350, P1353)."""
        clearance = self.weights.end_clearance_px
        u, v = self.grid.cell(hole.x, hole.y)
        legs = {(u, v - 1), (u, v + 1)}  # the hole's own way out along its column, as Search.legs
        return legs | {cell for cell in ((u + du, v + dv) for du in (-1, 0, 1) for dv in (-1, 0, 1) if du or dv)
                       if is_beside_an_end((self.grid.point(cell),) * 2, (hole.x, hole.y), clearance)}

    def _no_cross_near(self, hole, pitch):
        """The cells where a crossing lies less than a pitch from an end's hole as drawn, x plus y, as the routes
        test measures (P1353). A hole lies at most half a cell off its cell, so the 5x5 round it is enough."""
        u, v = self.grid.cell(hole.x, hole.y)
        cells = [(u + du, v + dv) for du in range(-2, 3) for dv in range(-2, 3)]
        return {cell for cell, (x, y) in zip(cells, map(self.grid.point, cells))
                if round_px(abs(x - hole.x) + abs(y - hole.y)) < pitch}

    def _of(self, jumper, most, close, wide=False):
        start, goal = self.grid.cell(jumper.one.x, jumper.one.y), self.grid.cell(jumper.other.x, jumper.other.y)
        legs = {(u, v + dv) for u, v in (start, goal) for dv in (1, -1)}
        return Search(jumper.step, start, goal, legs, most, close, self.bus_of.get(jumper.step), jumper.role in (POWER, GROUND), wide)

    def _search(self, search):
        """The cells of the best way from the search's start to its goal, else None: `grid_search` takes it under
        `TrackRules`. A state is (u, v, the way it came, its bends, the cells since its last bend and since its last
        crossing, each counted to 2). The two legs out of the start's hole are its starts, each at the weight of a cell."""
        starts = [(leg + (move, 0, 1, 2), self.weights.cell + self._together(leg, VERTICAL, search)) for move in (1, 3)
                  for leg in (_step(search.start, move),) if self._leg_ok(leg, search)]
        found = self.grid_search.best_path(starts, TrackRules(self, search), budget=self.weights.budget)
        return found and [search.start] + [state[:2] for state in found.states]

    @property
    def expanded(self):
        """The states all the searches took."""
        return self.grid_search.expanded

    @property
    def cut_short(self):
        """The searches `weights.budget` stopped before they found a way or ran out of states."""
        return self.grid_search.cut_short

    def _estimate(self, state, goal):
        """The least the rest of the way can cost: a cell for each cell to the goal and a bend for each bend it must
        still take, since it comes into the goal along the goal's column: none at the goal or along its column toward
        it, one across toward that column or on it, two along another column or along its own away from the goal, three
        across away from it (P1351)."""
        u, v, came, *_ = state
        du, dv = goal[0] - u, goal[1] - v
        if came in (1, 3):
            bends = 0 if du == 0 and dv * MOVES[came][1] >= 0 else 2
        else:
            bends = 1 if du * MOVES[came][0] >= 0 else 3
        return abs(du) + abs(dv) + self.weights.bend * bends

    def _moves(self, state, search):
        """Each next state and what it costs: straight on, or a bend onto a track; never back. A run across lies on an
        odd row of cells; a run along a column on an odd column, or on its hole's column out of its first hole before
        its first bend, or into its last hole."""
        u, v, came, bends, straight, crossed = state
        weights = self.weights
        for move, (du, dv) in enumerate(MOVES):
            axis = HORIZONTAL if dv == 0 else VERTICAL
            on_its_column = axis == VERTICAL and (u == search.goal[0] or (u == search.start[0] and bends == 0))
            if move == (came + 2) % 4 or ((v if axis == HORIZONTAL else u) % 2 == 0 and not on_its_column):
                continue
            turn = move != came
            if turn and (bends == search.most or crossed < 2 or not self._bend_ok((u, v), axis, search)):
                continue
            nxt = (u + du, v + dv)
            if nxt == search.goal:
                if axis == VERTICAL:
                    yield nxt + (move, bends + turn, 1, 2), weights.cell + weights.bend * turn + self._together(nxt, axis, search)
                continue
            if not self._open(nxt, axis, search):
                continue
            run = 1 if turn else min(straight + 1, 2)
            crossing = bool(self.axes.get(nxt))
            if crossing and (nxt in self.no_cross or run < 2):
                continue
            extra = (weights.outside if self.grid.outside(nxt) else weights.cell) + weights.bend * turn
            extra += weights.cross * crossing
            extra += weights.beside_a_line * (axis == HORIZONTAL and self.grid.beside_a_line(nxt))
            extra += self._together(nxt, axis, search)
            yield (u + du, v + dv, move, bends + turn, run, 0 if crossing else min(crossed + 1, 2)), extra

    def _together(self, cell, axis, search):
        """What the cell adds for the member `bus-together` (P1587), 0 when both weights are 0. Four readings: a cell of a
        bus wire is *beside a mate* when a routed wire of the same bus runs along the same axis one pitch (2 cells) across
        from it, and pays `bus_together` when it is not, so the first wire of a bus pays on every cell. A cell of a power
        or ground wire pays `power_away` when it lies in the box of a bus's ends, the edge of the box included. The start
        legs and the goal move pay as any step does."""
        extra = 0
        if self.weights.bus_together and search.bus is not None and not self._beside_a_mate(cell, axis, search.bus):
            extra += self.weights.bus_together
        if self.weights.power_away and search.power and any(
                u0 <= cell[0] <= u1 and v0 <= cell[1] <= v1 for u0, v0, u1, v1 in self.boxes.values()):
            extra += self.weights.power_away
        return extra

    def _beside_a_mate(self, cell, axis, bus):
        """True when a wire of the bus runs along `axis` 2 cells across from the cell."""
        du, dv = (0, 2) if axis == HORIZONTAL else (2, 0)
        mates = self.bus_cells.get(bus, {})
        return any(axis in mates.get((cell[0] + sign * du, cell[1] + sign * dv), ()) for sign in (1, -1))

    def _open(self, cell, axis, search):
        """True when a run along `axis` may enter the cell: a leg's cell clear for a leg, any other free on the grid,
        beside no other jumper's end, not next to another run along this axis, and no fifth wire in a band."""
        if cell in search.legs:
            return self._leg_ok(cell, search)
        return ((self.grid.free(cell, search.wide) or self._passes_over(cell, axis, search)) and self._clear_of_ends(cell, search)
                and axis not in self.axes.get(cell, ())
                and (search.close or axis not in self.near.get(cell, ())) and not self._band_full(cell, axis))

    def _passes_over(self, cell, axis, search):
        """True when a rail-crossing run along `axis` may pass over the cell: a hole of a rail, on the grid and in no body,
        the end of no jumper (a held hole), and in the column of one of the search's own ends that is a hole of the other
        rail (the first or the last end, whichever order the jumper lists them)."""
        over = self.grid.rail_holes.get(cell)
        if not (self.rail_crossing and axis == VERTICAL and over and self.grid.within(cell, search.wide)
                and cell not in self.grid.blocked and cell not in self.ends):
            return False
        return any(end in self.grid.rail_holes and end[0] == cell[0] and self.grid.rail_holes[end].group != over.group
                   for end in (search.goal, search.start))

    def _bend_ok(self, cell, axis, search):
        """A bend only on a cell no other wire holds, where a run along `axis` may start."""
        return not self.axes.get(cell) and (search.close or axis not in self.near.get(cell, ()))

    def _band_full(self, cell, axis):
        """True when `band` wires already lie side by side, a pitch apart, across `axis` at this cell."""
        du, dv = (0, 2) if axis == HORIZONTAL else (2, 0)
        count = 0
        for sign in (1, -1):
            k = 1
            while axis in self.axes.get((cell[0] + sign * k * du, cell[1] + sign * k * dv), ()):
                count, k = count + 1, k + 1
        return count >= self.weights.band

    def _leg_ok(self, cell, search):
        """A leg out of a hole may cross this cell: on the grid, on no hole, clear of every body by `leg_clearance_px`,
        beside no other jumper's end, and held by no wire."""
        return (self.grid.within(cell, search.wide) and cell not in self.grid.holes
                and not self.grid.touches_a_body(cell, self.weights.leg_clearance_px)
                and self._clear_of_ends(cell, search) and not self.axes.get(cell) and (search.close or not self.near.get(cell)))

    def _clear_of_ends(self, cell, search):
        """True when the cell lies beside no other jumper's end, or the search may come close."""
        return search.close or self.rings.get(cell, set()) <= {search.step}

    def _taken(self, jumper, cells, fallback):
        """The cells of a found way taken: each held along its axis, its neighbours kept from another run along that
        axis, and a crossing kept a pitch from each bend and end. Gives its JumperPath."""
        for one, other in zip(cells, cells[1:]):
            axis = HORIZONTAL if one[1] == other[1] else VERTICAL
            for u, v in (one, other):
                self.axes.setdefault((u, v), set()).add(axis)
                if jumper.step in self.bus_of:
                    self.bus_cells.setdefault(self.bus_of[jumper.step], {}).setdefault((u, v), set()).add(axis)
                for du, dv in MOVES if (u, v) not in (cells[0], cells[-1]) else ():  # an end's `rings` keep its sides
                    self.near.setdefault((u + du, v + dv), set()).add(axis)
        corners = [cell for before, cell, after in zip(cells, cells[1:], cells[2:])
                   if (cell[0] - before[0], cell[1] - before[1]) != (after[0] - cell[0], after[1] - cell[1])]
        for u, v in corners + [cells[0], cells[-1]]:
            self.no_cross |= {(u + du, v + dv) for du in (-1, 0, 1) for dv in (-1, 0, 1)}
        points = self._along_the_holes([(jumper.one.x, jumper.one.y)] + [self.grid.point(cell) for cell in corners]
                                       + [(jumper.other.x, jumper.other.y)], self.grid.point(cells[1])[1])
        return JumperPath(tuple((round_px(x), round_px(y)) for x, y in points), len(points) - 2, fallback)

    @staticmethod
    def _along_the_holes(points, first_track):
        """The points with each leg along its own hole's x. A rail hole of Wokwi's half board lies off the grid's
        columns (P953), so the corner beside it takes the hole's x; a way with no corner between two holes of different
        x gets two corners on the track next to its first hole (`first_track`, its y)."""
        if len(points) == 2:
            (x1, y1), (x2, y2) = points
            return points if round_px(x1) == round_px(x2) else [points[0], (x1, first_track), (x2, first_track), points[1]]
        points[1] = (points[0][0], points[1][1])
        points[-2] = (points[-1][0], points[-2][1])
        return points


def _step(cell, move):
    return cell[0] + MOVES[move][0], cell[1] + MOVES[move][1]


class TrackRules(SearchRules):
    """
    Strategy: the rules of one `TrackRouting` search for `GridSearch` (P1559), over the routing's own `_moves` and
    `_estimate`: a state is a cell with the way it came, its bends and its runs; it ends on the search's goal cell. The
    tie key is the state itself, so a tie in weight goes to the lowest state, as the router's heap always did.
    """

    def __init__(self, routing, search):
        self.routing, self.search = routing, search

    def moves(self, state):
        return self.routing._moves(state, self.search)

    def is_goal(self, state):
        return state[:2] == self.search.goal

    def heuristic(self, state):
        return self.routing._estimate(state, self.search.goal)

    def tie_key(self, state, pushed):
        return (state,)
