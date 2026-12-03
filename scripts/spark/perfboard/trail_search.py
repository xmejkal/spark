"""
The search of one trail on the pad lattice (P1523): `TrailSearch` is the Strategy that finds one trail from the pads of one
end to the pads a point already holds, and `BreadthFirstTrailSearch` is the spike P1239's search (P1501 S3a), moved as it was:
straight with at most one bend, else by breadth first. The pad lattice's router (`trail_router`) asks a `TrailSearch` for each
end of each point; the lattice's helpers `distance`, `line` and `NEIGHBOURS` live here, with the searches that need them.
It imports the core and `spark.layout` only.
"""

import collections

from spark.layout.grid_search import GridSearch
from spark.perfboard.join_weights import DEFAULT_TRAIL_SPACING, TRAIL_SPACINGS, TrailSpacing
from spark.perfboard.pad_lattice_rules import PadLatticeRules

# --- MVP ---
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


class TrailSearch:
    """
    Strategy: one trail. `find(node, held, run, bound=None)` gives (path, weight) or None: `node` is the pads of the end to
    join (hole objects with a `cell`), `held` the cells the point already holds, `run` the `OrderRun` that says which cell is
    `free(cell)`, and the path the cells from a pad of `node` to a held cell, both counted. `weight` is what the search gave the
    trail; the order search adds the weights of an order and keeps the order with the lowest sum. `bound` is the weight a
    path must stay under to be worth finding (None: no bound); a search may give None for a trail that would reach it.
    `BreadthFirstTrailSearch` always gives the weight 0, and the order search stops at the first order that leaves nothing open and
    weighs 0, which nothing can beat: that is today's early stop, and it rests on that rule.
    """

    #: The number of states the searches of this instance took: 0 for a member that has no states, a count for the others.
    expanded = 0

    def find(self, node, held, run, bound=None):
        raise NotImplementedError


class BreadthFirstTrailSearch(TrailSearch):
    """Strategy: the shortest path with at most one bend, else the shortest by breadth first, through free pads (and held ones). Its
    weight is always 0, so the order search keeps the first order that joins everything, as the router did before weights."""

    def find(self, node, held, run, bound=None):
        path = self._straight(node, held, run) or self._breadth_first(node, held, run)
        return None if path is None else (path, 0)

    def _straight(self, node, held, run):
        """The shortest path of one start pad and one target with at most one bend, all inner pads free, the first on a tie."""
        best = None
        targets = sorted(held, key=lambda cell: (min(distance(hole.cell, cell) for hole in node), cell))
        for path in self._bent_paths([hole.cell for hole in node], targets):
            if all(run.free(cell) for cell in path[1:-1]) and (best is None or len(path) < len(best)):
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

    def _breadth_first(self, node, held, run):
        """The shortest path from any pad of `node` to the nearest pad of `held`, through free pads only (and held ones)."""
        best = None
        for hole in node:
            path = self._nearest_held(hole.cell, held, run)
            if path and (best is None or len(path) < len(best)):
                best = path
        return best

    def _nearest_held(self, start, held, run):
        """The path from `start` to the first pad of `held` that the breadth first search meets, or None."""
        seen, queue = {start: None}, collections.deque([start])
        while queue:
            cell = queue.popleft()
            if cell in held and cell != start:
                return self._walk_back(seen, cell)
            for dx, dy in NEIGHBOURS:
                near = (cell[0] + dx, cell[1] + dy)
                if near not in seen and (near in held or run.free(near)):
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
# --- end MVP ---


# --- MVP ---
class WeightedTrailSearch(TrailSearch):
    """
    Strategy: the best path of one trail by `GridSearch` under `PadLatticeRules`, with the `JoinWeights` and the hard rule of
    one member of `TRAIL_SPACINGS` (`spacing`, the name of one or the `TrailSpacing` itself). Its weight is the path's weight, so the order search keeps the
    order whose trails weigh least, and it never gives 0. `bound` cuts a way that would weigh as much as it, and `expanded` is
    the states taken by every search of this instance.
    """

    def __init__(self, spacing=DEFAULT_TRAIL_SPACING):
        self.spacing = spacing if isinstance(spacing, TrailSpacing) else TRAIL_SPACINGS[spacing]
        self.grid = GridSearch()

    @property
    def expanded(self):
        return self.grid.expanded

    def find(self, node, held, run, bound=None):
        rules = PadLatticeRules(run, held, self.spacing.weights, self.spacing.keeps_apart)
        found = self.grid.best_path([((hole.cell, None), 0) for hole in node], rules, bound)
        return None if found is None else ([state[0] for state in found.states], found.weight)
# --- end MVP ---
