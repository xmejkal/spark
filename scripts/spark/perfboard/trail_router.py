"""
The perfboard's solder trails (P1501 S3a): `PadLatticeJoinRouter`, a `JoinRouter` that joins each point's ends by trails along
neighbouring pads of the board's lattice (`surface.pin_holes`). It runs the spike P1239's search exactly: the points in one
order, each point's ends by the nearest first, each trail found by a `TrailSearch` (today's: straight, with one bend, else by breadth first), and the orders in
the sequence of the permutations of the points' order. `TrailFallback` is the seam for what the lattice cannot join, and `JumperFallback` (P1502 S3b) fills it with one
insulated wire on the back face, from joint to joint.
It imports the core, `spark.layout` and the area's `trail_search` only.
"""

import collections
import itertools

from spark.layout.joins import BARE_WIRE, BRIDGE, JUMPER, JoinRouter
from spark.perfboard.trail_search import BreadthFirstTrailSearch, WeightedTrailSearch, distance

# --- MVP ---
#: Value: one point of the circuit as pads: its `kind` (bridge or bare-wire, from what it carries), the pin `holes` of its ends,
#: the `ends` names (in the order of `holes`) and the `contacts`, the end nodes of more than one pad (the pads of the pins
#: joined inside one part, in the order of the part's `joined_pins`). It has a Join's three names.
PointPads = collections.namedtuple("PointPads", "kind holes ends contacts", defaults=((),))
#: Value: one trail, its kind, the holes it runs through from its start pad to the met pad, the names of the two ends it joins
#: (the one it starts at, and the owner of the met pad) and its `step`, None until the planner numbers it. A Join's shape.
Trail = collections.namedtuple("Trail", "kind holes ends step", defaults=(None,))
#: Value: one jumper (P1502 S3b), an insulated wire on the back face, soldered onto two joints, the pin pads of two of the
#: point's ends. A Join's three names and `step`, None until the planner numbers it, as `Trail` has. Not the breadboard's
#: `drawing.Jumper`.
JumperWire = collections.namedtuple("JumperWire", "kind holes ends step", defaults=(None,))
#: Result: one connection the lattice left open: the point, the pads the point `held` and the pads of the end `apart`.
OpenConnection = collections.namedtuple("OpenConnection", "point held apart")

#: The orders of the points that the search tries at most. With five points or fewer, that is every order.
ORDER_SEARCH_CAP = 120
#: The most pads a trail can have (both end pads counted) and stay a solder bridge. The PO's words: a trail of up to four pads
#: is solder only; a longer one and every power trail has a tinned wire under it.
BRIDGE_MAX_PADS = 4


class TrailFallback:
    """Strategy: what joins a connection the lattice left open. `connect(point, held, apart, ledger)` gives joins; S3a's gives
    none, so the connection stays open and the kind's check names it."""

    def connect(self, point, held, apart, ledger):
        return ()


def end_nodes(point):
    """The pads of each end of `point`, in the end's order: its contact when it has one, else its pin pad."""
    return [next((node for node in point.contacts if hole in node), (hole,)) for hole in point.holes]


class PadNets:
    """
    Value: which net each pin pad is in, for a route: `pin_net` is {cell: the number of the point whose pin it is, or None for a
    pin of no point}, and `index` is {id(point): its number}. A point's number is its place in the list the router was handed,
    so the nets do not change with the order the points are tried in. `PadNets.of(wanted, ledger)` reads them; an empty one has no
    pins and numbers a point by its place in the order run.
    """

    def __init__(self, pin_net=None, index=None):
        self.pin_net, self.index = pin_net or {}, index or {}

    @classmethod
    def of(cls, wanted, ledger):
        cells = {hole.name: hole.cell for hole in ledger.surface.pin_holes}
        pin_net, index = {cells[name]: None for name in ledger.taken if name in cells}, {}
        for number, point in enumerate(wanted):
            index[id(point)] = number
            for node in end_nodes(point):
                for hole in node:
                    pin_net[hole.cell] = number
        return cls(pin_net, index)


class JumperFallback(TrailFallback):
    """
    Strategy: one `JumperWire` for a connection the lattice left open, on the nearest pair of joints, the pin pads of the
    point's ends, one on the open side (`apart`) and one on the side the point holds (`held`). A trail's pad is never a joint.
    The pair with the least distance wins; a tie goes to the smaller (open cell, held cell). It starts at the open end, as a
    trail does, and claims nothing, because both pads are pin pads that the ledger holds. Each side holds the pin pad of an
    end, so it always gives one jumper.
    """

    def connect(self, point, held, apart, ledger):
        joints = list(zip(point.holes, point.ends))
        pairs = [(far, near) for far in joints if far[0] in apart for near in joints if near[0] in held]
        far, near = min(pairs, key=lambda c: (distance(c[0][0].cell, c[1][0].cell), c[0][0].cell, c[1][0].cell))
        return (JumperWire(JUMPER, (far[0], near[0]), (far[1], near[1])),)


