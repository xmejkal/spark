"""
The perfboard's solder trails (P1501 S3a): `PadLatticeJoinRouter`, a `JoinRouter` that joins each point's ends by trails along
neighbouring pads of the board's lattice (`surface.pin_holes`). It runs the spike P1239's search exactly: the points in one
order, each point's ends by the nearest first, each trail straight, with one bend, else by breadth first, and the orders in
the sequence of the permutations of the points' order. `TrailFallback` is the seam for what the lattice cannot join, and `JumperFallback` (P1502 S3b) fills it with one
insulated wire on the back face, from joint to joint.
It imports the core and `spark.layout` only.
"""

import collections
import itertools

from spark.layout.joins import BARE_WIRE, BRIDGE, JUMPER, JoinRouter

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
#: The neighbours of a cell (column, row), in the order the breadth first search takes them: right, left, down, up.
NEIGHBOURS = ((1, 0), (-1, 0), (0, 1), (0, -1))


def distance(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def line(a, b):
    """The cells from `a` to `b` along one row or one column, both counted."""
    out, (x, y) = [a], a
    while (x, y) != b:
        x += (b[0] > x) - (b[0] < x)
        y += (b[1] > y) - (b[1] < y)
        out.append((x, y))
    return out


class TrailFallback:
    """Strategy: what joins a connection the lattice left open. `connect(point, held, apart, ledger)` gives joins; S3a's gives
    none, so the connection stays open and the kind's check names it."""

    def connect(self, point, held, apart, ledger):
        return ()


def end_nodes(point):
    """The pads of each end of `point`, in the end's order: its contact when it has one, else its pin pad."""
    return [next((node for node in point.contacts if hole in node), (hole,)) for hole in point.holes]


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
    """Service: one order of the points on one copy of the ledger. `run(points)` gives (trails, [OpenConnection])."""

    def __init__(self, surface, taken):
        self.surface, self.taken = surface, set(taken)

    def free(self, cell):
        hole = self.surface.pin_hole_at(cell)
        return hole is not None and hole.name not in self.taken

    def run(self, points):
        trails, opened = [], []
        for point in points:
            self._point(point, trails, opened)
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
            path = self._straight(node, held) or self._breadth_first(node, held)
            if path is None:
                left |= {hole.cell for hole in node}
                opened.append(OpenConnection(point, frozenset(self.surface.cells[cell] for cell in held), frozenset(node)))
                continue
            for cell in path[1:-1]:
                self.taken.add(self.surface.cells[cell].name)
                owner[cell] = name
            met = owner[path[-1]]
            for hole in node:
                owner.setdefault(hole.cell, name)
            held |= set(path) | {hole.cell for hole in node}
            kind = point.kind
            if kind == BRIDGE and len(path) > BRIDGE_MAX_PADS:
                kind = BARE_WIRE
            trails.append(Trail(kind, tuple(self.surface.cells[cell] for cell in path), (name, met)))

    def _straight(self, node, held):
        """The shortest path of one start pad and one target with at most one bend, all inner pads free, the first on a tie."""
        best = None
        targets = sorted(held, key=lambda cell: (min(distance(hole.cell, cell) for hole in node), cell))
        for path in self._bent_paths([hole.cell for hole in node], targets):
            if all(self.free(cell) for cell in path[1:-1]) and (best is None or len(path) < len(best)):
                best = path
        return best

    @staticmethod
    def _bent_paths(starts, targets):
        """The paths of one bend at most from each start to each target, in the spike's order: the starts, the targets, then the
        corner (the target's column, the start's row) before (the start's column, the target's row)."""
        for start in starts:
            for target in targets:
                for corner in ((target[0], start[1]), (start[0], target[1])):
                    yield line(start, corner) + line(corner, target)[1:]

    def _breadth_first(self, node, held):
        """The shortest path from any pad of `node` to the nearest pad of `held`, through free pads only (and held ones)."""
        best = None
        for hole in node:
            path = self._nearest_held(hole.cell, held)
            if path and (best is None or len(path) < len(best)):
                best = path
        return best

    def _nearest_held(self, start, held):
        """The path from `start` to the first pad of `held` that the breadth first search meets, or None."""
        seen, queue = {start: None}, collections.deque([start])
        while queue:
            cell = queue.popleft()
            if cell in held and cell != start:
                return self._walk_back(seen, cell)
            for dx, dy in NEIGHBOURS:
                near = (cell[0] + dx, cell[1] + dy)
                if near not in seen and (near in held or self.free(near)):
                    seen[near] = cell
                    queue.append(near)
        return None

    @staticmethod
    def _walk_back(seen, cell):
        path = []
        while cell is not None:
            path.append(cell)
            cell = seen[cell]
        return path[::-1]


class PadLatticeJoinRouter(JoinRouter):
    """
    Strategy: joins each `PointPads` of `wanted` by trails along the pads of `ledger.surface`. The pads of every pin of every
    part are blocked (`ledger` holds them) and every other pad is free. The orders of the points are tried in the sequence of
    `itertools.permutations`, the first `ORDER_SEARCH_CAP` of them; the first order that leaves no connection open is kept,
    else the first that leaves the fewest. The answer is the trails of the kept order, in its order, then what `fallback`
    joins for each connection it left open; the inner pads of the trails are claimed in `ledger`. `orders_tried` is the number of
    orders the last `route` tried, which tests read; the router keeps no other state.
    """

    def __init__(self, fallback=None, cap=ORDER_SEARCH_CAP):
        self.fallback, self.cap = fallback or TrailFallback(), cap
        self.orders_tried = 0

    def route(self, wanted, ledger):
        best = None
        self.orders_tried = 0
        for order in itertools.islice(itertools.permutations(wanted), self.cap):
            self.orders_tried += 1
            trails, opened = OrderRun(ledger.surface, ledger.taken).run(order)
            if best is None or len(opened) < len(best[1]):
                best = (trails, opened)
            if not opened:
                break
        if best is None:
            return []
        trails, opened = best
        for number, trail in enumerate(trails, 1):
            for hole in trail.holes[1:-1]:
                ledger.claim(hole, "trail %d" % number)
        answer = list(trails)
        for one in opened:
            answer += self.fallback.connect(one.point, one.held, one.apart, ledger)
        return answer
# --- end MVP ---
