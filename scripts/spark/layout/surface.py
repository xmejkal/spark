"""The surface of a board of holes and the claims of one plan on it: what a breadboard and a perfboard share."""

import collections

from spark.layout.layout_codes import PLANNER_FAULT, LayoutError

#: Value: one hole, its name on its board (12t.a, tp.3), its center in px, its group (the holes joined with it inside the
#: board: a breadboard row such as 12t, or a rail such as tp), its column (from 1; a rail hole has none, 0) and its cell,
#: (column, row) in whole pitches from the least x and y of its surface. `x`, `y` and `column` stay until P1352's PR 8,
#: when the breadboard's own hole takes them. `cell` is None only for a hole made by hand without a surface (P1378).
Hole = collections.namedtuple("Hole", "name x y group column cell", defaults=(None,))


class Surface:
    """
    Value: the holes of one board and which are joined inside it. A group is the holes joined inside the board: on a
    breadboard a row of five or a rail, on a perfboard one pad.
    """

    def __init__(self, holes):
        self.holes = list(holes)


class HoleLedger:
    """Service: the claims on the holes of one plan on one surface. A claim of a taken hole is refused and names it."""

    def __init__(self, surface, taken=None):
        self.surface = surface
        self.taken = dict(taken or {})

    def claim(self, hole, by):
        if hole.name in self.taken:
            raise LayoutError("hole %s is taken by %s, and %s needs it too" % (hole.name, self.taken[hole.name], by),
                           PLANNER_FAULT, hole.name)
        self.taken[hole.name] = by

    def is_free(self, hole):
        return hole.name not in self.taken

    def group_is_free(self, group):
        return all(self.is_free(hole) for hole in self.surface.holes if hole.group == group)