class OrderRun:
    """Service: one order of the points on one copy of the ledger, each trail found by `search` (a `TrailSearch`) over `nets`
    (`PadNets`). `run(points, beaten=None)` gives (trails, [OpenConnection]) and leaves the sum of the trails' weights in `weight`;
    `beaten(open, weight)` says, after each point, that the order can no longer win, and then `run` gives None. `bound` is what
    a trail may weigh: it is given to the search when the order search has a best that leaves nothing open. `trail_net` is {cell:
    the net of the trail that took it} and `net` the net of the point now routed, which the search reads."""

    def __init__(self, surface, taken, search=None, nets=None, bound=None):
        self.surface, self.taken = surface, set(taken)
        self.search, self.weight = search or BreadthFirstTrailSearch(), 0
        self.nets, self.bound = nets or PadNets(), bound
        self.trail_net, self.net = {}, None

    def free(self, cell):
        hole = self.surface.pin_hole_at(cell)
        return hole is not None and hole.name not in self.taken

    def run(self, points, beaten=None):
        trails, opened = [], []
        for number, point in enumerate(points):
            self.net = self.nets.index.get(id(point), number)
            self._point(point, trails, opened)
            if beaten is not None and beaten(len(opened), self.weight):
                return None
        return trails, opened

    def _point(self, point, trails, opened):
        nodes = list(zip(point.ends, end_nodes(point)))
        owner = {hole.cell: nodes[0][0] for hole in nodes[0][1]}
        held = {hole.cell for hole in nodes[0][1]}
        rest, left = nodes[1:], set()  # `left`: the cells of the ends this point left open, which a jumper will join
        while rest:
            end = min(rest, key=lambda one: min(distance(hole.cell, cell) for hole in one[1] for cell in held))
            rest.remove(end)
            name, node = end
            if any(hole.cell in held for hole in node):
                continue  # its pins are joined inside the part with a pad the point holds: no trail
            if any(hole.cell in left for hole in node):
                continue  # joined inside the part with an end already left open: the one jumper serves both
            found = self.search.find(node, held, self, None if self.bound is None else self.bound - self.weight)
            if found is None:
                left |= {hole.cell for hole in node}
                opened.append(OpenConnection(point, frozenset(self.surface.cells[cell] for cell in held), frozenset(node)))
                continue
            path, weight = found
            self.weight += weight
            for cell in path[1:-1]:
                self.taken.add(self.surface.cells[cell].name)
                self.trail_net[cell] = self.net
                owner[cell] = name
            met = owner[path[-1]]
            for hole in node:
                owner.setdefault(hole.cell, name)
            held |= set(path) | {hole.cell for hole in node}
            kind = point.kind
            if kind == BRIDGE and len(path) > BRIDGE_MAX_PADS:
                kind = BARE_WIRE
            trails.append(Trail(kind, tuple(self.surface.cells[cell] for cell in path), (name, met)))


class PadLatticeJoinRouter(JoinRouter):
    """
    Strategy: joins each `PointPads` of `wanted` by trails along the pads of `ledger.surface`. The pads of every pin of every
    part are blocked (`ledger` holds them) and every other pad is free. The orders of the points are tried in the sequence of
    `itertools.permutations`, the first `ORDER_SEARCH_CAP` of them, each by `search` (a `TrailSearch`, the weighted one by
    default). The score of an order is (the connections it leaves open, the sum of its trails' weights); the lowest score is
    kept and a tie keeps the earlier order, and the search stops at the score (0, 0), which nothing can beat. A search that gives
    every trail the weight 0 (`BreadthFirstTrailSearch`) so keeps the first order that leaves no connection open, else the
    first that leaves the fewest. With `prune`, an order stops once its score so far cannot be below the best, and a trail
    stops once it cannot keep the order under the best that joins everything: a score only grows, so the answer is the same
    as without. The answer is the trails of the kept order, in its order, then what `fallback` joins for each connection it
    left open; the inner pads of the trails are claimed in `ledger`. `orders_tried` is the number of orders the last `route`
    tried and `expanded` the states its searches took, which tests read; the router keeps no other state.
    """

    def __init__(self, fallback=None, cap=ORDER_SEARCH_CAP, search=None, prune=True):
        self.fallback, self.cap, self.prune = fallback or TrailFallback(), cap, prune
        self.search = search or WeightedTrailSearch()
        self.orders_tried = self.expanded = 0

    def route(self, wanted, ledger):
        best, nets, before = None, PadNets.of(wanted, ledger), self.search.expanded
        self.orders_tried = 0
        for order in itertools.islice(itertools.permutations(wanted), self.cap):
            self.orders_tried += 1
            run = OrderRun(ledger.surface, ledger.taken, self.search, nets, self._bound(best))
            found = run.run(order, self._beaten(best))
            if found is None:
                continue
            trails, opened = found
            score = (len(opened), run.weight)
            if best is None or score < best[0]:
                best = (score, trails, opened)
            if score == (0, 0):
                break
        self.expanded = self.search.expanded - before
        if best is None:
            return []
        _, trails, opened = best
        for number, trail in enumerate(trails, 1):
            for hole in trail.holes[1:-1]:
                ledger.claim(hole, "trail %d" % number)
        answer = list(trails)
        for one in opened:
            answer += self.fallback.connect(one.point, one.held, one.apart, ledger)
        return answer

    def _bound(self, best):
        """What a trail of the next order may weigh in all: the best's weight, when the best leaves nothing open."""
        return best[0][1] if self.prune and best is not None and best[0][0] == 0 else None

    def _beaten(self, best):
        """The test that an order cannot be below the best: it leaves more open, or as many and weighs as much."""
        if not self.prune or best is None:
            return None
        return lambda opened, weight: (opened, weight) >= best[0]
# --- end MVP ---
